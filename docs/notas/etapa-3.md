# Etapa 3: roteador de modelos (Ollama, Groq e Gemini) com fallback

## Números medidos

Mesmo prompt e mesmo perfil (v2) da etapa 2, nos 40 casos auditados. Só o modelo muda.

| Métrica | qwen2.5:3b (Ollama) | gpt-oss-120b (Groq) | Roteador | Gemini 3.8 Flash |
|---|---|---|---|---|
| Casos rodados | 200 | 40 | 40 | 40 (em 3 dias) |
| Recall estrito | 0% (0 de 7) | 57% (4 de 7) | 57% (4 de 7) | 43% (3 de 7) |
| Precisão estrita | sem denominador | 80% (4 de 5) | 80% (4 de 5) | 100% (3 de 3) |
| Recall com revisão | 0% (0 de 7) | 86% (6 de 7) | 86% (6 de 7) | 71% (5 de 7) |
| Precisão com revisão | sem denominador | 86% (6 de 7) | 86% (6 de 7) | 83% (5 de 6) |
| JSON quebrado | 2 de 200 | 0 de 40 | 0 de 40 | 1 de 40 |
| Latência p50 | 11,8 s | 0,71 s | 0,70 s | 80 s |
| Latência máxima | não anotada | 2,76 s | 102 s (caso do Gemini) | 483 s |
| Respostas 429 | não se aplica | 37 | 29 | 0 gravadas |
| Respostas 5xx absorvidas | não se aplica | 0 | 0 | 13 |
| Tokens de saída (média) | não anotado | 185 | 179 | 235 |

Roteador: 39 casos atendidos pelo Groq, 1 pelo Gemini (depois de um 413 do Groq), 0 pelo Ollama.

Limite: continuam sendo 7 positivos. Cada caso move o recall em cerca de 14 pontos.

A latência gravada é só a da chamada que deu certo. A espera do 429 e do 5xx fica fora dela e aparece em `n_429` e `n_5xx`.

Os tokens de entrada não são comparáveis entre modelos: cada um tem o seu tokenizador, e o Groq acrescenta tokens de sistema.

## Decisões

- **`max_retries=0` no Groq e no Gemini.** O retry automático dos SDKs repete o 429 em silêncio: o número de 429 sairia zero e, no Gemini, cada nova tentativa pode gastar a cota do dia. Com zero, o erro sobe e o nosso código decide. Alternativa descartada: deixar o retry do SDK e não medir nada.
- **Gemini sem `temperature`.** O modelo ignora o parâmetro e usa amostragem fixa. Passar o valor fingiria um controle que não existe.
- **`.text` em vez de `.content`.** No Gemini, o `content` é uma lista de blocos. O `.text` devolve string em qualquer provedor. Alternativa descartada: tratar a lista no classificador, o que espalharia detalhe de provedor pelo código.
- **Um arquivo de saída por modelo**, e o próprio arquivo serve de ponto de retomada: o script pula os ids que já estão gravados. Alternativa descartada: um checkpoint separado, que pode discordar do arquivo de saída se o script cair entre as duas gravações.
- **429 por minuto: espera o `retry-after` e repete. 429 diário: para e salva.** A diferença sai do texto do erro ("per day" no Groq, `PerDay` no id da cota do Gemini). Alternativa descartada: backoff exponencial genérico, que ignora o que o servidor informa e tentaria para sempre no limite diário.
- **5xx: espera 60 s e repete até 3 vezes. Depois, o erro sobe.** O 503 não diz quando volta, então precisa de teto.
- **413 vira falha gravada**, sem nova tentativa. Esperar não resolve: o pedido sozinho passa do limite.
- **Roteador com laço explícito, não com `with_fallbacks`.** O `with_fallbacks` escolhe pelo tipo da exceção e não distingue "espere 3 s" de "a cota acabou". Com 37 respostas 429 em 40 casos no Groq, ou quase tudo iria para o Gemini (minutos por caso), ou a cota diária derrubaria o script. O laço reaproveita a espera do classificador e só troca de modelo quando esperar não resolve (cota diária, 413, 5xx persistente).
- **Ordem do roteador: Groq, Gemini, Ollama.** Do mais rápido ao que nunca falha por cota.
- **JSON quebrado não aciona o fallback.** É uma resposta ruim, mas é resposta. Passar para o próximo modelo esconderia a taxa de JSON quebrado de cada um.
- **Os 40 auditados, e não as 200.** Todos os positivos estão nos 40 (etapa 2, item 6), e o Gemini só aceita 20 requisições por dia.

## O que não funcionou

