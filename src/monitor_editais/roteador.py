"""Etapa 3, modo produção: tenta Groq, depois Gemini, depois Ollama, e registra qual modelo respondeu."""

import json
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv
from google.genai.errors import ServerError
from groq import InternalServerError
from langfuse import get_client
from langfuse.langchain import CallbackHandler

from monitor_editais.auditoria import AMOSTRA, ler_jsonl
from monitor_editais.classificador import ENTRADA, PERFIL, classificar_com_espera
from monitor_editais.modelos import criar

ORDEM = ["groq", "gemini", "ollama"]  # do mais rápido ao que nunca falha por cota
SAIDA = Path("data/resultados/roteador.jsonl")


def classificar_roteado(llms, esgotados, handler, perfil, c):
    """Tenta cada modelo da ORDEM e devolve o registro do primeiro que responder."""
    for nome in ORDEM:
        if nome in esgotados:
            continue
        try:
            r = classificar_com_espera(llms[nome], handler, perfil, c)
        except (ServerError, InternalServerError):
            print(f"  {nome}: servidor indisponível, tentando o próximo")
            continue
        if r is None:
            print(f"  {nome}: cota do dia acabou, sai da rodada")
            esgotados.add(nome)
            continue
        if r["erro"] and r["erro"].startswith("413"):
            print(f"  {nome}: pedido grande demais, tentando o próximo")
            continue
        r["modelo"] = nome
        r["pulados"] = ORDEM.index(nome)
        return r
    raise RuntimeError(f"nenhum modelo respondeu ao caso {c['numeroControlePNCP']}")


def main():
    load_dotenv()
    perfil = yaml.safe_load(PERFIL.read_text(encoding="utf-8"))
    with ENTRADA.open(encoding="utf-8") as f:
        contratacoes = [json.loads(linha) for linha in f]
    if "--todos" not in sys.argv:
        auditados = ler_jsonl(AMOSTRA)
        contratacoes = [c for c in contratacoes if c["numeroControlePNCP"] in auditados]
    feitos = ler_jsonl(SAIDA) if SAIDA.exists() else {}
    contratacoes = [c for c in contratacoes if c["numeroControlePNCP"] not in feitos]

    llms = {nome: criar(nome) for nome in ORDEM}
    esgotados = set()
    handler = CallbackHandler()
    SAIDA.parent.mkdir(parents=True, exist_ok=True)

    total = len(contratacoes)
    for n, c in enumerate(contratacoes, 1):
        r = classificar_roteado(llms, esgotados, handler, perfil, c)
        with SAIDA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"[{n}/{total}] {r['modelo']} | {r['decisao']} | {r['latencia_s']}s")
        print(f"    motivo: {r.get('motivo')}")        

    get_client().flush()


if __name__ == "__main__":
    main()
