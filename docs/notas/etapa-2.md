# Etapa 2: conjunto de avaliação com gabarito e auditoria manual

## Números medidos

| Métrica | Valor |
|---|---|
| Pré-rótulo da regra (200) | 190 nao_encaixa, 8 encaixa, 2 duvida |
| Casos auditados à mão | 40 (10 positivos da regra, 17 discordâncias regra x modelo, 13 negativos sorteados) |
| Regra x humano (40) | 88% de concordância (35 de 40) |
| Casos de TI no gabarito | 7 de 200 |
| Linha de base, recall estrito (só "encaixa") | 0% (0 de 7) |
| Linha de base, precisão estrita | 0% (0 de 2) |
| Linha de base, recall com revisão ("encaixa" ou "duvida") | 57% (4 de 7) |
| Linha de base, precisão com revisão | 19% (4 de 21) |
| Linha de base, taxa de "duvida" | 19 de 200 |

Limite: são só 7 positivos. Cada caso move o recall em cerca de 14 pontos. Os números mostram a direção, não a casa decimal.

## Decisões

- **Gabarito híbrido:** nos 40 auditados vale o rótulo humano; nas outras 160, o da regra. Alternativa descartada: rotular as 200 à mão (horas) ou confiar só na regra (sem medir a regra).
- **A regra olha os itens, não o objeto**, porque o objeto engana ("Sistema de Registro de Preços" em compra de alimentos). Rótulo pela parcela do valor estimado em itens de TI: acima de 50% encaixa, de 10% a 50% duvida, abaixo disso nao_encaixa. Alternativa descartada: "algum item casa", que marcou telão de evento e mesa "para computador" como TI.
- **Lista de exclusão vence a lista de TI** (tinta, toner, bobina, mesa, termos de saúde, CFTV, desenvolvimento).
- **Amostra estratificada, não aleatória:** com TI em ~4% dos casos, um sorteio simples de 30 podia não trazer nenhum positivo.
- **Rótulos escondidos durante a auditoria**, para evitar viés de ancoragem. A planilha não mostra o rótulo da regra nem o do modelo, e a ordem das linhas foi embaralhada.
- **Métrica: precisão e recall do "encaixa", não acurácia.** Dizer "não" para tudo daria ~96% de acurácia.
- **Duas leituras do "duvida":** estrita (não conta como acerto) e com revisão (conta, porque iria para um humano).

## O que não funcionou

### 1. O NCM quase não ajuda a achar TI
- Evidência: 512 de 3.684 itens têm NCM (14%). Os mais comuns são de saúde (9018 com 190 itens, 3004 com 128). Vários vêm só com o capítulo (`84`, `85`), que mistura computador com bomba d'água.
- O que aprendi: um campo padronizado só ajuda quando é preenchido, e preenchido com detalhe. NCM com 2 dígitos não separa nada. O NCM entrou na regra como sinal extra, não como base.

### 2. Palavra-chave casou com o que não era TI
- Evidência: das 17 contratações com alguma palavra de TI nos itens, 9 pareciam falsos positivos na leitura dos itens (contagem feita a olho, antes da auditoria): "monitor" em ECG e desfibrilador, "impressora" em tinta e bobina térmica, "notebook" dentro da descrição de telão de evento.
- O que aprendi: a mesma palavra muda de sentido conforme o resto da frase. Uma lista de exclusão resolve os casos que eu já vi, não os próximos. Por isso o pré-rótulo da regra precisa de auditoria humana.

### 3. A exclusão de CFTV não pegou "Circuito Fechado de TV"
- Evidência: o órgão escreveu por extenso e a regra marcou "encaixa" com 100% do valor. O mesmo aconteceu com o desenvolvimento do site de uma prefeitura, fora do perfil. As duas exclusões foram acrescentadas e o "encaixa" caiu de 10 para 8.
- O que aprendi: cada órgão escreve do seu jeito: sigla, por extenso, com e sem acento. Uma regra por palavra-chave precisa ser conferida nos casos que ela marca como positivos, porque é ali que o erro aparece primeiro.

