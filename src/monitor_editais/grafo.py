"""Etapa 5: o fluxo inteiro num grafo LangGraph, com estado salvo em SQLite e pausa para revisão humana.

classificar --encaixa--> habilitacao (RAG) --> fim
           --duvida---> revisar (interrupt) --encaixa--> habilitacao
                                              --nao------> fim
           --nao_encaixa--> fim

Uso:
    uv run python -m monitor_editais.grafo            roda os 40 auditados (retoma de onde parou)
    uv run python -m monitor_editais.grafo revisar    responde às dúvidas pausadas
"""

import json
import sys
import time
from pathlib import Path
from typing import TypedDict

import yaml
from dotenv import load_dotenv
from groq import RateLimitError
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from monitor_editais.auditoria import AMOSTRA, ler_jsonl
from monitor_editais.buscar import buscar
from monitor_editais.classificador import ENTRADA, PERFIL, interpretar, montar_prompt, segundos_de_espera
from monitor_editais.gerar import PERGUNTA
from monitor_editais.gerar import montar_prompt as montar_prompt_rag
from monitor_editais.modelos import criar
from monitor_editais.roteador import ORDEM, classificar_roteado

BANCO = Path("data/grafo.sqlite")
CHAMADAS = Path("data/resultados/chamadas-grafo.jsonl")
EDITAIS = Path("data/editais/editais.jsonl")
LIMITE = None # teste; None roda os 40
MOSTRAR = 30  # itens exibidos na revisão (o modelo lê só os 20 primeiros)


class Estado(TypedDict, total=False):
    """Tudo o que o painel vai precisar mostrar depois, guardado já agora."""
    numeroControlePNCP: str
    objeto: str
    decisao: str
    motivo: str
    modelo: str
    prompt_classificacao: str
    resposta_classificacao: str
    revisao_humana: str
    exige: str
    exigencia: str
    pagina: int
    trechos: list
    prompt_rag: str
    resposta_rag: str
    juiz: dict


def registrar_chamada(id_pncp, no):
    """Acrescenta uma linha em CHAMADAS: id, nó e hora. É o que mede a retomada."""
    CHAMADAS.parent.mkdir(parents=True, exist_ok=True)
    with CHAMADAS.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": id_pncp, "no": no, "hora": time.strftime("%H:%M:%S")}) + "\n")


def montar_grafo(llms, esgotados, handler, perfil, contratacoes, indexados, checkpointer):
    """Cria os nós (como funções internas, para usarem os llms sem guardá-los no estado) e compila."""

    def classificar(estado):
        # roteador da etapa 3; guarda decisão, motivo, modelo, prompt e resposta crua
        c = contratacoes[estado["numeroControlePNCP"]]
        registrar_chamada(c["numeroControlePNCP"], "classificar")
        r = classificar_roteado(llms, esgotados, handler, perfil, c)
        return {
            "objeto": c["objetoCompra"],
            "decisao": r["decisao"],
            "motivo": r["motivo"],
            "modelo": r["modelo"],
            "prompt_classificacao": montar_prompt(perfil, c),
            "resposta_classificacao": r["resposta_bruta"],
        }

    def revisar(estado):
        # interrupt() com o resumo do caso; a resposta humana volta pelo Command(resume=...)
        resposta = interrupt({
            "numeroControlePNCP": estado["numeroControlePNCP"],
            "objeto": estado["objeto"],
            "motivo": estado["motivo"],
        })
        return {"revisao_humana": resposta}

    def habilitacao(estado):
        # RAG da etapa 4, só se o edital estiver indexado; guarda os trechos com o texto
        id_pncp = estado["numeroControlePNCP"]
        if id_pncp not in indexados:
            return {"exige": "sem_edital"}
        trechos = buscar(id_pncp, PERGUNTA)
        prompt = montar_prompt_rag(trechos)
        registrar_chamada(id_pncp, "habilitacao")
        while True:
            try:
                resposta = llms["groq"].invoke(prompt, config={"callbacks": [handler], "run_name": id_pncp})
                break
            except RateLimitError as erro:
                espera = segundos_de_espera(erro) or 60
                print(f"  429 no RAG, esperando {espera:.0f} s")
                time.sleep(espera)
        dados, _ = interpretar(resposta.text)
        dados = dados or {}
        return {
            "exige": dados.get("exige"),
            "exigencia": dados.get("exigencia"),
            "pagina": dados.get("pagina"),
            "trechos": [
                {"pagina": doc.metadata["pagina"], "distancia": round(dist, 3), "texto": doc.page_content}
                for doc, dist in trechos
            ],
            "prompt_rag": prompt,
            "resposta_rag": resposta.text,
        }

    def depois_de_classificar(estado):
        # devolve o nome do próximo nó conforme a decisão
        if estado["decisao"] == "encaixa":
            return "habilitacao"
        if estado["decisao"] == "nao_encaixa":
            return END
        return "revisar"  # duvida, e também JSON quebrado (decisao None)

    def depois_de_revisar(estado):
        # encaixa -> habilitacao; nao -> END
        return "habilitacao" if estado["revisao_humana"] == "encaixa" else END

    grafo = StateGraph(Estado)
    grafo.add_node("classificar", classificar)
    grafo.add_node("revisar", revisar)
    grafo.add_node("habilitacao", habilitacao)
    grafo.add_edge(START, "classificar")
    grafo.add_conditional_edges("classificar", depois_de_classificar, ["habilitacao", "revisar", END])
    grafo.add_conditional_edges("revisar", depois_de_revisar, ["habilitacao", END])
    grafo.add_edge("habilitacao", END)
    return grafo.compile(checkpointer=checkpointer)