### 1. O 3B não seguia o perfil v2; o modelo grande segue
- Evidência: com o mesmo prompt, o recall com revisão foi de 0% (qwen2.5:3b) para 86% (gpt-oss-120b). A compra de memória DDR5, mouse e patch cord, que o 3B rejeitou nas duas versões do perfil, saiu "duvida" no Groq com o motivo "alguns itens não são de TI".
- Leitura: a decisão da etapa 2 de não reescrever o prompt contra os 7 positivos se pagou. O perfil não precisava de mais regras, precisava de um modelo que as seguisse.
- O que aprendi: quando o resultado piora, antes de mexer no prompt vale trocar só o modelo e medir de novo. Se eu tivesse ajustado o perfil para o 3B acertar os 7 casos, teria um prompt decorado para um modelo fraco, e não saberia que o problema era o modelo.

### 2. No Groq, o limite apertou antes do modelo
- Evidência: 37 respostas 429 em 40 casos, com latência p50 de 0,71 s. O limite que estourou foi o de tokens por minuto (8 mil), não o de requisições. O modelo é de raciocínio, e o raciocínio conta como token de saída: um caso gastou 1.096 tokens de saída para devolver um JSON de uma linha.
- O que aprendi: cada provedor gratuito tem um gargalo diferente. No Groq são os tokens por minuto, e no Gemini são as requisições por dia. Num modelo de raciocínio, o custo de uma chamada não é o tamanho da resposta que eu vejo, é o raciocínio que eu não vejo. Para escolher modelo na camada gratuita, o limite pesa tanto quanto a qualidade.

### 3. Um único pedido maior que o limite inteiro (413)
- Evidência: um caso pediu 8.693 tokens contra um limite de 8.000 por minuto. Esperar não resolve. Na segunda tentativa, o mesmo caso passou (7.597 de entrada e 131 de saída). O "requested" do Groq não é só o que a chamada gasta, e a diferença entre as duas tentativas não foi explicada.
- No roteador, o 413 apareceu de novo nesse caso e o fallback para o Gemini funcionou. É o único caso dos 40 que não foi atendido pelo Groq.
- O que aprendi: nem todo erro de limite se resolve esperando. O 429 pede para esperar, o 413 pede para trocar de modelo, e tratar os dois do mesmo jeito deixaria o script esperando para sempre. É esse tipo de caso que justifica ter um roteador: os lotes grandes, justamente os que têm mais itens, não cabem no modelo mais rápido.

### 4. O teste passou, e o bug estava no outro caminho
- Evidência: a linha que lê os casos já feitos ficou dentro do `if "--todos" not in sys.argv:`. O teste rodou sem `--todos` e passou. Com `--todos`, o script quebraria com `NameError`. Só apareceu na leitura do arquivo.
- Mais dois casos do mesmo tipo: um `r["n_429"]` que, com a indentação errada, nunca rodaria (os registros sairiam sem o campo, sem erro nenhum), e um `KeyError` no `print` do caso 413, que só rodaria quando o 413 acontecesse.
- O que aprendi: um teste que passa só prova o caminho que ele percorreu. Código de tratamento de erro quase nunca roda, então é ali que os bugs ficam escondidos. O `py_compile` pega erro de sintaxe, mas não pega linha no bloco errado nem chave faltando num dicionário. Para isso, só lendo o arquivo e conferindo quem usa cada coisa.

### 5. O Gemini gratuito leva minutos, e o motivo era o 503
- Evidência: de 130 a 483 s por caso na primeira rodada, com 387 e 494 tokens de saída. Conferi que o `max_retries=0` desliga o retry nas duas camadas (`google-genai` e `langchain-google-genai`), então não eram tentativas escondidas. O script caiu com `503 UNAVAILABLE: This model is currently experiencing high demand`. Depois de tratar o 503, a latência variou de 44 a 185 s em outra hora do dia.
- Leitura: a latência do Gemini gratuito depende da demanda do momento, não só do modelo.
- O que aprendi: quando algo está lento, a primeira suspeita não deve virar conclusão. Eliminei uma causa (retry escondido) conferindo o código instalado, e a causa real só apareceu quando o erro estourou. Deixar o script cair num erro não previsto, em vez de capturar `Exception`, foi o que mostrou o 503.

### 6. Uma conclusão dada como confirmada sem a evidência
- Evidência: o script parou com "cota do dia acabou", e a detecção foi dada como confirmada sem ninguém ter lido a mensagem do erro. Pouco depois, o Gemini respondeu um caso no roteador, e a hipótese virou falso positivo, também sem ler a mensagem. A mensagem só apareceu inteira depois de tirar o corte de 400 caracteres do `print`: uma única violação, `GenerateRequestsPerDayPerProjectPerModel-FreeTier`, limite 20, e `retryDelay` de 37.586 s. A detecção estava certa desde o começo.
- O que explica a confusão: o Google deixou passar 2 chamadas além das 20. O gráfico do AI Studio mostra o pico do dia acima de 20.
- O que aprendi: o comportamento do script (parou, respondeu) é efeito, não causa. Mudamos de explicação duas vezes com evidência indireta, e a mensagem completa do erro resolveu em segundos. Cortar o log para "não poluir a tela" escondeu exatamente a parte que importava. Agora o erro é impresso inteiro.

