"""Coleta contratações publicadas no PNCP e salva em data/raw/."""

import json
import time
from datetime import date, timedelta
from pathlib import Path

import httpx

CONSULTA = "https://pncp.gov.br/api/consulta/v1"  # API de busca
PNCP = "https://pncp.gov.br/api/pncp/v1"  # API de detalhes (itens, arquivos)
MODALIDADES = {6: "Pregão - Eletrônico", 8: "Dispensa", 4: "Concorrência - Eletrônica"}
POR_MODALIDADE = 70
TOTAL = 200
SAIDA = Path("data/raw/contratacoes.jsonl")


def get_json(client, url, params=None, tentativas=4):
    """GET com nova tentativa e espera crescente em erro temporário."""
    for i in range(tentativas):
        try:
            r = client.get(url, params=params)
        except httpx.TransportError as e:  # timeout, conexão caiu
            print(f"  erro de rede ({e.__class__.__name__}), tentativa {i + 1}")
            time.sleep(2**i)
            continue
        if r.status_code == 204:  # sem conteúdo
            return None
        if r.status_code in (429, 500, 502, 503, 504):  # temporário
            print(f"  HTTP {r.status_code}, esperando {2**i}s")
            time.sleep(2**i)
            continue
        r.raise_for_status()  # outro erro (400, 404): falha alto
        return r.json()
    raise RuntimeError(f"desisti depois de {tentativas} tentativas: {url}")


def coletar_contratacoes(client, inicio, fim, modalidade, limite):
    """Pagina /contratacoes/publicacao até juntar `limite` registros."""
    resultado, pagina = [], 1
    while len(resultado) < limite:
        dados = get_json(client, f"{CONSULTA}/contratacoes/publicacao", {
            "dataInicial": inicio.strftime("%Y%m%d"),
            "dataFinal": fim.strftime("%Y%m%d"),
            "codigoModalidadeContratacao": modalidade,
            "pagina": pagina,
            "tamanhoPagina": 50,  # máximo aceito pela API
        })
        if not dados or not dados.get("data"):
            break
        resultado.extend(dados["data"])
        if dados.get("paginasRestantes", 0) == 0:
            break
        pagina += 1
        time.sleep(0.2)
    return resultado[:limite]


def coletar_itens(client, c):
    """Busca TODOS os itens de uma contratação, página por página."""
    cnpj = c["orgaoEntidade"]["cnpj"]
    url = f"{PNCP}/orgaos/{cnpj}/compras/{c['anoCompra']}/{c['sequencialCompra']}/itens"
    itens, pagina, tamanho = [], 1, 50
    while True:
        lote = get_json(client, url, {"pagina": pagina, "tamanhoPagina": tamanho}) or []
        itens.extend(lote)
        if len(lote) < tamanho:  # página incompleta: era a última
            return itens
        pagina += 1
        time.sleep(0.2)


def main():
    fim = date(2026, 11, 30)
inicio = date(2026, 11, 24)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)

    with httpx.Client(timeout=30) as client:
        contratacoes = []
        for codigo, nome in MODALIDADES.items():
            lote = coletar_contratacoes(client, inicio, fim, codigo, POR_MODALIDADE)
            print(f"{nome}: {len(lote)} contratações")
            contratacoes.extend(lote)

        contratacoes = contratacoes[:TOTAL]
        for n, c in enumerate(contratacoes, 1):
            c["itens"] = coletar_itens(client, c)
            print(f"[{n}/{len(contratacoes)}] {c['numeroControlePNCP']}: {len(c['itens'])} itens")
            time.sleep(0.2)

    with SAIDA.open("w", encoding="utf-8") as f:
        for c in contratacoes:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"\nSalvo: {SAIDA} ({len(contratacoes)} contratações)")


if __name__ == "__main__":
    main()