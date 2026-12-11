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
| 3 | Roteador de modelos (Ollama, Groq e Gemini) com fallback no 429 | 🟢 concluída |
| 4 | RAG sobre o PDF do edital | 🟢 concluída |
| 5 | Grafo com estado em LangGraph e ponto de retomada | 🟢 concluída |
| 6 | LLM como juiz e a calibração dele | 🟢 concluída |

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

### Etapa 3: mesmo prompt, modelos diferentes

Mesmo perfil (v2), mesmo prompt, 40 casos auditados. Só o modelo muda.

| Métrica | qwen2.5:3b (local) | gpt-oss-120b (Groq) | Roteador | Gemini 3.8 Flash |
|---|---|---|---|---|
| Recall (só "encaixa") | 0% (0 de 7) | 57% (4 de 7) | 57% (4 de 7) | 43% (3 de 7) |
| Recall contando "dúvida" | 0% (0 de 7) | 86% (6 de 7) | 86% (6 de 7) | 71% (5 de 7) |
| Precisão contando "dúvida" | sem denominador | 86% (6 de 7) | 86% (6 de 7) | 83% (5 de 6) |
| Latência p50 | 11,8 s | 0,71 s | 0,70 s | 80 s |
| Respostas 429 | não se aplica | 37 | 29 | 0 gravadas |

O roteador atendeu 39 casos pelo Groq e 1 pelo Gemini, depois que o Groq recusou um pedido grande demais. O Gemini levou 3 dias para os 40 casos: a camada gratuita aceita 20 requisições por dia.

O perfil v2 não estava errado: o 3B é que não conseguia seguir as regras. O Groq e o Gemini erraram os mesmos casos, e um deles vem de um dado contraditório no catálogo do PNCP. Detalhes em [`docs/notas/etapa-3.md`](docs/notas/etapa-3.md).

### Etapa 4: RAG sobre o edital

Pergunta: o edital exige atestado de capacidade técnica? 20 editais, 1.990 páginas, 6.327 trechos.

| Métrica | Resultado |
|---|---|
| Busca, recall@4 (pergunta com as palavras do edital) | 91% (10 de 11) |
| Busca, recall@4 (pergunta parafraseada) | 73% (8 de 11) |
| Resposta do gpt-oss-120b com os 4 trechos | 90% (18 de 20) |
| Falsos positivos nos 9 editais que não exigem | 0 |

Os dois erros da resposta vieram da busca: num, a página certa não veio; no outro, veio a página certa com o trecho errado. Detalhes em [`docs/notas/etapa-4.md`](docs/notas/etapa-4.md).

### Etapa 5: o fluxo inteiro num grafo que sobrevive a uma queda

Classificação, revisão humana e RAG num grafo LangGraph, com o estado salvo em SQLite depois de cada passo. O processo foi morto no meio dos 40 casos e rodado de novo.

| Métrica | Resultado |
|---|---|
| Chamadas ao LLM repetidas depois da queda | 1 em 46 (só o caso que estava em andamento) |
| Casos que foram para revisão humana | 2 de 40 |
| Recall do sistema com a revisão | 86% (6 de 7) |
| Precisão do sistema com a revisão | 86% (6 de 7) |

Entre duas rodadas, o mesmo modelo com temperature 0 mudou de resposta num caso, e a revisão humana absorveu a diferença. Detalhes em [`docs/notas/etapa-5.md`](docs/notas/etapa-5.md).

### Etapa 6: um juiz para o motivo, calibrado contra um humano

Um segundo LLM avalia se o motivo do classificador é sustentado pelo objeto e pelos itens. Rotulei 40 motivos à mão, sem saber qual modelo escreveu cada um. O prompt do juiz foi ajustado em 20 e medido nos outros 20.

| Prompt do juiz | Acordo no teste | Kappa no teste |
|---|---|---|
| v1, só as definições | 70% | 0,46 |
| v2, calibrado | 85% | 0,74 |

