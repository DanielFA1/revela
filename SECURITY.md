# Segurança

O Revela foi feito para rodar **no seu próprio computador**. Por padrão ele escuta só em
`127.0.0.1`, então outros aparelhos da rede não conseguem acessar.

## Se você for expor na rede ou na internet

- `--host 0.0.0.0` deixa qualquer aparelho da rede usar. Faça isso só em redes que você confia.
- Não há autenticação nem limite de requisições: coloque atrás de um proxy reverso
  (nginx, Caddy) com autenticação e rate limit se for publicar na internet.
- Ajuste os limites (`REVELA_MAX_UPLOAD_MB`, `REVELA_MAX_ENTRADA_MP`, `REVELA_MAX_SAIDA_MP`)
  para o tamanho da sua máquina. Recursos de IA usam bastante CPU e memória.

## O que o Revela já faz

- Recusa imagens acima de `REVELA_MAX_ENTRADA_MP` antes de decodificar (proteção contra
  "bombas de descompressão").
- Confere o SHA-256 de cada modelo baixado; os pesos PyTorch são carregados com unpickle restrito
  (spandrel).
- Não grava nenhum arquivo enviado em disco; tudo é processado em memória. Respostas com imagens
  vão com `Cache-Control: no-store` e o service worker não as guarda.
- A fila tem limite de tarefas (`REVELA_FILA_MAX`) e os resultados expiram (`REVELA_RESULTADO_MIN`).
  Os IDs das tarefas são aleatórios (128 bits): outra pessoa na rede não consegue adivinhar e baixar
  o resultado de alguém.
- Nomes de arquivo informados pelo usuário não conseguem sair da pasta do zip.

## Reportando uma vulnerabilidade

Por favor, **não abra issue pública**. Use a aba *Security → Report a vulnerability* do
repositório no GitHub (aviso privado). Respondo assim que possível.