def rodar(app, contratacoes):
    """Passa cada contratação pelo grafo, com thread_id = numeroControlePNCP.
    Pula as que já terminaram e avisa as que pararam na revisão."""
    for n, id_pncp in enumerate(contratacoes, 1):
        config = {"configurable": {"thread_id": id_pncp}}
        estado = app.get_state(config)
        if any(t.interrupts for t in estado.tasks):
            print(f"[{n}/{len(contratacoes)}] {id_pncp[:22]}  aguardando revisão")
            continue
        if estado.values and not estado.next:
            continue  # já terminou numa rodada anterior
        entrada = None if estado.next else {"numeroControlePNCP": id_pncp}
        resultado = app.invoke(entrada, config)
        if "__interrupt__" in resultado:
            fim = "-> revisão humana"
        else:
            fim = f"exige={resultado.get('exige')}" if resultado.get("exige") else ""
        print(f"[{n}/{len(contratacoes)}] {id_pncp[:22]}  {resultado.get('decisao')}  {fim}")


def revisar_pendentes(app, contratacoes):
    """Lista as contratações pausadas, mostra o resumo e retoma com a resposta digitada."""
    pendentes = 0
    for id_pncp in contratacoes:
        config = {"configurable": {"thread_id": id_pncp}}
        estado = app.get_state(config)
        pausas = [i for t in estado.tasks for i in t.interrupts]
        if not pausas:
            continue
        pendentes += 1
        resumo = pausas[0].value
        print(f"\n{resumo['numeroControlePNCP']}")
        print(f"  objeto: {resumo['objeto']}")
        print(f"  motivo do modelo: {resumo['motivo']}")
        c = contratacoes[id_pncp]
        itens = c.get("itens", [])
        print(f"  valor estimado: R$ {c.get('valorTotalEstimado') or 0:,.2f}  ·  {len(itens)} itens")
        for i in itens[:MOSTRAR]:
            print(f"   {i['numeroItem']:>3}. {i['descricao'][:70]:<70}"
                  f"  {i.get('quantidade') or 0:>8g} {(i.get('unidadeMedida') or '')[:8]:<8}"
                  f"  R$ {i.get('valorTotal') or 0:>12,.2f}")
        if len(itens) > MOSTRAR:
            print(f"   ... e mais {len(itens) - MOSTRAR} itens")
        resposta = ""
        while resposta not in ("encaixa", "nao", "pular"):
            resposta = input("  encaixa / nao / pular? ").strip().lower()
        if resposta == "pular":
            continue
        resultado = app.invoke(Command(resume=resposta), config)
        print(f"  -> revisão: {resposta}  exige={resultado.get('exige')}")
    print(f"\n{pendentes} caso(s) estavam aguardando revisão")


def main():
    load_dotenv()
    perfil = yaml.safe_load(PERFIL.read_text(encoding="utf-8"))
    auditados = ler_jsonl(AMOSTRA)
    with ENTRADA.open(encoding="utf-8") as f:
        contratacoes = {}
        for linha in f:
            c = json.loads(linha)
            if c["numeroControlePNCP"] in auditados:
                contratacoes[c["numeroControlePNCP"]] = c
    indexados = set(ler_jsonl(EDITAIS))
    contratacoes = dict(list(contratacoes.items())[:LIMITE])
    
    llms = {nome: criar(nome) for nome in ORDEM}
    esgotados = set()
    handler = CallbackHandler()
    BANCO.parent.mkdir(parents=True, exist_ok=True)

    with SqliteSaver.from_conn_string(str(BANCO)) as checkpointer:
        app = montar_grafo(llms, esgotados, handler, perfil, contratacoes, indexados, checkpointer)
        if "revisar" in sys.argv:
            revisar_pendentes(app, contratacoes)
        else:
            rodar(app, contratacoes)
    get_client().flush()


if __name__ == "__main__":
    main()
