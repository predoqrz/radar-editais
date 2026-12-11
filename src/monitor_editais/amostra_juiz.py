"""Etapa 6: sorteia 40 motivos para o gabarito do juiz (rotulados à mão, sem saber o modelo)."""

import csv
import json
import random
from collections import Counter
from pathlib import Path

from monitor_editais.auditoria import CONTRATACOES, ler_jsonl

MOTIVOS_3B = Path("data/resultados/linha_base.jsonl")  # etapa 1, qwen2.5:3b
MOTIVOS_GROQ = Path("data/resultados/groq.jsonl")  # etapa 3, gpt-oss-120b

PLANILHA = Path("data/gabarito/juiz.csv")  # o que você abre e rotula
AMOSTRA = Path("data/gabarito/juiz_amostra.jsonl")  # origem e parte, escondidas

SEMENTE = 42
MAX_ITENS = 20  # os mesmos 20 que o classificador leu


def suspeito(motivo):
    """Motivo copiado do perfil (a lista do que a empresa não faz) ou do exemplo do prompt."""
    m = (motivo or "").lower()
    return "toner" in m or m.strip() == "frase curta"


def sortear(ids, n, rng):
    return sorted(rng.sample(sorted(ids), n)) if len(ids) > n else sorted(ids)


def selecionar_3b(r3b, rng):
    """10 suspeitos (todos) + 1 encaixa + 9 dúvidas + 10 não encaixa, sem repetir."""
    suspeitos = [i for i in r3b if suspeito(r3b[i]["motivo"])]
    resto = [i for i in r3b if i not in suspeitos and r3b[i]["decisao"] is not None]

    def por_decisao(d):
        return [i for i in resto if r3b[i]["decisao"] == d]

    return ([(i, "3b_suspeito") for i in sorted(suspeitos)]
            + [(i, "3b_encaixa") for i in sortear(por_decisao("encaixa"), 1, rng)]
            + [(i, "3b_duvida") for i in sortear(por_decisao("duvida"), 9, rng)]
            + [(i, "3b_nao") for i in sortear(por_decisao("nao_encaixa"), 10, rng)])


def selecionar_groq(rgq, rng):
    """5 encaixa + 2 dúvidas (todos) + 3 não encaixa sorteados."""
    def por_decisao(d):
        return [i for i in rgq if rgq[i]["decisao"] == d]

    return ([(i, "groq_encaixa") for i in sorted(por_decisao("encaixa"))]
            + [(i, "groq_duvida") for i in sorted(por_decisao("duvida"))]
            + [(i, "groq_nao") for i in sortear(por_decisao("nao_encaixa"), 3, rng)])


def dividir(escolhidos, rng):
    """Metade ajuste, metade teste, dentro de cada origem."""
    parte = {}
    for origem in ("3b", "groq"):
        da_origem = [(i, e) for i, e in escolhidos if e.startswith(origem)]
        rng.shuffle(da_origem)
        meio = len(da_origem) // 2
        for k, chave in enumerate(da_origem):
            parte[chave] = "ajuste" if k < meio else "teste"
    return parte


def resumo_itens(c):
    itens = c.get("itens", [])
    linhas = [f"- {i.get('descricao', '')[:120]}" for i in itens[:MAX_ITENS]]
    if len(itens) > MAX_ITENS:
        linhas.append(f"(+ {len(itens) - MAX_ITENS} itens que o modelo não leu)")
    return "\n".join(linhas)


def main():
    if PLANILHA.exists():
        raise SystemExit(f"{PLANILHA} já existe e pode ter rótulos humanos. Apague à mão se quiser sortear de novo.")
    contratacoes = ler_jsonl(CONTRATACOES)
    r3b, rgq = ler_jsonl(MOTIVOS_3B), ler_jsonl(MOTIVOS_GROQ)

    rng = random.Random(SEMENTE)
    escolhidos = selecionar_3b(r3b, rng) + selecionar_groq(rgq, rng)
    parte = dividir(escolhidos, rng)
    rng.shuffle(escolhidos)

    with AMOSTRA.open("w", encoding="utf-8") as f:
        for n, (id_, estrato) in enumerate(escolhidos, 1):
            r = (r3b if estrato.startswith("3b") else rgq)[id_]
            f.write(json.dumps({
                "n": n, "numeroControlePNCP": id_, "estrato": estrato,
                "origem": estrato.split("_")[0], "parte": parte[(id_, estrato)],
                "decisao": r["decisao"], "motivo": r["motivo"],
            }, ensure_ascii=False) + "\n")

    with PLANILHA.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["n", "numeroControlePNCP", "objeto", "itens", "decisao", "motivo",
                    "rotulo_humano", "observacao"])
        for n, (id_, estrato) in enumerate(escolhidos, 1):
            r = (r3b if estrato.startswith("3b") else rgq)[id_]
            c = contratacoes[id_]
            w.writerow([n, id_, c.get("objetoCompra", ""), resumo_itens(c),
                        r["decisao"], r["motivo"], "", ""])

    print(Counter(e for _, e in escolhidos))
    print(Counter(parte.values()))


if __name__ == "__main__":
    main()
