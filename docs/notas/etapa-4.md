# Etapa 4: RAG sobre o PDF do edital

Pergunta: o edital exige atestado de capacidade técnica? A resposta está no PDF, que não cabe no prompt.

## Números medidos

**Coleta e corte**

| | |
|---|---|
| Contratações tentadas | 25 (os 7 casos de TI + sorteio com semente 42) |
| Sem PDF utilizável | 9 de 25 (36%): 8 sem edital nem termo de referência, 1 arquivo que não era PDF |
| PDFs baixados | 20, com 1.990 páginas |
| Páginas sem texto | 1 (0,05%), então não precisou de OCR |
| Trechos | 6.327, com média de 833 e mediana de 942 caracteres; 1,5% abaixo de 200 |
| Embeddings (bge-m3 na CPU) | cerca de 1 h 46 min, ~1,0 trecho/s |

**Busca (recall@4 por página, 11 editais que exigem atestado)**

| Pergunta | Recall@4 | Distância do 1º lugar, sim | Distância do 1º lugar, não |
|---|---|---|---|
| Literal: "exigência de atestado de capacidade técnica" | 91% (10 de 11) | 0,710 (0,653 a 0,834) | 0,888 (0,782 a 1,108) |
| Paráfrase: "a empresa precisa comprovar que já fez serviço parecido antes?" | 73% (8 de 11) | 0,893 (0,827 a 0,959) | 0,919 (0,859 a 0,999) |

**Geração (gpt-oss-120b no Groq, 4 trechos da pergunta literal, 20 editais)**

| | |
|---|---|
| Acerto no sim/não | 90% (18 de 20) |
| Casos "não" | 9 de 9, sem falso positivo |
| Casos "sim" | 9 de 11 |
| Página citada dentro do gabarito | 9 de 9 |
| JSON válido | 20 de 20 |
| Latência p50 | 1,0 s |
| Tokens de entrada | média de 1.209, máximo de 1.378 |

## Decisões

- **pypdf, não PyMuPDF.** É Python puro, com licença BSD, e leu texto em 1.989 das 1.990 páginas. O PyMuPDF extrai melhor e é mais rápido, mas usa licença AGPL e traz um binário nativo.
- **Corte por página, depois por tamanho (1.000 caracteres, sobreposição de 150).** Cada trecho carrega a página, e a resposta pode citar a fonte. O custo: cerca de 700 trechos a mais que o estimado, porque cada página deixa uma sobra. O corte por seção do edital foi descartado, porque 20 órgãos formatam os títulos de 20 jeitos.
- **Chroma em disco, não NumPy.** O Chroma guarda os vetores e filtra por edital sem servidor. Nesta escala (6.327 vetores, ~26 MB), uma matriz NumPy bastaria. A escolha foi pela pilha que o mercado usa, e não por necessidade.
- **Uma coleção por modelo de embedding.** Vetores de modelos diferentes não são comparáveis.
- **Busca filtrada pelo edital.** O maior edital tem 1.398 trechos, mais que os 6 de TI juntos. Sem o filtro, ele dominaria os resultados.
- **O prompt traz as mesmas regras do gabarito.** Não contam: a regra de documentos da matriz e da filial, o atestado de saúde, a visita técnica e a AFE da Anvisa.

## O que não funcionou

### 1. A busca sempre devolve k trechos, mesmo sem resposta
No TR dos HDs da Dell, que não exige atestado, a busca devolveu a especificação do disco e as assinaturas eletrônicas. A distância não resolve: na pergunta literal, o pior "sim" (0,834) ficou mais longe que o melhor "não" (0,782). Quem decide "não encontrado" é o LLM lendo os trechos.

O que aprendi: a busca vetorial não sabe dizer "não tem". Ela sempre devolve os k mais parecidos, mesmo que todos sejam ruins. Num RAG, a resposta "o documento não diz isso" precisa ser um caminho previsto no prompt, e não algo que eu espero que a busca filtre sozinha.

### 2. Recall por página superestima a busca
No edital `46482832…`, a busca acertou a página 106. Mas o trecho que veio é o 5.2.4 ("não será exigida de forma exclusiva, admitindo-se… atestados"), que lido sozinho parece opcional. A frase que obriga (5.2.1, "será comprovada mediante apresentação de atestados") ficou num trecho vizinho, e o modelo respondeu "não". A página certa não garante o trecho certo. A medida precisa ser por trecho, ou o LLM precisa receber os vizinhos.

O que aprendi: uma métrica de busca só vale se medir a mesma coisa que o modelo usa. O modelo lê trechos, não páginas, e eu medi páginas porque era o que o gabarito tinha. Antes de confiar num número alto, vale abrir um caso em que o resultado final errou mesmo com a métrica dizendo acerto. Foi esse caso que mostrou o problema.