### 4. Com 30 casos, sobravam só 3 negativos sorteados
- Evidência: 10 positivos + 17 discordâncias ocuparam 27 vagas. Três casos não dizem nada sobre o que a regra e o modelo deixaram passar juntos.
- Decisão: subir para 40. Os 13 negativos sorteados foram confirmados como "não" na auditoria.
- O que aprendi: o tamanho da amostra se decide pelo que cada estrato precisa mostrar, não por um número redondo. Fazer a conta antes de sortear evitou uma auditoria que não diria nada sobre os casos em que regra e modelo erram juntos.

### 5. A lista de palavras tinha viés de sobrevivência
- Evidência: o caso 01701521 ("materiais de consumo de informática": memória DDR5, patch cord, mouse, conectores RJ45) teve 0 de 12 itens reconhecidos. A lista foi montada olhando os casos que as próprias palavras já tinham encontrado. Só apareceu porque o modelo disse "duvida" e caiu no estrato de discordância.
- Consequência: a regra pode ter perdido casos parecidos entre as 160 não auditadas. Não corrigi a regra, porque o caso já tem rótulo humano e a correção não mudaria nenhum número.
- O que aprendi: uma lista montada a partir do que ela mesma encontra nunca vai achar o que ela não conhece. Foi a discordância entre a regra e o modelo que revelou o buraco. Auditar as discordâncias vale mais do que auditar os casos fáceis.

### 6. O resultado nas 200 é idêntico ao dos 40
- Evidência: blocos B e C deram exatamente os mesmos vp, fp e fn.
- Leitura: não é bug. Todos os positivos e todas as discordâncias estão nos 40. As outras 160 são casos em que regra e modelo dizem "não". O número das 200 vale tanto quanto a suposição de que essas 160 são mesmo "não".
- O que aprendi: quando dois números saem idênticos, a primeira pergunta é se eles podiam ter saído diferentes. Aqui não podiam, por construção, e a nota diz isso para ninguém ler o número das 200 como uma segunda medida.

### 7. Decisões de perfil que o YAML não previa
- Link dedicado de internet: a regra disse encaixa, eu disse nao_encaixa. Motivo: o perfil da empresa (fictícia) não inclui link dedicado; é serviço de operadora de telecom.
- Monitores ultrawide de 34": a regra disse encaixa, eu disse nao_encaixa. Motivo: Monitor de varejo, custo muito alto para a empresa, não vale a pena vender. 
- Lote de computadores com mesa e microfone: a regra disse duvida, eu disse nao_encaixa. Motivo: Itens de produção de video. 
- Rede lógica e elétrica: a regra disse duvida, eu disse nao_encaixa. Motivo: o lote pede instrutor de informática e profissional de tecnologia, mas também instalação e manutenção elétrica. A empresa precisa atender o lote inteiro, então uma parte fora do perfil derruba tudo. (Na auditoria eu tinha marcado encaixa por engano; corrigido depois.) 
- O que aprendi: o critério real do negócio só apareceu na hora de rotular. "É TI?" não é a pergunta. A pergunta é se a empresa consegue entregar o lote inteiro e se vale a pena vender. Esses critérios estavam na minha cabeça, não no perfil.

### 8. Não preenchi a coluna de observação durante a auditoria
- Evidência: 0 de 40 observações. Os motivos do item 7 foram reconstruídos depois.
- O que aprendi: o motivo de um rótulo se anota na hora. Reconstruído depois, ele é memória, não registro, e foi relendo um motivo que eu achei o rótulo errado do item 10.

### 9. O gabarito tem critérios que o perfil não tem
- Evidência: monitores ultrawide ficaram "nao_encaixa" por margem de venda, e o lote de computadores por ser de produção de vídeo. Nenhum dos dois critérios está no `config/perfil.yaml`.
- Consequência: o modelo é cobrado por regras que não recebeu no prompt. Antes da próxima etapa, decidir se esses critérios entram no perfil. Se entrarem, a linha de base precisa rodar de novo com o perfil novo, para a comparação continuar justa.
- Critério do lote inteiro: se a empresa tem que atender todos os itens, um item fora do perfil derruba o lote. A regra por parcela do valor não modela isso, e o perfil também não diz isso ao modelo.
- Política de revisão: lote com maior parte de TI e alguma parte fora do perfil vai para revisão humana, não para "encaixa" nem para "não". Isso não muda o gabarito (que diz se a empresa disputaria), muda o que o sistema deve fazer na dúvida, e é medido pelo modo "com revisão" do `avaliar.py`.
- O que aprendi: o modelo só pode ser cobrado pelo que está no prompt. Se o gabarito tem critérios que o perfil não tem, a métrica mede a distância entre a minha cabeça e o YAML, e não a qualidade do modelo.

