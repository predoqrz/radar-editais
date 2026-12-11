"""Etapa 6: concordância entre o juiz e o gabarito humano, por versão do prompt e por parte.

Uso:
    uv run python -m monitor_editais.avaliar_juiz
"""

import json
from collections import Counter
from pathlib import Path

from monitor_editais.juiz import INSTRUCOES, ROTULOS

RESULTADOS = Path("data/resultados")


def ler(versao, parte):
    caminho = RESULTADOS / f"juiz-{versao}-{parte}.jsonl"
    if not caminho.exists():
        return None
    with caminho.open(encoding="utf-8") as f:
        return [json.loads(linha) for linha in f]


def kappa(registros):
    """Kappa de Cohen entre humano e juiz: o acordo descontado do acordo esperado por acaso."""
    n = len(registros)
    acordo = sum(r["humano"] == r["juiz"] for r in registros) / n
    humano = Counter(r["humano"] for r in registros)
    juiz = Counter(r["juiz"] for r in registros)
    acaso = sum(humano[k] * juiz[k] for k in ROTULOS) / (n * n)
    return acordo, (acordo - acaso) / (1 - acaso) if acaso < 1 else 0.0


def generosidade(registros):
    """Quantas vezes o juiz deu um rótulo melhor e pior que o humano (sustentado > parcial > nao_sustentado)."""
    nota = {"sustentado": 2, "parcial": 1, "nao_sustentado": 0}
    validos = [r for r in registros if r["juiz"] in nota]
    mais = sum(nota[r["juiz"]] > nota[r["humano"]] for r in validos)
    menos = sum(nota[r["juiz"]] < nota[r["humano"]] for r in validos)
    return mais, menos


def matriz(registros):
    contagem = Counter((r["humano"], r["juiz"]) for r in registros)
    linhas = [f"{'humano \\ juiz':<16}" + "".join(f"{k:>16}" for k in ROTULOS)]
    for h in ROTULOS:
        linhas.append(f"{h:<16}" + "".join(f"{contagem[(h, j)]:>16}" for j in ROTULOS))
    return "\n".join(linhas)


def main():
    for parte in ("ajuste", "teste"):
        for versao in INSTRUCOES:
            registros = ler(versao, parte)
            if not registros:
                continue
            acordo, k = kappa(registros)
            json_ok = sum(r["json_ok"] for r in registros)
            print(f"\n== {versao} / {parte}: {len(registros)} casos, JSON válido {json_ok}/{len(registros)}")
            print(f"acordo {acordo:.0%}  kappa {k:.2f}")
            for origem in ("3b", "groq"):
                da_origem = [r for r in registros if r["origem"] == origem]
                certos = sum(r["humano"] == r["juiz"] for r in da_origem)
                mais, menos = generosidade(da_origem)
                print(f"  {origem:<5} acordo {certos}/{len(da_origem)}  juiz mais generoso {mais}, mais duro {menos}")
            print(matriz(registros))


if __name__ == "__main__":
    main()
