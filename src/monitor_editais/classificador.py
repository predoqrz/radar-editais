"""Linha de base: classifica as 200 contratações com o qwen2.5:3b."""

import json
import time
from pathlib import Path

import yaml
from dotenv import load_dotenv
from langchain_ollama import ChatOllama
from langfuse import get_client
from langfuse.langchain import CallbackHandler

ENTRADA = Path("data/raw/contratacoes.jsonl")
SAIDA = Path("data/resultados/perfil_v2.jsonl")  # linha_base.jsonl é a rodada com o perfil v1
PERFIL = Path("config/perfil.yaml")
MODELO = "qwen2.5:3b"
MAX_ITENS = 20  # itens que entram no prompt (uma contratação tem 761)
LIMITE = None  # teste com 3; troque por None para rodar as 200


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
    dados, erro = interpretar(resposta.content)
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
        "resposta_bruta": resposta.content,
    }


def main():
    load_dotenv()
    perfil = yaml.safe_load(PERFIL.read_text(encoding="utf-8"))
    with ENTRADA.open(encoding="utf-8") as f:
        contratacoes = [json.loads(linha) for linha in f][:LIMITE]

    llm = ChatOllama(model=MODELO, temperature=0)
    handler = CallbackHandler()
    llm.invoke("ok")  # aquecimento: carrega o modelo na RAM, fora da medição e sem trace
    SAIDA.parent.mkdir(parents=True, exist_ok=True)

    total = len(contratacoes)
    for n, c in enumerate(contratacoes, 1):
        r = classificar(llm, handler, perfil, c)
        with SAIDA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"[{n}/{total}] {r['decisao']} | {r['latencia_s']}s | json_ok={r['json_ok']}")

    get_client().flush()


if __name__ == "__main__":
    main()