### 10. Um rótulo errado na auditoria mudava o único acerto do modelo
- Evidência: marquei a rede lógica e elétrica como "encaixa" por engano. Com o rótulo corrigido para "nao_encaixa", os casos de TI caíram de 8 para 7 e o recall estrito do modelo caiu de 12% (1 de 8) para 0% (0 de 7). O único "encaixa" certo do modelo era esse caso.
- Leitura: com tão poucos positivos, um único rótulo humano decide o número. O erro só apareceu porque reli o motivo ao escrever a nota.
- O que aprendi: com poucos positivos, o gabarito é tão frágil quanto o modelo. Um rótulo humano errado mudou o recall em 12 pontos. Escrever a nota também é revisar o gabarito.

## Perfil v2: os critérios da auditoria no prompt

Os critérios do item 9 foram para o `config/perfil.yaml` (link, monitores avulsos de alto custo, produção de áudio e vídeo, periféricos e componentes, e a seção `politica_de_lote`). Só o perfil mudou: mesmo modelo, mesma temperatura, mesmo corte de 20 itens e mesmo exemplo de formato no prompt. Resultado em `data/resultados/perfil_v2.jsonl`.

| Métrica | Perfil v1 | Perfil v2 |
|---|---|---|
| Recall com revisão | 57% (4 de 7) | 0% (0 de 7) |
| Recall estrito | 0% (0 de 7) | 0% (0 de 7) |
| Respostas "duvida" | 19 de 200 | 5 de 200 |
| JSON quebrado | 0 de 200 | 2 de 200 |
| Latência p50 / p95 | 15,0 s / 65,8 s | 11,8 s / 56,9 s |
| Tokens de entrada (média) | 738 | 926 |

### 11. Mais regras deixaram o 3B mais restritivo, não mais preciso
- Evidência: os 7 casos de TI saíram "nao_encaixa". Discos rígidos e monitores de 23 a 30" receberam o motivo "monitores avulsos de alto custo para revenda", copiado da regra nova. O SaaS em nuvem foi rejeitado mesmo com "serviços em nuvem" na lista. O lote de notebook, switch e plotter foi para "não" em vez de "duvida", contra a própria política.
- Evidência: um dos 2 JSON quebrados copiou o `(ex.` da regra do monitor para dentro do motivo e fechou as aspas no lugar errado.
- Leitura: o modelo usa as regras como frases para copiar, não como critério. A latência caiu mesmo com o prompt maior, e não sei explicar por quê; não foi medido.
- Decisão: não iterar o prompt contra os mesmos 7 positivos, porque o perfil acabaria decorando o gabarito. O perfil v2 fica como o critério do negócio, e a etapa 3 testa o mesmo prompt em modelos maiores.
- O que aprendi: mais instrução não ajuda um modelo que não consegue segui-la. Ele passa a copiar as regras. Na etapa 3, o mesmo perfil v2 deu 86% de recall com revisão no gpt-oss-120b: o problema era o modelo, não o prompt.

## Arquivos

- `data/gabarito/pre_rotulos.jsonl`: rótulo da regra para as 200.
- `data/gabarito/auditoria.csv`: os 40 auditados (UTF-8 com BOM, separador `;`).
- `data/gabarito/amostra.jsonl`: estrato e rótulos escondidos de cada auditado.
- `data/gabarito/gabarito.jsonl`: o gabarito final, com a coluna `fonte` (humano ou regra). É a régua das próximas etapas.
- Tudo fica fora do git, como o resto de `data/`.
