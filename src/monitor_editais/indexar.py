"""Etapa 4: gera os embeddings dos trechos no Ollama e grava no Chroma (em disco)."""

import json
import sys
import time
from pathlib import Path

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

TRECHOS = Path("data/editais/trechos.jsonl")
PASTA = Path("data/chroma")
MODELO = sys.argv[1] if __name__ == "__main__" and len(sys.argv) > 1 else "bge-m3"
COLECAO = f"editais_{MODELO.replace(':', '-')}"  # o Chroma não aceita ":" no nome
LOTE = 64  # trechos por chamada ao Ollama


def carregar_trechos():
    """Lê o trechos.jsonl e devolve a lista de dicionários."""
    with TRECHOS.open(encoding="utf-8") as f:
        return [json.loads(linha) for linha in f]


def id_do_trecho(t):
    """Chave única e estável: numeroControlePNCP|pagina|ordem.
    Estável porque, se o trechos.py rodar de novo com o mesmo TAMANHO, gera os mesmos ids."""
    return f"{t['numeroControlePNCP']}|{t['pagina']}|{t['ordem']}"


def main():
    trechos = carregar_trechos()
    store = Chroma(
        collection_name=COLECAO,
        embedding_function=OllamaEmbeddings(model=MODELO),
        persist_directory=str(PASTA),
    )
    feitos = set(store.get(include=[])["ids"])
    faltam = [t for t in trechos if id_do_trecho(t) not in feitos]
    print(f"{len(trechos)} trechos, {len(feitos)} já indexados, {len(faltam)} a fazer")

    inicio = time.perf_counter()
    for i in range(0, len(faltam), LOTE):
        lote = faltam[i:i + LOTE]
        store.add_texts(
            texts=[t["texto"] for t in lote],
            metadatas=[{"numeroControlePNCP": t["numeroControlePNCP"], "pagina": t["pagina"]} for t in lote],
            ids=[id_do_trecho(t) for t in lote],
        )
        feito = i + len(lote)
        decorrido = time.perf_counter() - inicio
        print(f"  {feito}/{len(faltam)}  {decorrido:.0f} s  {feito / decorrido:.1f} trechos/s")

    if faltam:
        print(f"\nIndexados {len(faltam)} trechos em {decorrido:.0f} s ({len(faltam) / decorrido:.1f} trechos/s)")


if __name__ == "__main__":
    main()
