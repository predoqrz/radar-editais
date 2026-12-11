# Etapa 5: grafo com estado em LangGraph e ponto de retomada

O que eram scripts separados (classificar, revisar, RAG) virou um fluxo só, que salva o estado depois de cada passo, para quando precisa de um humano e retoma de onde parou, inclusive depois de o processo cair.

```mermaid
graph TD;
	__start__([__start__]) --> classificar;
	classificar -.->|encaixa| habilitacao;
	classificar -.->|duvida ou JSON quebrado| revisar;
	classificar -.->|nao_encaixa| __end__([__end__]);
	revisar -.->|encaixa| habilitacao;
	revisar -.->|nao| __end__;
	habilitacao --> __end__;
```

O desenho saiu do próprio grafo (`app.get_graph().draw_mermaid()`), com os rótulos das setas acrescentados à mão.

## Números medidos

**Retomada.** 40 casos auditados, processo morto com Ctrl+C no caso 21, depois rodado de novo até o fim.

| | |
|---|---|
| Chamadas ao LLM nas duas rodadas | 46 (41 de classificação, 5 do RAG) |
| Chamadas repetidas | 1, só o caso 21, que estava em andamento na queda |
| Repetições nos 20 casos já salvos | 0 |
| Casos pausados que sobreviveram à queda | 2 de 2 |

A queda aconteceu durante a espera de um 429, dentro do nó `classificar` do caso 21. O checkpointer salva depois que o nó termina, então para o LangGraph esse caso nunca tinha começado. A perda máxima numa queda é um nó por caso em andamento.

**Sistema completo, com a revisão humana** (contra o gabarito dos 40 auditados):

| | |
|---|---|
| Casos que foram para revisão | 2 de 40 (5%) |
| Recall final | 86% (6 de 7) |
| Precisão final | 86% (6 de 7) |
| RAG nos casos que encaixam | 5 rodaram, os 5 batem com o gabarito da habilitação; 2 sem edital indexado |
| Decisões do modelo | 33 nao_encaixa, 5 encaixa, 2 duvida |

O primeiro teste completo (sem queda) teve 45 chamadas, 0 repetidas, 1 caso em revisão e o mesmo 86% / 86%.

## Decisões

- **Um thread por contratação** (`thread_id = numeroControlePNCP`). Um caso pausado na revisão não trava os outros. Alternativa descartada: um grafo para o lote inteiro, que pararia os 40 numa única dúvida.
- **`SqliteSaver` em `data/grafo.sqlite`.** O estado sobrevive ao processo. Alternativas descartadas: `InMemorySaver`, que perde tudo na queda (justamente o que a etapa mede), e Postgres, que pede servidor.
- **`interrupt()` dentro do nó `revisar`, não `interrupt_before`.** Pausa só quando a decisão é dúvida, e a resposta humana volta no mesmo lugar do código pelo `Command(resume=...)`. O nó roda de novo desde o início na retomada, então nada antes do `interrupt` pode chamar o LLM.
- **JSON quebrado vai para a revisão, não para o fim.** Mandar para o fim descartaria em silêncio uma licitação que talvez encaixe.
- **Nós como funções dentro do `montar_grafo`.** Os modelos e as contratações (uma tem 761 itens) não vão para o estado, que é salvo no SQLite a cada passo. O estado guarda só o que o grafo produziu.
- **O estado já guarda o que o painel vai mostrar:** prompt e resposta crua da classificação e do RAG, os trechos do edital com o texto e a distância, e um campo `juiz` reservado para a etapa 6.
- **`registrar_chamada` antes da chamada ao LLM, e fora do laço do 429.** Uma chamada interrompida aparece no log; um 429 seguido de nova tentativa conta como uma chamada só. É o que torna a repetição mensurável.
- **Revisão pelo terminal, com os itens na tela.** O resumo da pausa vem do `interrupt`; os itens vêm das contratações, não do estado. A primeira versão mostrava só objeto e motivo, e não dava para decidir.
- **LangGraph fixado em 1.3.2** (lançado na véspera do início da etapa), para nada mudar no meio da medida.

## O que não funcionou

