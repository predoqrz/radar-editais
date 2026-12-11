"""Etapa 4: RAG. Busca os trechos do edital e pede ao LLM se exige atestado de capacidade técnica."""

import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from groq import RateLimitError
from langfuse.langchain import CallbackHandler

from monitor_editais.avaliar_busca import PERGUNTAS, ler_gabarito
from monitor_editais.buscar import buscar
from monitor_editais.classificador import interpretar, segundos_de_espera
from monitor_editais.modelos import criar

NOME = sys.argv[1] if len(sys.argv) > 1 else "groq"
SAIDA = Path(f"data/resultados/rag-{NOME}.jsonl")
PERGUNTA = PERGUNTAS["literal"]

INSTRUCOES = """Você analisa trechos de um edital de licitação pública.
Responda se o edital EXIGE que a licitante apresente atestado de capacidade técnica
(comprovação de experiência anterior da empresa ou do profissional, inclusive CAT).

Regras:
- Conta só quando o texto MANDA a licitante apresentar o atestado na habilitação.
- NÃO contam: a regra de documentos em nome da matriz ou da filial, atestado de saúde
  ocupacional (ASO), atestado de visita técnica, AFE/Anvisa, alvará ou registro em conselho sozinho.
- Use só os trechos abaixo. Se eles não trazem a exigência, a resposta é "nao".

Responda só com JSON, sem texto fora dele:
{"exige": "sim" ou "nao", "exigencia": "o que é exigido, numa frase, ou vazio", "pagina": número da página ou null}
"""


def montar_prompt(trechos):
    blocos = [f"[página {doc.metadata['pagina']}]\n{doc.page_content}" for doc, _ in trechos]
    return INSTRUCOES + "\nTrechos:\n\n" + "\n\n".join(blocos)


def responder(llm, handler, caso):
    trechos = buscar(caso["id"], PERGUNTA)
    prompt = montar_prompt(trechos)
    while True:
        try:
            inicio = time.perf_counter()
            resposta = llm.invoke(prompt, config={"callbacks": [handler], "run_name": caso["id"]})
            break
        except RateLimitError as erro:
            espera = segundos_de_espera(erro)
            if espera is None:
                return None  # cota do dia acabou
            print(f"  429, esperando {espera:.0f} s")
            time.sleep(espera)
    dados, erro = interpretar(resposta.text)
    dados = dados or {}
    return {
        "numeroControlePNCP": caso["id"],
        "exige": dados.get("exige"),
        "exigencia": dados.get("exigencia"),
        "pagina": dados.get("pagina"),
        "paginas_buscadas": [doc.metadata["pagina"] for doc, _ in trechos],
        "json_ok": erro is None,
        "erro": erro,
        "latencia_s": round(time.perf_counter() - inicio, 2),
        "tokens_entrada": (resposta.usage_metadata or {}).get("input_tokens"),
        "resposta_bruta": resposta.text,
    }


def main():
    load_dotenv()
    casos = ler_gabarito()
    feitos = set()
    if SAIDA.exists():
        feitos = {json.loads(l)["numeroControlePNCP"] for l in SAIDA.open(encoding="utf-8")}
    llm = criar(NOME)
    handler = CallbackHandler()
    for n, caso in enumerate(casos, 1):
        if caso["id"] in feitos:
            continue
        r = responder(llm, handler, caso)
        if r is None:
            print("Cota do dia acabou. Rode de novo amanhã: ele continua de onde parou.")
            break
        with SAIDA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        certo = "OK  " if (r["exige"] == "sim") == caso["exige"] else "ERRO"
        print(f"[{n}/{len(casos)}] {caso['id'][:22]}  {certo}  exige={r['exige']}  p.{r['pagina']}  {r['exigencia']}")


if __name__ == "__main__":
    main()
