## Erros conhecidos

- **Nome das notificações (milissegundos):** o arquivo se chama `<milissegundos desde 1970>.json`.
  Se o nome já existir, a notificação nova **não é gravada** (é levantado o erro
  `NotificacaoJaExiste`) e a existente fica como está. Se o relógio do servidor for atrasado,
  a ordem da lista (feita pelo nome) pode ficar errada. Se virar problema: acrescentar um
  sufixo aleatório ao nome.

- **Conta gravada ao mesmo tempo pela rotina e pela pessoa:** pode acontecer de a pessoa editar
  o arquivo ao mesmo tempo em que a rotina.py lê e o atualiza, as duas leem o arquivo inteiro,
  mudam um campo e gravam. Se coincidir no mesmo instante, uma alteração pode se perder ou a
  gravação falhar. É raro; se virar problema, usar uma trava nas gravações de conta.
