"""Etapa 2: pré-rótulo das 200 contratações por regra sobre os itens."""

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ENTRADA = Path("data/raw/contratacoes.jsonl")
SAIDA = Path("data/gabarito/pre_rotulos.jsonl")

# Parcela do valor estimado em itens de TI
LIMITE_ENCAIXA = 0.50  # acima disso: encaixa
LIMITE_DUVIDA = 0.10  # entre os dois: duvida; abaixo: nao_encaixa

# Palavras de TI. Comparadas sem acento e em minúsculas, no começo de palavra.
TI = [
    "computador", "notebook", "desktop", "servidor de rede", "storage", "ssd",
    "switch", "roteador", "access point", "rede logica", "cabeamento estruturado",
    "firewall", "nobreak", "monitor", "impressora", "outsourcing de impressao",
    "software", "licenca de uso", "hospedagem", "e-mail", "nuvem", "backup",
    "antivirus", "service desk", "suporte tecnico",
]

# Se o item tiver qualquer uma destas, ele NÃO conta como TI (vence a lista de cima).
EXCLUI = [
    "tinta", "cilindro", "toner", "bobina", "ribbon", "etiqueta", "papel",  # suprimento
    "mesa", "cadeira", "armario",  # mobiliário
    "cardiac", "multiparametr", "sinais vitais", "glicose", "ecg", "desfibril",  # saúde
    "cftv", "camera", "circuito fechado", "circuito interno",  # fora do perfil
    "desenvolvimento",  # software sob encomenda: fora do perfil
]

# NCM com 4 dígitos que são TI: computador, rede, impressora
NCM_TI = ("8471", "8517", "8443")


def normalizar(texto):
    """Minúsculas e sem acento: 'Lógica' vira 'logica'."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(ch for ch in sem_acento if unicodedata.category(ch) != "Mn")
    return sem_acento.lower()
    

def tem_palavra(texto, palavras):
    """True se alguma palavra aparece no começo de uma palavra do texto."""
    return any(re.search(r"\b" + re.escape(p), texto) for p in palavras)


def item_e_ti(item):
    """Decide se UM item é de TI."""
    texto = normalizar(item.get("descricao") or "")
    if tem_palavra(texto, EXCLUI):
        return False
    ncm = str(item.get("ncmNbsCodigo") or "")
    if ncm.startswith(NCM_TI):
        return True
    return tem_palavra(texto, TI)


def rotular(c):
    """Devolve (rotulo, parcela_ti, descricoes_ti) para uma contratação."""
    itens = c.get("itens", [])
    eh_ti = [item_e_ti(i) for i in itens]
    valores = [i.get("valorTotal") or 0 for i in itens]
    total = sum(valores)

    if total > 0:
        parcela = sum(v for v, t in zip(valores, eh_ti) if t) / total
    elif itens:  # valor sigiloso ou zerado: conta itens
        parcela = sum(eh_ti) / len(itens)
    else:
        parcela = 0.0

    if parcela > LIMITE_ENCAIXA:
        rotulo = "encaixa"
    elif parcela >= LIMITE_DUVIDA:
        rotulo = "duvida"
    else:
        rotulo = "nao_encaixa"

    descricoes = [i.get("descricao", "")[:80] for i, t in zip(itens, eh_ti) if t]
    return rotulo, parcela, descricoes


def main():
    with ENTRADA.open(encoding="utf-8") as f:
        contratacoes = [json.loads(linha) for linha in f]
    SAIDA.parent.mkdir(parents=True, exist_ok=True)

    contagem = Counter()
    with SAIDA.open("w", encoding="utf-8") as f:
        for c in contratacoes:
            rotulo, parcela, descricoes = rotular(c)
            contagem[rotulo] += 1
            f.write(json.dumps({
                "numeroControlePNCP": c["numeroControlePNCP"],
                "rotulo": rotulo,
                "parcela_ti": round(parcela, 3),
                "objetoCompra": c.get("objetoCompra", "")[:150],
                "descricoes_ti": descricoes,
            }, ensure_ascii=False) + "\n")
    print(contagem)


if __name__ == "__main__":
    main()
