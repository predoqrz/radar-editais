# radar-editais

Radar de licitações públicas com LLM. Lê as contratações publicadas no [PNCP](https://pncp.gov.br) (Portal Nacional de Contratações Públicas), classifica quais encaixam no perfil de uma empresa de TI, resume o objeto e as exigências, e manda para revisão humana o que ficar duvidoso.

![Fluxo do radar-editais](docs/notas/img/radar-editais.gif)

> A animação ilustra o fluxo pretendido. O projeto está em construção, uma etapa por vez. Os resultados medidos ficam na tabela abaixo.

## Por que este projeto

Cada parte da pilha entra porque faltou, e não porque estava numa lista:

- **Observabilidade (Langfuse)** desde a primeira chamada, porque sem medir não dá para saber se uma mudança melhorou.
- **Avaliação com gabarito**, porque a impressão de que "parece estar funcionando" não é um número.
- **Roteador de modelos com fallback**, porque rodar avaliação em rajada estoura os limites gratuitos.
- **RAG**, porque os editais são PDFs longos que não cabem no contexto.
- **LangGraph**, porque processar centenas de documentos quebra no meio e precisa de ponto de retomada.
- **LLM como juiz, com calibração manual**, porque um resumo em texto livre não tem gabarito, e um juiz que não concorda com um humano não vale nada.

## Restrição: custo zero

| Componente | Escolha |
|---|---|
| LLM local | [Ollama](https://ollama.com) (`qwen2.5:3b` na linha de base) |
| LLM rápido | Camadas gratuitas do Groq e do Google AI Studio |
| Observabilidade | Langfuse Cloud, plano gratuito |
| Vetores | Chroma local, com embeddings pelo Ollama |
| Orquestração | LangChain 1.x e LangGraph 1.x |

O hardware é um notebook com 16 GB de RAM e sem GPU dedicada. Isso pesa nas decisões. Veja as medições abaixo.

## Etapas

| # | Etapa | Status |
|---|---|---|
| 1 | Linha de base e instrumentação | 🟢 concluída |
| 2 | Conjunto de avaliação com gabarito e auditoria manual | 🟢 concluída |
| 3 | Roteador de modelos (Ollama, Groq e Gemini) com fallback no 429 | ⚪ |
| 4 | RAG sobre o PDF do edital | ⚪ |
| 5 | Grafo com estado em LangGraph e ponto de retomada | ⚪ |
| 6 | LLM como juiz e a calibração dele | ⚪ |

Cada etapa termina com três coisas: um número medido, uma anotação do que não funcionou e um commit.

## Resultados

### Etapa 1: linha de base

Velocidade dos modelos locais nesta máquina (CPU i5-13420H, 16 GB):

| Modelo | Geração | Leitura do prompt |
|---|---|---|
| qwen2.5:3b | 10,8 tokens/s | 65,9 tokens/s |
| qwen2.5:7b | 5,1 tokens/s | 18,2 tokens/s |

Classificador com `qwen2.5:3b`, 200 contratações do PNCP:

| Métrica | Valor |
|---|---|
| JSON quebrado | 0 de 200 |
| Latência p50 / p95 | 15,0 s / 65,8 s |
| Tokens de entrada (média) | 738 |
| Decisões | 179 não encaixa, 19 dúvida, 2 encaixa |
| Acurácia | medida na etapa 2, com gabarito |

### Etapa 2: gabarito e primeira medida de acerto

Gabarito híbrido: uma regra sobre os itens rotula as 200, e 40 casos são auditados à mão (amostra estratificada, com os rótulos escondidos durante a auditoria).

| Métrica | Valor |
|---|---|
| Regra x auditoria humana | 88% de concordância (35 de 40) |
| Casos de TI no gabarito | 7 de 200 |
| Linha de base, recall (só "encaixa") | 0% (0 de 7) |
| Linha de base, recall contando "dúvida" | 57% (4 de 7) |
| Linha de base, precisão contando "dúvida" | 19% (4 de 21) |

Com os critérios da auditoria acrescentados ao perfil (perfil v2), o 3B piorou: o recall contando "dúvida" caiu de 57% para 0% (0 de 7), e o modelo passou a copiar as regras novas como motivo.

São só 7 casos positivos: cada um move o recall em cerca de 14 pontos. Detalhes em [`docs/notas/etapa-2.md`](docs/notas/etapa-2.md).

## O que não funcionou

A parte que os tutoriais escondem. O registro completo, com evidências, fica em [`docs/notas/`](docs/notas/).

- Os itens de uma contratação vieram cortados em exatamente 10 por paginação não documentada da API. O script terminou sem erro, e o dado estava incompleto.
- O campo de categoria dos itens veio "Não se aplica" em 685 de 685 itens.
- A busca por palavra-chave classificou "gêneros alimentícios" como TI por causa da expressão "Sistema de Registro de Preços".
- O modelo de 7B acertou a classificação e quebrou o JSON: veio dentro de um bloco de código e com o campo `confiança` escrito com cedilha.
- O 3B não quebrou o JSON nenhuma vez em 200, mas em 3 respostas o motivo foi literalmente "frase curta", o texto do exemplo no prompt. JSON válido não quer dizer resposta válida.
- Em outro caso, o modelo acertou o rótulo e inventou o motivo: chamou colheres descartáveis de "toner e papel", copiando um trecho do prompt.
- A lista de palavras-chave da regra foi montada olhando os casos que ela mesma já encontrava. Uma compra de memória, mouse e patch cord passou com 0 de 12 itens reconhecidos. Só apareceu porque o modelo marcou "dúvida" e eu auditei a discordância.
- O modelo não disse "encaixa" em nenhum dos 7 casos de TI. Os dois "encaixa" que ele deu eram de lotes que a empresa não disputaria.
- Um rótulo meu marcado errado na auditoria era o único acerto do modelo. Corrigido, o recall estrito foi de 12% para 0%: com 7 positivos, um rótulo humano decide o número.

## Como rodar

Requisitos: [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com) e uma conta gratuita no [Langfuse](https://langfuse.com).

```bash
uv sync
ollama pull qwen2.5:3b
```

Crie um arquivo `.env` na raiz do projeto:

```
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

Para coletar as contratações do PNCP:

```bash
uv run python -m monitor_editais.coleta
```

Para classificar com o modelo local (as 200 levam cerca de 75 min nesta máquina):

```bash
uv run python -m monitor_editais.classificador
```

Para montar o gabarito e medir (etapa 2):

```bash
uv run python -m monitor_editais.gabarito     # pré-rótulo por regra
uv run python -m monitor_editais.auditoria    # sorteia 40 casos para auditar à mão
uv run python -m monitor_editais.avaliar      # gabarito final e métricas
```

## Dados

Os dados vêm da [API pública de consulta do PNCP](https://pncp.gov.br/api/consulta/swagger-ui/index.html), que não exige autenticação. O perfil de empresa usado na classificação é fictício.
