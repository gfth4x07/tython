## Erros conhecidos

- **Nome das notificações (milissegundos):** o arquivo se chama `<milissegundos desde 1970>.json`.
  Se o nome já existir, a notificação nova **não é gravada** (é levantado o erro
  `NotificacaoJaExiste`) e a existente fica como está. Se o relógio do servidor for atrasado,
  a ordem da lista (feita pelo nome) pode ficar errada. Se virar problema: acrescentar um
  sufixo aleatório ao nome.
