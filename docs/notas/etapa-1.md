# Etapa 1: linha de base e instrumentação

## Números medidos

| Métrica | Valor |
|---|---|
| qwen2.5:3b, geração | 10,8 tokens/s |
| qwen2.5:7b, geração | 5,1 tokens/s |
| qwen2.5:3b, leitura do prompt | 65,9 tokens/s |
| qwen2.5:7b, leitura do prompt | 18,2 tokens/s |
| Classificador, contratações | 200 |
| Classificador, JSON quebrado | 0 de 200 |
| Classificador, latência p50 | 15,0 s |
| Classificador, latência p95 | 65,8 s (máx. 134,5 s) |
| Classificador, tempo total | 75,7 min |
| Classificador, tokens de entrada | média 738, máx. 3.890 |
| Classificador, tokens de saída | média 65 |
| Classificador, decisões | 179 nao_encaixa, 19 duvida, 2 encaixa |
| Classificador, acurácia | sem gabarito ainda (etapa 2) |

## O que não funcionou

### 1. O Notepad salvou o arquivo de chaves como `.env.txt`
- Evidência: o `git status` listou `.env.txt` entre os arquivos não rastreados, com o mesmo tamanho do `.env` (178 bytes). O `.gitignore` ignorava `.env`, não `.env.txt`, então um `git add .` teria mandado as chaves para o GitHub. Apaguei com `Remove-Item .env.txt` antes do primeiro commit.
- O que aprendi: o `.gitignore` protege nomes, não conteúdo. Antes de todo commit, olhar o `git status` é o que pega o arquivo com o nome errado. No Windows, o Notepad acrescenta `.txt` sozinho quando o tipo está em "Documentos de texto".

### 2. O PowerShell 5.1 gravou o `.gitignore` com BOM
- Evidência: o `-Encoding utf8` do PowerShell 5.1 grava 3 bytes invisíveis no início do arquivo. A primeira regra deixou de ser `.venv/` e virou `﻿.venv/`, que não bate com a pasta. A `.venv` só não apareceu no `git status` porque o uv cria um `.gitignore` próprio dentro dela. Regravei com `[IO.File]::WriteAllText`, que não põe BOM.
- O que aprendi: algo funcionar não quer dizer que a minha configuração está certa. Aqui foi sorte, não proteção. No PowerShell 5.1, arquivo de configuração se grava com `[IO.File]::WriteAllText`.

### 3. A API do PNCP passou do timeout de 30 s
- Evidência: a primeira chamada da coleta imprimiu `erro de rede (ReadTimeout), tentativa 1`, e a segunda tentativa trouxe as 70 contratações de pregão. Sem a repetição com espera crescente, o script teria parado na primeira chamada.
- O que aprendi: API pública de governo é lenta e instável, e a repetição com espera precisa existir desde a primeira versão. Subi o timeout para 60 s.

### 4. Os itens vieram cortados em 10 por paginação não documentada
- Evidência: as contratações vieram com exatamente 10 itens cada. A API de itens pagina de 10 em 10, e a documentação de consulta não diz isso. O script terminou sem erro, e o dado estava incompleto. Depois de paginar, uma contratação chegou a 761 itens.
- O que aprendi: o erro mais perigoso é o que não dá erro. Um número redondo e repetido (10, 50, 100) num dado real é sinal de corte. Agora confiro a distribuição antes de confiar na coleta.

### 5. `itemCategoriaNome` veio "Não se aplica" em 685 de 685 itens e o NCM só está em 14% deles
- Evidência: o campo de categoria veio "Não se aplica" em todos os itens da primeira coleta. O NCM só está preenchido em 512 de 3.684 itens, e os mais comuns são de saúde.
- O que aprendi: um campo com nome promissor não garante dado útil. Contar os valores antes de planejar a solução em cima dele. Sem categoria, a classificação tem que vir da descrição dos itens, e é aí que o LLM entra.

### 6. Busca por palavra-chave deu falso positivo
- Evidência: buscar "sistema", "rede", "informática" e "tecnologia" no objeto achou 27 candidatos, entre eles um registro de preços de gêneros alimentícios e um serviço de vigilância. Os dois entraram por causa de "Sistema de Registro de Preços", que é o nome de um procedimento de compra, não de TI.
- O que aprendi: palavra-chave não entende contexto. Esse falso positivo é a justificativa do projeto: se a busca simples bastasse, não precisaria de LLM.

