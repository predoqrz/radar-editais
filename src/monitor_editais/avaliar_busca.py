"""Etapa 4: mede o recall@4 da busca contra o gabarito da habilitação técnica."""

import csv
import re
from pathlib import Path
from statistics import median

from monitor_editais.buscar import K, buscar

GABARITO = Path("data/gabarito/habilitacao.csv")
PERGUNTAS = {
    "literal": "exigência de atestado de capacidade técnica",
    "parafrase": "a empresa precisa comprovar que já fez serviço parecido antes?",
}


def ler_gabarito():
    """Devolve a lista de casos com exige (bool), paginas (set de int) e fonte."""
    casos = []
    with GABARITO.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if not r["n"]:
                continue  # linhas vazias que o Excel deixou no fim
            casos.append({
                "id": r["numeroControlePNCP"],
                "exige": r["exige_atestado"].strip().lower() in ("sim", "s"),
                "paginas": {int(p) for p in re.findall(r"\d+", r["paginas"])},
                "fonte": r["fonte"],
            })
    return casos


def main():
    casos = ler_gabarito()
    for nome, pergunta in PERGUNTAS.items():
        print(f"\n=== {nome}: {pergunta}")
        acertos = {"humano": [], "claude": []}
        dist_sim, dist_nao = [], []
        for c in casos:
            resultado = buscar(c["id"], pergunta)
            paginas = [doc.metadata["pagina"] for doc, _ in resultado]
            primeira = resultado[0][1] if resultado else None
            if c["exige"]:
                acertou = bool(c["paginas"] & set(paginas))
                acertos[c["fonte"]].append(acertou)
                dist_sim.append(primeira)
                print(f"  {c['id'][:22]}  {'OK  ' if acertou else 'ERRO'}  devolveu {paginas}  gabarito {sorted(c['paginas'])}")
            else:
                dist_nao.append(primeira)
        total = acertos["humano"] + acertos["claude"]
        print(f"  recall@{K}: {sum(total)}/{len(total)}"
              f"  (humano {sum(acertos['humano'])}/{len(acertos['humano'])},"
              f" claude {sum(acertos['claude'])}/{len(acertos['claude'])})")
        print(f"  distância do 1º lugar: sim mediana {median(dist_sim):.3f}"
              f" [{min(dist_sim):.3f}-{max(dist_sim):.3f}],"
              f" nao mediana {median(dist_nao):.3f} [{min(dist_nao):.3f}-{max(dist_nao):.3f}]")


if __name__ == "__main__":
    main()