### 3. A paráfrase derruba o recall de 91% para 73%
Sem as palavras do edital, o embedding acha 8 de 11. Dois erros foram na página vizinha (26 em vez de 27, 215 em vez de 216): a seção começa no fim de uma página e a exigência está na seguinte. É o custo do corte por página.

O que aprendi: embedding entende parte do sentido, não todo. Com as palavras do documento, a busca quase sempre acha; com outras palavras, perde um quarto dos casos. Na prática, a pergunta que vai para o índice deve usar o vocabulário do documento, e reescrever a pergunta do usuário antes de buscar é um passo que vale testar. Também aprendi que o jeito de cortar o texto decide o que pode ser achado: a escolha que me deu a página para citar foi a mesma que separou o título da seção da exigência.

### 4. "Atestado" no texto não quer dizer exigência
Em 6 dos 9 editais "não", a palavra aparece: na regra de matriz e filial, no atestado de saúde ocupacional, no atestado de visita técnica ou numa seção "Qualificação Técnica" que só pede AFE e alvará. A busca por palavra-chave daria falso positivo em todos. O LLM com as regras no prompt acertou os 9.

O que aprendi: aqui o LLM fez algo que a busca por palavra não faz, que é ler o contexto da palavra. Mas só funcionou porque o prompt dizia o que não conta. As regras que eu usei para montar o gabarito precisavam estar no prompt também. Medir um modelo contra um critério que ele não recebeu mede o acaso, não o modelo.

### 5. O anexo com a resposta não estava no PDF
O edital `06115117…` manda ver o "Anexo XVI – Requisitos de Qualificação Técnica", publicado como arquivo separado no PNCP. O `editais.py` baixa um documento só. O RAG responde "não" corretamente pelo que leu, mas a resposta real pode ser "sim".

O que aprendi: o RAG só sabe o que está no índice. Uma resposta certa em relação aos trechos pode estar errada em relação ao mundo, e nenhuma métrica de busca mostra isso. O que eu escolho baixar e indexar é parte do sistema, tanto quanto o modelo.

### 6. 36% das contratações não tinham PDF utilizável
De 25 tentadas, 8 não tinham edital nem termo de referência, e 1 tinha um arquivo que não era PDF. Num radar de verdade, mais de um terço dos casos ficaria sem resposta.

O que aprendi: antes de medir a qualidade da resposta, vale medir a cobertura, ou seja, em quantos casos o sistema consegue responder. Um 90% de acerto sobre 64% dos casos é um número bem diferente de 90% sobre todos, e só o primeiro foi medido aqui.

### 7. Duas execuções perdidas por erro meu e de terminal
O `trechos.py` quebrou porque o `ler_jsonl` do projeto devolve um dicionário, e o código foi passado sem conferir. A saída da indexação se perdeu com o terminal limpo, e o tempo foi reconstruído pelos horários de gravação no `chroma.sqlite3`, com precisão de segundos.

O que aprendi: conferir o que uma função do próprio projeto devolve antes de usar, mesmo quando o nome parece óbvio. E uma execução longa precisa gravar a saída num arquivo (`Tee-Object`), porque o terminal não é registro. Desta vez o banco guardava os horários, mas foi sorte, não desenho.

## O gabarito

20 editais, 11 que exigem atestado e 9 que não exigem. 6 foram rotulados à mão (coluna `fonte = humano`) e 14 pelo Claude, lendo as seções de qualificação técnica (`fonte = claude`). Os 14 foram encontrados por busca de palavras, que é um sinal parecido com o da busca medida, então podem favorecer a busca. As páginas podem estar incompletas: a leitura humana achou a página 96 de um edital, que a busca por palavra não tinha achado. Uma página faltante faz a busca parecer pior, não melhor.

## Pendente

- Comparar com o qwen3-embedding:0.6b (outra rodada de 1 a 2 horas).
- Rodar a geração com o 3B local (`gerar ollama`).
- Testar k = 6 ou 8, ou trechos vizinhos, contra o erro 2.
- O gabarito está em `data/`, que o git ignora: quem clonar não consegue conferir as medidas.

## Arquivos

- `editais.py`: baixa o PDF principal de 20 contratações.
- `paginas.py`: conta as páginas sem texto.
- `trechos.py`: corta em trechos com a página.
- `indexar.py`: embeddings no Ollama e gravação no Chroma, com retomada.
- `buscar.py`: busca filtrada por edital.
- `avaliar_busca.py`: recall@4 contra o gabarito.
- `gerar.py`: RAG com o LLM, com retomada e espera no 429.