### 1. O mesmo modelo, com temperature 0, mudou de resposta
O `18349894…` saiu "encaixa" na primeira rodada completa e "duvida" na segunda, com o mesmo prompt e o mesmo Groq. O `18318618…`, que na etapa 3 foi "duvida", agora saiu "encaixa" nas duas. O recall estrito do modelo sozinho variou entre as rodadas. A revisão humana absorveu a diferença: o resultado final foi o mesmo nas duas (86% / 86%). Temperature 0 num provedor hospedado não garante resposta idêntica.

O que aprendi: uma rodada só não é a medida do modelo, é uma amostra dele. Com 7 positivos, um caso que troca de lado muda o recall em 14 pontos, então comparar modelos por uma rodada pode ser comparar sorte. O humano no fluxo serve justamente para isso: os casos em que o modelo oscila são os que caem em "dúvida", e é ali que a revisão entra.

### 2. Os erros que sobraram são os da etapa 3
O monitor ultrawide (`00394452…02523`) continua "nao_encaixa" e o `18318618…` (rede lógica e elétrica) continua passando. A etapa mudou o fluxo, não o modelo nem o prompt, e o número final é igual ao melhor do Groq na etapa 3. O grafo não corrige erro de classificação, só organiza quem decide o quê.

O que aprendi: orquestração e qualidade são problemas separados. O LangGraph deixou o sistema resistente a quedas e com um ponto claro para o humano, mas não mudou nenhuma resposta. Se o objetivo fosse acertar mais, a mudança teria que ser no dado, no prompt ou no modelo. Saber o que cada ferramenta resolve evita esperar dela o que ela não faz.

### 3. Para revisar, eu precisava ver os itens
A primeira versão da revisão mostrava só o objeto e o motivo do modelo. Não dava para decidir se a empresa atende. Acrescentar os itens (descrição, quantidade, unidade e valor) mostrou também que o modelo lê só os 20 primeiros itens, e o revisor pode ver mais.

O que aprendi: o ponto de revisão humana só funciona se o humano tiver a informação para decidir. Desenhei a pausa pensando no grafo, não em quem ia revisar, e só percebi a falta quando fui revisar de verdade. Também ficou claro que o humano e o modelo não estavam olhando a mesma coisa (todos os itens contra os 20 primeiros), o que pode explicar parte das discordâncias.

### 4. A primeira tentativa de queda não aconteceu
A rodada de 40 casos terminou antes do Ctrl+C, e o "0 chamadas repetidas" dela não provava nada. Foi preciso apagar o estado e rodar de novo, prestando atenção no momento da queda.

O que aprendi: um teste de falha só vale se a falha acontecer. "Zero repetições" numa rodada sem queda parecia o resultado esperado, mas não testava nada. Antes de aceitar um número que confirma o que eu queria, preciso conferir se o cenário que ele deveria medir realmente ocorreu.

### 5. Um nó pela metade se perde
O caso 21 foi classificado duas vezes, porque o processo morreu dentro do nó. É o comportamento esperado do checkpointer, mas tem custo: se o nó fosse caro (um RAG longo, uma chamada paga), a queda perderia esse trabalho inteiro. Nós menores perdem menos.

O que aprendi: o checkpointer garante que nada salvo se perde, mas não salva o que está no meio. O tamanho de cada nó é uma decisão de custo: um nó que faz muita coisa cara perde tudo numa queda, e um nó pequeno perde pouco. Registrar a chamada antes de fazê-la foi o que tornou essa perda visível, porque uma chamada que começou e não terminou aparece no log.

## Pendente

- Painel em localhost (FastAPI), depois da etapa 6, fora do repositório.
- Baixar e indexar o edital dentro do grafo, para os casos `sem_edital`.
- Os 413 do caso grande continuam indo para o Gemini, que responde em minutos.

## Arquivos

- `src/monitor_editais/grafo.py`: estado, nós, setas e checkpointer.
  - `uv run python -m monitor_editais.grafo` roda os 40 auditados e retoma de onde parou.
  - `uv run python -m monitor_editais.grafo revisar` responde às dúvidas pausadas.
- `data/grafo.sqlite`: estado de cada contratação (fora do git).
- `data/resultados/chamadas-grafo.jsonl`: uma linha por chamada ao LLM, a régua da retomada (fora do git).
