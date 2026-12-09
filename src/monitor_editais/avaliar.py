"""Etapa 2: monta o gabarito híbrido e mede a regra e o modelo contra ele."""

import csv
import sys
import json
from pathlib import Path

from monitor_editais.auditoria import ler_jsonl

PRE_ROTULOS = Path("data/gabarito/pre_rotulos.jsonl")
MODELO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/resultados/linha_base.jsonl")
AUDITORIA = Path("data/gabarito/auditoria.csv")
GABARITO = Path("data/gabarito/gabarito.jsonl")  # o gabarito final, usado nas próximas etapas


def ler_auditoria():
    """Devolve {numeroControlePNCP: rotulo_humano} da planilha auditada."""
    with AUDITORIA.open(encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    return {r["numeroControlePNCP"]: r["rotulo_humano"].strip() for r in linhas}


def metricas(pares, positivos):
    """Precisão e recall do "encaixa".

    pares: lista de (previsto, verdadeiro).
    positivos: rótulos previstos que contam como positivo, ex.: {"encaixa"}
               ou {"encaixa", "duvida"}.
    O verdadeiro é positivo só quando é "encaixa".
    """
    vp = sum(1 for p, v in pares if p in positivos and v == "encaixa")
    fp = sum(1 for p, v in pares if p in positivos and v != "encaixa")
    fn = sum(1 for p, v in pares if p not in positivos and v == "encaixa")
    precisao = round(vp / (vp + fp), 2) if vp + fp else None
    recall = round(vp / (vp + fn), 2) if vp + fn else None
    return {"vp": vp, "fp": fp, "fn": fn, "precisao": precisao, "recall": recall}


def concordancia(pares):
    """Fração de pares em que previsto == verdadeiro."""
    return sum(previsto == verdadeiro for previsto, verdadeiro in pares) / len(pares)


def main():
    regra = ler_jsonl(PRE_ROTULOS)
    modelo = ler_jsonl(MODELO)
    humano = ler_auditoria()

    gabarito = {i: humano.get(i, r["rotulo"]) for i, r in regra.items()}
    with GABARITO.open("w", encoding="utf-8") as f:
        for i in sorted(gabarito):
            fonte = "humano" if i in humano else "regra"
            f.write(json.dumps({"numeroControlePNCP": i, "rotulo": gabarito[i], "fonte": fonte},
                               ensure_ascii=False) + "\n")

    print("A. Regra x humano (40 auditados)")
    pares_a = [(regra[i]["rotulo"], humano[i]) for i in humano]
    print(f"   concordância: {concordancia(pares_a):.0%}")
    for i in sorted(humano):
        if regra[i]["rotulo"] != humano[i]:
            print(f"   {i[:22]}  regra={regra[i]['rotulo']}  humano={humano[i]}")

    print("\nB. Modelo x humano (40 auditados)")
    pares_b = [(modelo[i]["decisao"], humano[i]) for i in humano]
    print("   estrito:    ", metricas(pares_b, {"encaixa"}))
    print("   com revisão:", metricas(pares_b, {"encaixa", "duvida"}))
    if len(modelo) < len(gabarito):
        print(f"\nC. pulado: o modelo rodou {len(modelo)} de {len(gabarito)} casos")
        return
    print("\nC. Modelo x gabarito (200)")
    pares_c = [(modelo[i]["decisao"], gabarito[i]) for i in gabarito]
    print("   estrito:    ", metricas(pares_c, {"encaixa"}))
    print("   com revisão:", metricas(pares_c, {"encaixa", "duvida"}))
    duvidas = sum(1 for previsto, _ in pares_c if previsto == "duvida")
    print(f"   taxa de duvida: {duvidas} de {len(pares_c)}")


if __name__ == "__main__":
    main()
