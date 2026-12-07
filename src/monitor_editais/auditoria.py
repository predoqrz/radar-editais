"""Etapa 2: sorteia 30 contratações para auditoria manual, sem mostrar os rótulos."""

import csv
import json
import random
from pathlib import Path
from collections import Counter

CONTRATACOES = Path("data/raw/contratacoes.jsonl")
PRE_ROTULOS = Path("data/gabarito/pre_rotulos.jsonl")
MODELO = Path("data/resultados/linha_base.jsonl")

PLANILHA = Path("data/gabarito/auditoria.csv")  # o que você abre e preenche (sem rótulos)
AMOSTRA = Path("data/gabarito/amostra.jsonl")  # os rótulos escondidos, para comparar depois

TAMANHO = 40
SEMENTE = 42
MAX_ITENS_PLANILHA = 15  # itens mostrados por contratação na planilha


def ler_jsonl(caminho):
    """Lê um .jsonl e devolve um dict {numeroControlePNCP: registro}."""
    with caminho.open(encoding="utf-8") as f:
        registros = [json.loads(linha) for linha in f]
    return {r["numeroControlePNCP"]: r for r in registros}


def selecionar(regra, modelo, rng):
    """Devolve lista de (numeroControlePNCP, estrato), com TAMANHO elementos."""
    ids = sorted(regra)
    est1 = [i for i in ids if regra[i]["rotulo"] != "nao_encaixa"]
    discordam = [i for i in ids
                 if i not in est1 and modelo[i]["decisao"] != regra[i]["rotulo"]]

    vagas = TAMANHO - len(est1)
    est2 = sorted(rng.sample(discordam, vagas)) if len(discordam) > vagas else discordam

    resto = [i for i in ids if i not in est1 and i not in discordam]
    est3 = rng.sample(resto, TAMANHO - len(est1) - len(est2))

    return ([(i, "positivo_regra") for i in est1]
            + [(i, "discordancia") for i in est2]
            + [(i, "negativo_sorteado") for i in est3])


def resumo_itens(c):
    """Texto com as descrições dos primeiros MAX_ITENS_PLANILHA itens, uma por linha."""
    itens = c.get("itens", [])
    linhas = [f"- {i.get('descricao', '')[:120]}" for i in itens[:MAX_ITENS_PLANILHA]]
    if len(itens) > MAX_ITENS_PLANILHA:
        linhas.append(f"(+ {len(itens) - MAX_ITENS_PLANILHA} itens)")
    return "\n".join(linhas)


def main():
    if PLANILHA.exists():
        raise SystemExit(f"{PLANILHA} já existe e pode ter rótulos humanos. Apague à mão se quiser sortear de novo.")
    contratacoes = ler_jsonl(CONTRATACOES)
    regra = ler_jsonl(PRE_ROTULOS)
    modelo = ler_jsonl(MODELO)

    rng = random.Random(SEMENTE)
    escolhidos = selecionar(regra, modelo, rng)
    rng.shuffle(escolhidos)

    with AMOSTRA.open("w", encoding="utf-8") as f:
        for id_, estrato in escolhidos:
            f.write(json.dumps({
                "numeroControlePNCP": id_,
                "estrato": estrato,
                "rotulo_regra": regra[id_]["rotulo"],
                "rotulo_modelo": modelo[id_]["decisao"],
            }, ensure_ascii=False) + "\n")

    with PLANILHA.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["n", "numeroControlePNCP", "objeto", "itens", "rotulo_humano", "observacao"])
        for n, (id_, _) in enumerate(escolhidos, 1):
            c = contratacoes[id_]
            w.writerow([n, id_, c.get("objetoCompra", ""), resumo_itens(c), "", ""])

    print(Counter(estrato for _, estrato in escolhidos))


if __name__ == "__main__":
    main()
