"""Mostra a decisão e o motivo de cada caso de um arquivo de resultados."""

import json
import sys

for linha in open(sys.argv[1], encoding="utf-8"):
    r = json.loads(linha)
    print(f"{r['numeroControlePNCP'][:22]}  {str(r.get('decisao')):<12} {r.get('motivo')}")