### 7. O 3B errou um caso óbvio e o 7B quebrou o formato do JSON
- Evidência: num contrato de suporte técnico e rede lógica para escolas, o 3B disse "não encaixa", com confiança 0,2 e o motivo "a especialização não está garantida". O 7B acertou, mas devolveu o JSON dentro de um bloco ` ```json ` e escreveu o campo como `confiança`, com cedilha. Um `json.loads` direto falha, e `resposta["confianca"]` daria `KeyError`. O 7B também deu confiança 0,95 e, na mesma resposta, escreveu que "a empresa deve verificar se possui as competências".
- O que aprendi: acertar a classificação e devolver uma resposta utilizável são coisas diferentes, e as duas precisam ser medidas. A confiança que o modelo declara não bate com o texto que ele mesmo escreve. Escolhi o 3B pela velocidade (10,8 contra 5,1 tokens/s) e pelo formato.

### 8. O primeiro commit saiu com meu e-mail pessoal
- Evidência: o `git log` mostrava o Gmail como autor do commit da etapa 1.
- Correção: `git commit --amend --reset-author` com o e-mail noreply do GitHub, seguido de `git push --force`.
- O que aprendi: configurar `user.email` no repositório antes do primeiro commit. Num repositório público, o e-mail do autor fica visível para todo mundo, e o noreply do GitHub resolve isso. O `--force` só foi aceitável porque ninguém mais tinha clonado o repositório.

### 9. A coleta pegou 200 contratações, todas do mesmo dia
- Evidência: as 200 primeiras de cada busca eram de 24/11. A API ordena por data, e o corte `[:TOTAL]` pegava só o começo.
- O que aprendi: "pegar os primeiros N" não é amostra, é viés. Se a fonte vem ordenada, o corte herda a ordem. Conferir a distribuição de datas antes de usar o conjunto.

### 10. Baixar a semana inteira era inviável
- Evidência: 168 páginas de pregão e 308 de dispensa, com ReadTimeout no meio. Parei com Ctrl+C.
- Decisão: sortear 4 páginas por modalidade (amostragem por conglomerados, semente 42) e sortear as contratações dentro delas.
- Alternativa descartada: baixar tudo e fazer amostragem aleatória simples. Sem viés, mas com horas de API instável.
- O que aprendi: o método de amostragem é uma decisão de custo, não só de estatística. Sortear páginas em vez de contratações troca um pouco de viés por horas de coleta, e essa troca precisa ficar escrita.

### 11. O sorteio por páginas ainda concentra dias
- Evidência: 24/11 = 71, 25/11 = 46, 26/11 = 17, 27/11 = 15, 28/11 = 1, 29/11 = 3, 30/11 = 47.
- Leitura: o fim de semana baixo é real (os órgãos quase não publicam). O resto é efeito do método: cada página da API cobre um bloco de um mesmo dia. O pregão tem 4 páginas sorteadas e só 3 dias, com 40 contratações em 24/11. A dispensa também ficou com 3 dias. A concorrência, com poucas páginas na semana, cobriu os 7 dias.
- O que aprendi: amostra por conglomerado concentra o que está dentro de cada conglomerado. Não é erro, é o preço do método, mas tem que ser medido e declarado, e não descoberto depois.

### 12. Decisão certa com motivo inventado
- Evidência: no teste com 3 casos, uma licitação de materiais descartáveis (1º item: colher descartável) saiu "nao_encaixa" com o motivo "itens relacionados a material de expediente, como toner avulso e papel". Esse trecho é cópia literal da lista `nao_atua_com` do prompt.
- Leitura: a acurácia não pega isso, porque o rótulo está certo. Avaliar o motivo é trabalho para a etapa 6 (LLM como juiz).
- O que aprendi: o modelo pode acertar o rótulo pelo motivo errado. Uma métrica que só olha o rótulo não enxerga isso. Ler as respostas, e não só contar, é parte da avaliação.

### 13. JSON válido, conteúdo copiado do exemplo
- Evidência: 0 de 200 respostas com JSON quebrado. Mas em 3 dos 21 casos que não saíram "nao_encaixa", o motivo é literalmente "frase curta", o texto do exemplo no prompt. Nos 179 casos "nao_encaixa" isso não foi conferido.
- Leitura: a métrica "JSON quebrado" mede o formato, não o conteúdo. Com o formato de exemplo no prompt, o 3B não quebrou o JSON nenhuma vez, mas copiou o exemplo.
- O que aprendi: modelo pequeno copia o que está no prompt. Um exemplo de formato com texto de verdade ("frase curta") vira resposta. JSON válido não quer dizer resposta válida.

### 14. "duvida" usado como um "não" educado
- Evidência: casos com motivo "nenhum item menciona TI", "sacos plásticos" e "reforma de uma escola" saíram como "duvida". A confiança variou de 0,3 a 0,8 para casos equivalentes. Um motivo repetiu a lista `nao_atua_com` inteira duas vezes.
- Suspeita a conferir no gabarito: "hospedagem de e-mail" e "discos rígidos Dell" saíram como "duvida", mas estão na lista `atua_com` (nuvem e storage).
- O que aprendi: o "duvida" só tem valor se o modelo o usar para casos realmente duvidosos. Aqui ele virou um jeito de não decidir, e a confiança declarada não separa os casos. Para medir isso, precisava de um gabarito, que é a etapa 2.

## Conjunto de avaliação congelado

- `data/raw/contratacoes.jsonl`: 200 contratações (70 pregões eletrônicos, 70 dispensas e 60 concorrências eletrônicas), de 24/11 a 30/11/2026, semente 42.
- 3.684 itens no total, nenhuma contratação sem itens e nenhuma com quantidade múltipla de 50 (sem sinal de corte na paginação).
- Uma contratação tem 761 itens. O classificador manda só os primeiros 20 (`MAX_ITENS`). Um item de TI depois da posição 20 não é visto.
- Uma compra veio com ano 2027 (dado do órgão).
- O arquivo fica fora do git (`data/` no .gitignore). A semente reproduz as páginas sorteadas, mas não o conteúdo, porque a API muda.
