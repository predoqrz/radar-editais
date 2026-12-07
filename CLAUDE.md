# CLAUDE.md

Radar de licitações públicas com LLM. É um projeto de aprendizado e portfólio, construído em público e postado no LinkedIn. Visão geral em [README.md](README.md).

## Como trabalhar aqui

- O dono do projeto escreve e roda o código. O Claude explica, revisa e entrega os comandos. Não instalar, rodar scripts nem editar o código do projeto sem pedido explícito.
- Toda decisão técnica vem com o porquê e a alternativa que foi descartada. O dono precisa saber defender cada linha numa entrevista.
- Antes de dizer que um arquivo está certo: compilar (`python -m py_compile`) e conferir nomes indefinidos e o número de argumentos de cada chamada.
- Uma etapa por vez. Cada etapa fecha com três coisas: um número medido, uma nota em `docs/notas/etapa-N.md` com o que não funcionou e a evidência, e um commit.
- Responder em português.

## Restrições fixas

- **Custo zero:** sem trial, sem cartão e sem serviço pago. Os modelos são o Ollama local e as camadas gratuitas do Groq e do Google AI Studio.
- **LangChain e LangGraph 1.x.** Não usar `AgentExecutor`, que foi para o `langchain-classic`. Conferir a data de qualquer documentação ou tutorial usado.
- **Nenhum dado real de empregador.** O perfil da empresa é fictício.
- **Não citar números que não foram medidos**, nem no README, nem em post, nem em imagem.

## Ambiente

- Windows, PowerShell 5.1, 16 GB de RAM, sem GPU dedicada. O modelo local é o `qwen2.5:3b`, que gera uns 11 tokens/s nesta máquina.
- O Langfuse é o Cloud (região EU). As chaves ficam no `.env`, que nunca vai para o git.
- O PowerShell 5.1 grava UTF-8 com BOM. Para arquivos de configuração, usar `[IO.File]::WriteAllText`.

```powershell
uv sync
uv run python -m monitor_editais.coleta
```

## API do PNCP: o que já se sabe

- A busca fica em `https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao`. A `codigoModalidadeContratacao` é obrigatória, e o `tamanhoPagina` vai no máximo até 50.
- Os itens e os arquivos ficam em outra API: `https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens`. **Ela pagina** (por padrão são 10 por página), então é preciso iterar.
- A contratação não tem campo de categoria. O `itemCategoriaNome` vem "Não se aplica", e o NCM/NBS só está preenchido em uma minoria dos itens.
- A API é lenta e instável, com timeouts e 502. Usar `timeout=60` e repetir a chamada com espera crescente.
- Uma semana tem centenas de páginas por modalidade. Para amostrar, sortear páginas, não baixar tudo.

## Dados

- O conjunto de avaliação é `data/raw/contratacoes.jsonl`: 200 contratações (70 pregões eletrônicos, 70 dispensas e 60 concorrências eletrônicas), de 24/11 a 30/11/2026, sorteadas com semente 42.
- **Esse arquivo é congelado.** Toda etapa avalia sobre ele. Não rodar a coleta de novo para avaliar, porque a API muda e o sorteio deixaria de ser o mesmo.
- O gabarito da etapa 2 é híbrido: uma regra derivada dos itens gera um pré-rótulo, e 40 casos são auditados à mão (amostra estratificada, semente 42). Eram 30 no plano; subiu para 40 porque sobravam só 3 negativos sorteados.
- O gabarito final é `data/gabarito/gabarito.jsonl`, com a coluna `fonte` (humano ou regra). Toda etapa seguinte mede contra ele. Não regenerar a amostra de auditoria: os 40 rótulos humanos estão na `auditoria.csv`.
