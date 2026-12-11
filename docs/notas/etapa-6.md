# Etapa 6: LLM como juiz e calibração

Um segundo LLM avalia se o motivo que o classificador escreveu é sustentado pelo objeto e pelos itens da licitação. O juiz só vale como régua depois de medido contra um humano, então a etapa é a calibração: 40 motivos rotulados à mão, metade para ajustar o prompt e metade para medir.

## Números medidos

Juiz: `gpt-oss-120b` no Groq, temperature 0. Gabarito: 40 motivos rotulados por mim, sem saber qual modelo escreveu cada um.

| Prompt | Parte | Acordo | Kappa de Cohen |
|---|---|---|---|
| v1 (só as definições) | ajuste | 65% | 0,46 |
| v2 (calibrado) | ajuste | 80% | 0,65 |
| **v1** | **teste** | **70%** | **0,46** |
| **v2** | **teste** | **85%** | **0,74** |

80 de 80 respostas com JSON válido.

Matriz da v2 no teste (linhas: meu rótulo; colunas: juiz):

| | sustentado | parcial | nao_sustentado |
|---|---|---|---|
| sustentado | 9 | 0 | 1 |
| parcial | 1 | 1 | 1 |
| nao_sustentado | 0 | 0 | 7 |

**O que o gabarito mostrou sobre os classificadores** (40 motivos):

| Origem | sustentado | parcial | nao_sustentado |
|---|---|---|---|
| qwen2.5:3b, etapa 1 (30) | 12 | 4 | 14 |
| gpt-oss-120b, etapa 3 (10) | 9 | 1 | 0 |

Dos 10 motivos do 3B que copiavam o perfil ou o exemplo do prompt, rotulei 9 como `nao_sustentado` sem saber que eram suspeitos. Dos 9 motivos do 3B com decisão "duvida", 5 não se sustentam.

**Autopreferência** (o juiz é o mesmo modelo que escreveu 10 dos motivos), contando as vezes em que o juiz deu um rótulo melhor ou pior que o meu:

| | Motivos do 3B | Motivos do Groq |
|---|---|---|
| v1, ajuste + teste | 7 mais generoso, 3 mais duro | 0 mais generoso, 3 mais duro |
| v2, ajuste + teste | 3 mais generoso, 4 mais duro | 0 mais generoso, 0 mais duro |

Nenhum sinal de autopreferência: o juiz nunca foi mais generoso que eu com os motivos do próprio modelo. O teste tem pouco poder, porque 9 dos 10 motivos do Groq já eram `sustentado` no meu gabarito, e não havia muito espaço para o juiz ser mais generoso.

## Decisões

- **O juiz avalia o motivo, não a decisão.** O classificador já é medido contra o gabarito da etapa 2. O que nenhuma métrica pegava eram motivos errados com rótulo certo (etapa 1, itens 12 a 14). Alternativa descartada: julgar a resposta do RAG pelos trechos. Eram só 20 respostas, 18 certas, e sobrava pouco erro para medir.
- **O juiz não recebe o perfil da empresa.** Ele julga fidelidade aos itens, não se a licitação encaixa. Com o perfil, viraria um segundo classificador e misturaria dois erros numa nota só. O custo está no item 4.
- **O gabarito vem antes do juiz.** Rotulei os 40 antes de existir qualquer prompt, para a opinião do juiz não influenciar a minha.
- **A planilha não mostra a origem do motivo**, para eu não ser mais duro com o 3B e contaminar o teste de autopreferência.
- **Amostra estratificada** (`amostra_juiz.py`, semente 42): os 10 motivos suspeitos do 3B, 20 sorteados por decisão, e 10 do Groq. Um sorteio simples traria quase só "nao_encaixa", que são 179 de 200.
- **20 de ajuste e 20 de teste, sorteados dentro de cada origem.** O prompt foi ajustado só olhando os 20 de ajuste, e o teste rodou uma vez, com a v1 e a v2 sobre os mesmos casos. Comparar as versões no ajuste seria injusto, porque a v2 foi escrita olhando o ajuste.
- **Kappa de Cohen além do acordo.** Com 21 de 40 motivos `sustentado`, um juiz que respondesse sempre `sustentado` acertaria cerca de metade. O kappa desconta o acordo esperado por acaso.
- **A calibração parou na v2.** Os erros que sobraram no ajuste eram casos isolados, e uma v3 escrita para eles decoraria o ajuste.
- **As duas versões do prompt ficam no código**, e a v1 foi recuperada do prompt gravado no resultado, não reescrita de memória. Os 40 prompts remontados batem byte a byte com os gravados.

