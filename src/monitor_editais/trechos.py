"""Etapa 4: corta o texto dos editais em trechos, com o número da página, para indexar."""

import json
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from monitor_editais.auditoria import ler_jsonl

LISTA = Path("data/editais/editais.jsonl")
SAIDA = Path("data/editais/trechos.jsonl")
TAMANHO = 1000  # caracteres por trecho
SOBRA = 150  # sobreposição entre trechos vizinhos

def ler_paginas(caminho):
    """Devolve uma lista com o texto de cada página do PDF (página 1 = índice 0)."""
    return [p.extract_text() or "" for p in PdfReader(caminho).pages]


def cortar(paginas, id_pncp, splitter):
    """Corta cada página em trechos e devolve dicionários com
    numeroControlePNCP, pagina (começando em 1), ordem e texto."""
    trechos = []
    for n, texto in enumerate(paginas, start=1):
        for ordem, pedaco in enumerate(splitter.split_text(texto)):
            trechos.append({
                "numeroControlePNCP": id_pncp,
                "pagina": n,
                "ordem": ordem,
                "texto": pedaco,
            })
    return trechos


def main():
    editais = ler_jsonl(LISTA)
    splitter = RecursiveCharacterTextSplitter(chunk_size=TAMANHO, chunk_overlap=SOBRA)
    trechos = []
    for e in editais.values():
        paginas = ler_paginas(LISTA.parent / e["arquivo"])
        novos = cortar(paginas, e["numeroControlePNCP"], splitter)
        print(f"{e['numeroControlePNCP'][:22]}  {len(paginas):>4} pág  {len(novos):>5} trechos")
        trechos += novos

    with open(SAIDA, "w", encoding="utf-8") as f:
        for t in trechos:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")

    media = sum(len(t["texto"]) for t in trechos) / len(trechos)
    print(f"\nTotal: {len(trechos)} trechos de {len(editais)} editais, média de {media:.0f} caracteres")


if __name__ == "__main__":
    main()
