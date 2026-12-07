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

### 12. Decisão certa com motivo inventado
- Evidência: no teste com 3 casos, uma licitação de materiais descartáveis (1º item: colher descartável) saiu "nao_encaixa" com o motivo "itens relacionados a material de expediente, como toner avulso e papel". Esse trecho é cópia literal da lista `nao_atua_com` do prompt.
- Leitura: a acurácia não pega isso, porque o rótulo está certo. Avaliar o motivo é trabalho para a etapa 6 (LLM como juiz).
- O que aprendi:

### 13. JSON válido, conteúdo copiado do exemplo
- Evidência: 0 de 200 respostas com JSON quebrado. Mas em 3 dos 21 casos que não saíram "nao_encaixa", o motivo é literalmente "frase curta", o texto do exemplo no prompt. Nos 179 casos "nao_encaixa" isso não foi conferido.
- Leitura: a métrica "JSON quebrado" mede o formato, não o conteúdo. Com o formato de exemplo no prompt, o 3B não quebrou o JSON nenhuma vez, mas copiou o exemplo.
- O que aprendi:

### 14. "duvida" usado como um "não" educado
- Evidência: casos com motivo "nenhum item menciona TI", "sacos plásticos" e "reforma de uma escola" saíram como "duvida". A confiança variou de 0,3 a 0,8 para casos equivalentes. Um motivo repetiu a lista `nao_atua_com` inteira duas vezes.
- Suspeita a conferir no gabarito: "hospedagem de e-mail" e "discos rígidos Dell" saíram como "duvida", mas estão na lista `atua_com` (nuvem e storage).
- O que aprendi:

## Conjunto de avaliação congelado

- `data/raw/contratacoes.jsonl`: 200 contratações (70 pregões eletrônicos, 70 dispensas e 60 concorrências eletrônicas), de 24/11 a 30/11/2026, semente 42.
- 3.684 itens no total, nenhuma contratação sem itens e nenhuma com quantidade múltipla de 50 (sem sinal de corte na paginação).
- Uma contratação tem 761 itens. O classificador manda só os primeiros 20 (`MAX_ITENS`). Um item de TI depois da posição 20 não é visto.
- Uma compra veio com ano 2027 (dado do órgão).
- O arquivo fica fora do git (`data/` no .gitignore). A semente reproduz as páginas sorteadas, mas não o conteúdo, porque a API muda.