O gabarito mostrou que 14 dos 30 motivos do 3B não se sustentam, contra 0 de 10 do modelo grande. O juiz nunca foi mais generoso que eu com os motivos do próprio modelo, mas o teste tinha pouco poder. Detalhes em [`docs/notas/etapa-6.md`](docs/notas/etapa-6.md).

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
- No Groq, o limite apertou antes do modelo: 37 respostas 429 em 40 casos, com cada chamada levando menos de 1 s. O que estoura é o limite de tokens por minuto, e o raciocínio do modelo conta como token.
- Um lote grande pediu mais tokens do que o limite inteiro de um minuto (413). Esperar não resolve: é esse caso que o roteador manda para outro modelo.
- O Gemini gratuito levou de 44 s a 8 min por caso. A causa apareceu quando o script caiu com um 503: o servidor estava sobrecarregado.
- Três bugs (dois de indentação e uma chave faltando num dicionário) passaram no teste porque estavam em caminhos que o teste não percorreu.
- O Groq e o Gemini recusaram o mesmo monitor de 23,8" Full HD, porque o item de catálogo do PNCP dizia "ultrawide". Dois modelos errando igual apontam para o dado, não para o modelo.
- A busca acertou a página e errou o trecho: veio "admitindo-se atestados" sem a frase que os exige, e o modelo respondeu "não". Recall por página superestima a busca.
- A palavra "atestado" aparece em 6 dos 9 editais que não exigem atestado (regra de matriz e filial, atestado de saúde, visita técnica). Busca por palavra-chave daria falso positivo em todos.
- 9 de 25 contratações não tinham um PDF utilizável no PNCP.
- O mesmo modelo, com o mesmo prompt e temperature 0, respondeu "encaixa" numa rodada e "dúvida" na seguinte.
- A primeira tela de revisão mostrava só o objeto e o motivo do modelo. Sem os itens, não dava para decidir.
- A primeira versão do juiz errava por ambiguidade nas minhas definições, não por limite do modelo.
- Num caso, o juiz aplicou o meu critério de forma mais consistente que eu.

## Como rodar

Requisitos: [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com), uma conta gratuita no [Langfuse](https://langfuse.com) e chaves gratuitas do [Groq](https://console.groq.com) e do [Google AI Studio](https://aistudio.google.com) (sem cartão).

```bash
uv sync
ollama pull qwen2.5:3b
```

Crie um arquivo `.env` na raiz do projeto:

```
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
GROQ_API_KEY=gsk_...
GOOGLE_API_KEY=...
```

Para coletar as contratações do PNCP:

```bash
uv run python -m monitor_editais.coleta
```

Para classificar com o modelo local (por padrão, só os 40 casos auditados; `--todos` roda as 200, que levam cerca de 75 min nesta máquina):

```bash
uv run python -m monitor_editais.classificador ollama --todos
```

Para montar o gabarito e medir (etapa 2):

```bash
uv run python -m monitor_editais.gabarito     # pré-rótulo por regra
uv run python -m monitor_editais.auditoria    # sorteia 40 casos para auditar à mão
uv run python -m monitor_editais.avaliar      # gabarito final e métricas
```

Para comparar modelos e rodar o roteador (etapa 3):

```bash
uv run python -m monitor_editais.classificador groq      # ou gemini; mede nos 40 auditados
uv run python -m monitor_editais.avaliar data/resultados/groq.jsonl
uv run python -m monitor_editais.roteador                # Groq, depois Gemini, depois Ollama
```

Para o RAG (etapa 4; os embeddings levam cerca de 1 h 46 min na CPU):

```bash
ollama pull bge-m3
uv run python -m monitor_editais.editais        # baixa os PDFs
uv run python -m monitor_editais.trechos        # corta em trechos
uv run python -m monitor_editais.indexar        # embeddings no Chroma
uv run python -m monitor_editais.avaliar_busca  # recall@4
uv run python -m monitor_editais.gerar groq     # resposta com o LLM
```

Para o fluxo completo em grafo (etapa 5):

```bash
uv run python -m monitor_editais.grafo           # roda os 40; rodar de novo retoma de onde parou
uv run python -m monitor_editais.grafo revisar   # responde às dúvidas pausadas
```

Para o juiz (etapa 6):

```bash
uv run python -m monitor_editais.amostra_juiz    # sorteia os 40 motivos e gera a planilha (uma vez só)
uv run python -m monitor_editais.juiz ajuste v2  # calibração
uv run python -m monitor_editais.juiz teste v2   # medida final
uv run python -m monitor_editais.avaliar_juiz    # acordo, kappa e autopreferência
```

Se a cota do dia acabar, o script para e salva. Rodar o mesmo comando depois retoma de onde parou.

## Dados

Os dados vêm da [API pública de consulta do PNCP](https://pncp.gov.br/api/consulta/swagger-ui/index.html), que não exige autenticação. O perfil de empresa usado na classificação é fictício.
