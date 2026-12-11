"""Etapa 4: busca os trechos mais parecidos com uma pergunta, dentro de um edital."""

import sys

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

from monitor_editais.indexar import COLECAO, MODELO, PASTA

K = 4  # trechos devolvidos


def buscar(id_pncp, pergunta, k=K):
    """Devolve [(trecho, distância)] só dos trechos daquele edital."""
    store = Chroma(
        collection_name=COLECAO,
        embedding_function=OllamaEmbeddings(model=MODELO),
        persist_directory=str(PASTA),
    )
    return store.similarity_search_with_score(pergunta, k=k, filter={"numeroControlePNCP": id_pncp})


def main():
    id_pncp, pergunta = sys.argv[1], sys.argv[2]
    for n, (doc, dist) in enumerate(buscar(id_pncp, pergunta), start=1):
        print(f"\n[{n}] página {doc.metadata['pagina']}  distância {dist:.3f}")
        print(doc.page_content[:400])


if __name__ == "__main__":
    main()
