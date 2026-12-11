"""Classifica as contratações com o modelo escolhido (ollama, groq ou gemini), com retomada e espera no 429."""

import json
import sys
import time
from pathlib import Path

import yaml
from dotenv import load_dotenv
from google.genai.errors import ServerError
from groq import APIStatusError, InternalServerError, RateLimitError
from langchain_core.exceptions import ModelRateLimitError
from monitor_editais.auditoria import AMOSTRA, ler_jsonl
from monitor_editais.modelos import criar
from langfuse import get_client
from langfuse.langchain import CallbackHandler

ENTRADA = Path("data/raw/contratacoes.jsonl")
NOME = sys.argv[1] if len(sys.argv) > 1 else "ollama"  # ollama, groq ou gemini
SAIDA = Path(f"data/resultados/{NOME}.jsonl")  # linha_base.jsonl e perfil_v2.jsonl: Ollama nas etapas 1 e 2
PERFIL = Path("config/perfil.yaml")
MAX_ITENS = 20  # itens que entram no prompt (uma contratação tem 761)
LIMITE = None  # teste com 2; None roda todos os casos selecionados


def montar_prompt(perfil, c):
    """Devolve o texto do prompt para uma contratação."""
    objeto = c.get("objetoCompra", "")
    descricoes = [i.get("descricao", "") for i in c.get("itens", [])[:MAX_ITENS]]
    itens = "\n".join(f"- {d}" for d in descricoes) or "- (sem itens)"
    atua = "\n".join(f"- {x}" for x in perfil["atua_com"])
    nao_atua = "\n".join(f"- {x}" for x in perfil["nao_atua_com"])
    politica = "\n".join(f"- {x}" for x in perfil.get("politica_de_lote", []))
    return f"""Você faz triagem de licitações para uma integradora de TI.

A empresa ATUA com:
{atua}

A empresa NÃO atua com:
{nao_atua}

Regras para lotes (a empresa precisa entregar o lote inteiro):
{politica}

Licitação:
Objeto: {objeto}
Itens:
{itens}

Responda apenas com um JSON neste formato, sem nenhum texto antes ou depois:
{{"decisao": "encaixa", "confianca": 0.8, "motivo": "frase curta"}}

O campo decisao deve ser "encaixa", "nao_encaixa" ou "duvida"."""



def interpretar(texto):
    """Tenta ler o JSON da resposta. Devolve (dict, None) ou (None, erro)."""
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as e:
        return None, f"json inválido: {e.msg}"
    if not isinstance(dados, dict):
        return None, "json não é um objeto"
    return dados, None


def classificar(llm, handler, perfil, c):
    """Chama o modelo para uma contratação e devolve um registro com métricas."""
    prompt = montar_prompt(perfil, c)
    inicio = time.perf_counter()
    resposta = llm.invoke(prompt, config={"callbacks": [handler], "run_name": c["numeroControlePNCP"]})
    latencia = time.perf_counter() - inicio
    uso = resposta.usage_metadata or {}
    dados, erro = interpretar(resposta.text)
    dados = dados or {}
    return {
        "numeroControlePNCP": c["numeroControlePNCP"],
        "decisao": dados.get("decisao"),
        "confianca": dados.get("confianca"),
        "motivo": dados.get("motivo"),
        "json_ok": erro is None,
        "erro": erro,
        "latencia_s": round(latencia, 2),
        "tokens_entrada": uso.get("input_tokens"),
        "tokens_saida": uso.get("output_tokens"),
        "resposta_bruta": resposta.text,
    }


def segundos_de_espera(erro):
    """Segundos a esperar num 429 por minuto; None se o limite estourado foi o diário."""
    texto = str(erro).lower()
    if "per day" in texto or "perday" in texto:
        print(f"  limite diário detectado na mensagem: {erro}")
        return None
    resposta = getattr(erro, "response", None)
    valor = resposta.headers.get("retry-after") if resposta is not None else None
    return float(valor) + 1 if valor else 60


def classificar_com_espera(llm, handler, perfil, c):
    """Chama classificar; no 429 por minuto espera e repete, no 429 diário devolve None."""
    n_429 = 0
    n_5xx = 0
    while True:
        try:
            r = classificar(llm, handler, perfil, c)
        except (RateLimitError, ModelRateLimitError) as erro:
            n_429 += 1
            espera = segundos_de_espera(erro)
            if espera is None:
                return None
            print(f"  429: esperando {espera:.0f}s")
            time.sleep(espera)
            continue
        except (ServerError, InternalServerError):
            n_5xx += 1
            if n_5xx > 3:
                raise
            print(f"  5xx: servidor sobrecarregado, esperando 60s ({n_5xx} de 3)")
            time.sleep(60)
            continue
        except APIStatusError as erro:
            if erro.status_code != 413:
                raise
            print("  413: pedido maior que o limite de tokens por minuto; caso gravado como falha")
            return {
                "numeroControlePNCP": c["numeroControlePNCP"],
                "decisao": None,
                "json_ok": False,
                "erro": "413: pedido maior que o limite de tokens por minuto",
                "latencia_s": None,
                "n_429": n_429,
            }
        r["n_429"] = n_429
        r["n_5xx"] = n_5xx
        return r

def main():
    load_dotenv()
    perfil = yaml.safe_load(PERFIL.read_text(encoding="utf-8"))
    with ENTRADA.open(encoding="utf-8") as f:
        contratacoes = [json.loads(linha) for linha in f]
    if "--todos" not in sys.argv:
        auditados = ler_jsonl(AMOSTRA)
        contratacoes = [c for c in contratacoes if c["numeroControlePNCP"] in auditados]
    feitos = ler_jsonl(SAIDA) if SAIDA.exists() else {}
    contratacoes = [c for c in contratacoes if c["numeroControlePNCP"] not in feitos][:LIMITE]

    llm = criar(NOME)
    handler = CallbackHandler()
    if NOME == "ollama":
        llm.invoke("ok")  # aquecimento: carrega o modelo na RAM, fora da medição e sem trace
    SAIDA.parent.mkdir(parents=True, exist_ok=True)

    total = len(contratacoes)
    for n, c in enumerate(contratacoes, 1):
        r = classificar_com_espera(llm, handler, perfil, c)
        if r is None:
            print("Cota do dia acabou. Rode o mesmo comando amanhã: ele retoma de onde parou.")
            break
        with SAIDA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"[{n}/{total}] {r['decisao']} | {r['latencia_s']}s | json_ok={r['json_ok']}")
        print(f"    motivo: {r.get('motivo')}")
        
    get_client().flush()


if __name__ == "__main__":
    main()
