# Etapa 1: linha de base e instrumentação

## Números medidos

| Métrica | Valor |
|---|---|
| qwen2.5:3b, geração | 10,8 tokens/s |
| qwen2.5:7b, geração | 5,1 tokens/s |
| qwen2.5:3b, leitura do prompt | 65,9 tokens/s |
| qwen2.5:7b, leitura do prompt | 18,2 tokens/s |

## O que não funcionou

### 1. O Notepad salvou o arquivo de chaves como `.env.txt`
- Evidência:
- O que aprendi:

### 2. O PowerShell 5.1 gravou o `.gitignore` com BOM
- Evidência:
- O que aprendi:

### 3. A API do PNCP passou do timeout de 30 s
- Evidência:
- O que aprendi:

### 4. Os itens vieram cortados em 10 por paginação não documentada
- Evidência:
- O que aprendi:

### 5. `itemCategoriaNome` veio "Não se aplica" em 685 de 685 itens e o NCM só está em 14% deles
- Evidência:
- O que aprendi:

### 6. Busca por palavra-chave deu falso positivo
- Evidência:
- O que aprendi:

### 7. O 3B errou um caso óbvio e o 7B quebrou o formato do JSON
- Evidência:
- O que aprendi:

### 8. O primeiro commit saiu com meu e-mail pessoal
- Evidência: o `git log` mostrava o Gmail como autor do commit da etapa 1.
- Correção: `git commit --amend --reset-author` com o e-mail noreply do GitHub, seguido de `git push --force`.
- O que aprendi:

### 9. A coleta pegou 200 contratações, todas do mesmo dia
- Evidência: as 200 primeiras de cada busca eram de 24/11. A API ordena por data, e o corte `[:TOTAL]` pegava só o começo.
- O que aprendi:

### 10. Baixar a semana inteira era inviável
- Evidência: 168 páginas de pregão e 308 de dispensa, com ReadTimeout no meio. Parei com Ctrl+C.
- Decisão: sortear 4 páginas por modalidade (amostragem por conglomerados, semente 42) e sortear as contratações dentro delas.
- Alternativa descartada: baixar tudo e fazer amostragem aleatória simples. Sem viés, mas com horas de API instável.
- O que aprendi:

### 11. O sorteio por páginas ainda concentra dias
- Evidência: 24/11 = 71, 25/11 = 46, 26/11 = 17, 27/11 = 15, 28/11 = 1, 29/11 = 3, 30/11 = 47.
- Leitura: o fim de semana baixo é real (os órgãos quase não publicam). O resto é efeito do método: cada página da API cobre um bloco de um mesmo dia. O pregão tem 4 páginas sorteadas e só 3 dias, com 40 contratações em 24/11. A dispensa também ficou com 3 dias. A concorrência, com poucas páginas na semana, cobriu os 7 dias.
- O que aprendi:

## Conjunto de avaliação congelado

- `data/raw/contratacoes.jsonl`: 200 contratações (70 pregões eletrônicos, 70 dispensas e 60 concorrências eletrônicas), de 24/11 a 30/11/2026, semente 42.
- 3.684 itens no total, nenhuma contratação sem itens e nenhuma com quantidade múltipla de 50 (sem sinal de corte na paginação).
- Uma contratação tem 761 itens. Não cabe no prompt do 3B, e isso fica para decidir no classificador.
- Uma compra veio com ano 2027 (dado do órgão).
- O arquivo fica fora do git (`data/` no .gitignore). A semente reproduz as páginas sorteadas, mas não o conteúdo, porque a API muda.