### 7. Um teste que parecia de graça gastou a cota do dia
- Evidência: para testar o fallback, a ordem do roteador foi trocada para Gemini primeiro, achando que a cota estava zerada. A cota tinha renovado (o dia do Google vira à meia-noite do Pacífico, 5h em Brasília), o Gemini respondeu, e as respostas foram apagadas junto com o arquivo de teste. Custou um dia da rodada do Gemini.
- O que aprendi: com recurso escasso, um teste precisa partir do estado verificado, não do suposto. Bastava abrir o painel de uso antes de rodar. E o arquivo de teste não deveria ter sido apagado sem olhar o que tinha dentro: as respostas eram válidas e poderiam ter sido aproveitadas.

### 8. Não sabemos quais erros contam na cota do Gemini
- Primeiro dia: 14 casos gravados, e o pico do gráfico de requisições por dia passou de 20. A conta só fechava se o 503 e o 429 contassem como requisição. Registrei isso como indício.
- Segundo dia: 9 casos responderam e 18 chamadas voltaram com 503, num total de 27, antes do 429 diário. Se todo 503 contasse, a cota teria acabado na chamada 20. Então pelo menos parte dos 503 não conta.
- Leitura: os dois dias não fecham com a mesma regra. O Google não mostra o contador por chamada, e o painel só mostra o total do dia. Fica em aberto.
- O que aprendi: um indício que fecha a conta num dia não é regra. Precisei de uma segunda medição para ver que a hipótese não se sustentava. Como não dá para saber o custo de cada falha, o teto de 3 tentativas no 5xx continua sendo a proteção certa.

### 9. Dois modelos grandes erraram os mesmos casos
- Evidência: o monitor `00394452…` saiu "nao_encaixa" no Groq e no Gemini. O objeto descreve um monitor de 23,8" Full HD (LG 24MS500), mas o item de catálogo diz "formato tela: ultrawide", e os dois aplicaram a regra contra monitores avulsos de alto custo ("A empresa não atua com monitores avulsos de alto custo para revenda (como ultrawide)", Gemini). O falso positivo `18318618…` (rede lógica e elétrica com instrutor) saiu "duvida" nos dois.
- Leitura: quando modelos de fornecedores diferentes erram igual, o erro não é do modelo. No monitor, é o dado: o catálogo do PNCP contradiz o objeto. No falso positivo, é o perfil, que não diz o que fazer com um lote misto de TI e elétrica.
- O que aprendi: trocar de modelo separa erro de modelo de erro de dado. O 3B errava tudo e escondia isso. Com dois modelos fortes, os erros que sobram em comum apontam para o que precisa mudar fora do modelo.

### 10. O JSON veio entre crases, e a resposta dentro estava errada de qualquer jeito
- Evidência: no caso `82854670…`, o Gemini devolveu o JSON dentro de um bloco ```json, e o `interpretar` não leu. A primeira leitura foi que esse erro de formato explicava a diferença para o Groq. A resposta crua mostra `"decisao": "nao_encaixa"`: lido, o caso continuaria errado. O recall de 3 de 7 não é efeito do formato.
- Decisão: o `interpretar` não foi mudado para tirar as crases. Mudar a régua no meio da etapa deixaria o Groq e o Gemini medidos com regras diferentes.
- O que aprendi: antes de atribuir uma diferença a um bug, abrir a resposta que o bug escondeu. A explicação conveniente (foi só o formato) estava errada, e só a resposta crua mostrou.

## Pendente

- Tirar as crases de código no `interpretar` numa próxima etapa, medindo de novo os três modelos com a mesma regra.
- Os limites e a capacidade de cada provedor (TPM, RPD, tempo de fila) valem para a camada gratuita nesta data. Os números de latência dos provedores hospedados não se repetem em outro dia.

## Arquivos

- `src/monitor_editais/modelos.py`: cria cada modelo pelo nome.
- `src/monitor_editais/classificador.py`: `uv run python -m monitor_editais.classificador {ollama|groq|gemini} [--todos]`.
- `src/monitor_editais/roteador.py`: modo produção, grava o campo `modelo` e `pulados` em cada registro.
- `data/resultados/groq.jsonl`, `gemini.jsonl` e `roteador.jsonl` (fora do git, como o resto de `data/`).