## O que não funcionou

### 1. A ambiguidade estava no meu prompt, não no modelo
Na v1, "não combina bem com a decisão" estava na definição de `parcial` e "não justifica a decisão" na de `nao_sustentado`. Um motivo que diz "nenhum item é de TI" com decisão "duvida" cabia nas duas, e o juiz escolhia a mais branda. O próprio juiz escreveu que o motivo "justifica um 'não encaixa' e não a dúvida", e mesmo assim deu `parcial`. Também chamou motivos curtos e corretos de "genéricos", porque eu não tinha dito o que era genérico.

O que aprendi: quando o juiz erra de um jeito consistente, a primeira suspeita é a definição que eu escrevi. As duas regras da v2 só tiraram ambiguidade, e foi isso que se manteve no teste. Uma regra feita para um caso específico não teria se mantido.

### 2. O juiz aplicou o meu critério melhor que eu
No caso 32 (sacos plásticos), o motivo diz que nada tem relação com TI e a decisão é "duvida". Marquei `parcial`. Nos casos 1, 37 e 38, iguais a esse, marquei `nao_sustentado`. O juiz deu `nao_sustentado` nos quatro. Na auditoria, eu já tinha errado dois rótulos (linhas 7 e 23), que só corrigi porque foram conferidos antes de qualquer resultado.

O que aprendi: o gabarito humano também tem ruído, e uma parte da "discordância" do juiz é erro meu. Não mudei o rótulo do caso 32, porque mexer no gabarito depois de ver o teste invalida o teste. O certo é conferir o gabarito antes, como foi feito com as linhas 7 e 23.

### 3. Nos casos de fronteira, o juiz oscila
Entre a v1 e a v2, o caso 5 do ajuste pulou de `sustentado` para `nao_sustentado`, e eu tinha dado `parcial`. O caso 15 foi de `parcial` para `sustentado`, mesmo sendo exatamente o padrão da regra nova. Uma mudança no prompt mexe em casos que ela não deveria tocar.

O que aprendi: o rótulo do meio é o mais instável, para o juiz e para mim (`parcial` teve o pior acordo em todas as rodadas). Três rótulos dão mais informação que dois, mas o do meio é onde a régua é menos confiável.

### 4. Não dar o perfil ao juiz tem custo
No caso 12, dei `parcial` porque o motivo não percebeu que rede elétrica está fora do escopo da empresa. O juiz não sabe disso, porque não recebe o perfil, e deu `sustentado`.

O que aprendi: separar "o motivo é fiel aos itens" de "a decisão está certa" deixa cada medida limpa, mas um humano não separa as duas na cabeça. Parte da discordância vem de eu julgar uma coisa um pouco diferente da que o juiz julga.

### 5. O teste de autopreferência quase não tinha como dar positivo
9 dos 10 motivos do Groq eram `sustentado` no meu gabarito. Um juiz com autopreferência só poderia se mostrar no motivo restante. O resultado ("nunca mais generoso") é verdadeiro, mas não prova ausência de viés.

O que aprendi: antes de rodar um teste, vale perguntar se ele tem como dar o resultado contrário. Para medir autopreferência de verdade, a amostra precisaria de motivos ruins escritos pelo próprio juiz, e o Groq quase não escreveu motivos ruins.

## Pendente

- Rodar o juiz nos motivos de todas as 200 contratações e no grafo (o estado já tem o campo `juiz`).
- Medir a oscilação do juiz rodando a v2 duas vezes no mesmo conjunto.
- Painel em localhost, fora do repositório.

## Arquivos

- `src/monitor_editais/amostra_juiz.py`: sorteia os 40 motivos e gera a planilha sem a origem.
- `src/monitor_editais/juiz.py`: o juiz, com os prompts v1 e v2.
  - `uv run python -m monitor_editais.juiz ajuste v2`
  - `uv run python -m monitor_editais.juiz teste v2`
- `src/monitor_editais/avaliar_juiz.py`: acordo, kappa, matriz e generosidade por origem.
- `data/gabarito/juiz.csv`: os 40 rótulos humanos (fora do git).
- `data/gabarito/juiz_amostra.jsonl`: origem e parte de cada motivo (fora do git).
- `data/resultados/juiz-{versao}-{parte}.jsonl`: respostas do juiz, com o prompt e a resposta crua (fora do git).
