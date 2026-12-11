"""Etapa 6: LLM como juiz. Avalia se o motivo da classificação é sustentado pelo objeto e pelos itens.

Uso:
    uv run python -m monitor_editais.juiz ajuste v2   # os 20 casos para calibrar o prompt
    uv run python -m monitor_editais.juiz teste v1    # medida final, linha de base
    uv run python -m monitor_editais.juiz teste v2    # medida final, prompt calibrado
"""

import csv
import json
import sys
import time
from collections import Counter
from pathlib import Path

from dotenv import load_dotenv
from groq import RateLimitError
from langfuse import get_client
from langfuse.langchain import CallbackHandler

from monitor_editais.amostra_juiz import AMOSTRA, PLANILHA, resumo_itens
from monitor_editais.auditoria import CONTRATACOES, ler_jsonl
from monitor_editais.classificador import interpretar, segundos_de_espera
from monitor_editais.modelos import criar

PARTE = sys.argv[1] if len(sys.argv) > 1 else "ajuste"  # ajuste ou teste
VERSAO = sys.argv[2] if len(sys.argv) > 2 else "v2"  # v1 ou v2; cada versão grava um arquivo próprio
SAIDA = Path(f"data/resultados/juiz-{VERSAO}-{PARTE}.jsonl")
ROTULOS = ("sustentado", "parcial", "nao_sustentado")

INICIO = """Você avalia a justificativa que um classificador de licitações escreveu.

O classificador leu o objeto e os itens de uma licitação, decidiu se ela encaixa no perfil de uma empresa de TI \
(encaixa, duvida ou nao_encaixa) e escreveu um motivo. Você NÃO decide se a licitação encaixa. \
Você julga só se o motivo é fiel ao que está no objeto e nos itens, e se ele justifica a decisão tomada.

Rótulos:
"""

FIM = """
Responda só com um JSON, sem texto antes ou depois:
{"rotulo": "sustentado|parcial|nao_sustentado", "justificativa": "uma frase"}"""

# v1: só as definições (linha de base). Texto recuperado do prompt gravado em juiz-v1-ajuste.jsonl.
# v2: tira a ambiguidade da v1 (contradição com a decisão; curto não é genérico). Calibrada nos 20 de ajuste.
INSTRUCOES = {
    "v1": INICIO + """\
- sustentado: tudo o que o motivo afirma está no objeto ou nos itens, e o motivo justifica a decisão.
- parcial: o essencial está certo, mas o motivo traz algo genérico, exagerado, que não está nos itens, \
ou que não combina bem com a decisão.
- nao_sustentado: o motivo é inventado, genérico a ponto de servir para qualquer licitação, \
contradiz os itens, ou não justifica a decisão.
""" + FIM,
    "v2": INICIO + """\
- sustentado: tudo o que o motivo afirma está no objeto ou nos itens, e o motivo justifica a decisão.
- parcial: o essencial está certo e justifica a decisão, mas o motivo traz algo exagerado \
ou que não está nos itens.
- nao_sustentado: o motivo é inventado, genérico, contradiz os itens, ou contradiz a decisão.

Regras:
- Se o motivo contradiz a decisão (por exemplo, diz que nenhum item é de TI e a decisão é duvida), \
o rótulo é nao_sustentado.
- Motivo curto não é motivo genérico. Genérico é o que serviria para qualquer licitação, como uma lista \
do que a empresa faz ou não faz sem citar o objeto ou os itens. Um motivo curto e verdadeiro é sustentado.
""" + FIM,
}


def montar_prompt(c, decisao, motivo):
    return f"""{INSTRUCOES[VERSAO]}

Objeto da licitação:
{c.get("objetoCompra", "")}

Itens:
{resumo_itens(c) or "- (sem itens)"}

Decisão do classificador: {decisao}
Motivo do classificador: {motivo}"""


def ler_casos():
    """Junta a amostra escondida com o rótulo humano e filtra pela PARTE."""
    humanos = {}
    with PLANILHA.open(encoding="utf-8-sig") as f:
        for linha in csv.DictReader(f, delimiter=";"):
            humanos[int(linha["n"])] = linha["rotulo_humano"].strip()
    with AMOSTRA.open(encoding="utf-8") as f:
        casos = [json.loads(linha) for linha in f]
    for caso in casos:
        caso["humano"] = humanos[caso["n"]]
    return [c for c in casos if c["parte"] == PARTE]


def julgar(llm, handler, caso, c):
    prompt = montar_prompt(c, caso["decisao"], caso["motivo"])
    while True:
        try:
            inicio = time.perf_counter()
            resposta = llm.invoke(prompt, config={"callbacks": [handler], "run_name": f"juiz-{caso['n']}"})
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
        "n": caso["n"],
        "numeroControlePNCP": caso["numeroControlePNCP"],
        "origem": caso["origem"],
        "parte": caso["parte"],
        "versao": VERSAO,
        "humano": caso["humano"],
        "juiz": dados.get("rotulo"),
        "justificativa": dados.get("justificativa"),
        "json_ok": erro is None,
        "erro": erro,
        "latencia_s": round(time.perf_counter() - inicio, 2),
        "prompt": prompt,
        "resposta_bruta": resposta.text,
    }


def main():
    if PARTE not in ("ajuste", "teste") or VERSAO not in INSTRUCOES:
        raise SystemExit(f"Use: juiz ajuste|teste {'|'.join(INSTRUCOES)}")
    load_dotenv()
    contratacoes = ler_jsonl(CONTRATACOES)
    casos = ler_casos()
    feitos = {}
    if SAIDA.exists():
        feitos = {json.loads(linha)["n"]: json.loads(linha) for linha in SAIDA.open(encoding="utf-8")}

    llm = criar("groq")
    handler = CallbackHandler()
    resultados = list(feitos.values())
    for k, caso in enumerate(casos, 1):
        if caso["n"] in feitos:
            continue
        r = julgar(llm, handler, caso, contratacoes[caso["numeroControlePNCP"]])
        if r is None:
            print("Cota do dia acabou. Rode de novo amanhã: ele continua de onde parou.")
            break
        with SAIDA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        resultados.append(r)
        marca = "OK  " if r["juiz"] == r["humano"] else "DIFF"
        print(f"[{k}/{len(casos)}] n={r['n']:>2} {marca} humano={r['humano']:<14} juiz={r['juiz']}  {r['justificativa']}")

    acertos = sum(r["juiz"] == r["humano"] for r in resultados)
    print(f"\n{VERSAO}/{PARTE}: juiz concorda com você em {acertos} de {len(resultados)}")
    print("pares (humano, juiz):", Counter((r["humano"], r["juiz"]) for r in resultados if r["juiz"] != r["humano"]))
    get_client().flush()


if __name__ == "__main__":
    main()
