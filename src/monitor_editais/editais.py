"""Etapa 4: baixa o PDF principal de 20 contratações (os casos de TI + sorteio) para o RAG."""

import json
import random
import time
from pathlib import Path

import httpx

from monitor_editais.auditoria import ler_jsonl
from monitor_editais.coleta import PNCP, get_json

ENTRADA = Path("data/raw/contratacoes.jsonl")
GABARITO = Path("data/gabarito/gabarito.jsonl")
PASTA = Path("data/editais")  # um PDF por contratação
LISTA = PASTA / "editais.jsonl"  # qual documento foi escolhido para cada uma
TOTAL = 20
SEMENTE = 42
PREFERENCIA = ["Edital", "Termo de Referência"]  # o primeiro tipo que existir vence


def listar_arquivos(client, c):
    """Devolve a lista de documentos da contratação (vazia se a API responder 404)."""
    cnpj = c["orgaoEntidade"]["cnpj"]
    url = f"{PNCP}/orgaos/{cnpj}/compras/{c['anoCompra']}/{c['sequencialCompra']}/arquivos"
    try:
        return get_json(client, url) or []
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return []
        raise


def escolher_documento(arquivos):
    """Escolhe o documento principal pela PREFERENCIA; None se nenhum servir."""
    ativos = [a for a in arquivos if a.get("statusAtivo")]
    for tipo in PREFERENCIA:
        for a in ativos:
            if a.get("tipoDocumentoNome") == tipo:
                return a
    return None


def baixar(client, url, destino):
    """Baixa o arquivo para `destino`, com nova tentativa; confere se começa com %PDF."""
    if destino.exists():
        return True
    for i in range(4):
        try:
            r = client.get(url)
        except httpx.TransportError as e:
            print(f"  erro de rede ({e.__class__.__name__}), tentativa {i + 1}")
            time.sleep(2**i)
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            print(f"  HTTP {r.status_code}, esperando {2**i}s")
            time.sleep(2**i)
            continue
        r.raise_for_status()
        if not r.content.startswith(b"%PDF"):
            return False
        destino.write_bytes(r.content)
        return True
    raise RuntimeError(f"desisti depois de 4 tentativas: {url}")


def main():
    with ENTRADA.open(encoding="utf-8") as f:
        contratacoes = [json.loads(linha) for linha in f]
    ti = {i for i, g in ler_jsonl(GABARITO).items() if g["rotulo"] == "encaixa"}
    primeiro = [c for c in contratacoes if c["numeroControlePNCP"] in ti]
    resto = [c for c in contratacoes if c["numeroControlePNCP"] not in ti]
    random.Random(SEMENTE).shuffle(resto)

    PASTA.mkdir(parents=True, exist_ok=True)
    feitos = ler_jsonl(LISTA) if LISTA.exists() else {}
    n = len(feitos)
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        for c in primeiro + resto:
            if n >= TOTAL:
                break
            id_ = c["numeroControlePNCP"]
            if id_ in feitos:
                continue
            time.sleep(0.2)
            doc = escolher_documento(listar_arquivos(client, c))
            if doc is None:
                print(f"  {id_[:22]}: sem edital nem termo de referência")
                continue
            cnpj = c["orgaoEntidade"]["cnpj"]
            destino = PASTA / f"{cnpj}-{c['anoCompra']}-{c['sequencialCompra']}.pdf"
            if not baixar(client, doc["url"], destino):
                print(f"  {id_[:22]}: o arquivo não é PDF")
                continue
            n += 1
            registro = {
                "numeroControlePNCP": id_,
                "tipo": doc["tipoDocumentoNome"],
                "titulo": doc["titulo"],
                "url": doc["url"],
                "arquivo": destino.name,
                "ti": id_ in ti,
            }
            with LISTA.open("a", encoding="utf-8") as f:
                f.write(json.dumps(registro, ensure_ascii=False) + "\n")
            print(f"[{n}/{TOTAL}] {id_[:22]} | {doc['tipoDocumentoNome']} | {destino.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
