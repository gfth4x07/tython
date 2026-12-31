Lista de coisas a implmentar:
- [ ] Sistema de disponibilidade
  - [x] Interface para o usuário selecionar
  - [x] Os conhecimentos cruzarem os dados dos usuários
  - [ ] Decidir se a disponibilidade será público ou privado. (por enquanto privado)
  - [ ] Tipo aula particular, procura horário de qualquer pessoa de pode ensinar e minha disponibilidade.
  - [-] Privacidade, deixar possível encontrar disponibilidade apenas com um número minimo de interessados
          assim caso haja apenas 1 pessoa, não será possível descobrir sua disponibilidade.
          por enquanto o minimo é 3
  - [x] Verificar dentro da disponibilidade do usuário
  - [x] Selecionar em quais grupos pesquisar
  - [ ] enviar notificação

Abaixo do sistema de disponibilidade colocar um sistema de convite de eventos
- Sistema de convite de eventos
  enviar convite com um horario e algum conhecimento.
  opções aceitar ou recusar




Ok, atualizado.
Agora precisaremos de uma central de notificação para cada usuário.
Portanto uma pasta "notificacao" será feita dentro da pasta pública de cada usuário e cada notificação será um arquivo json.
características de uma notificação: 
  * timestamp,
  * nao_lida, 
  * tipo (mensagem, evento_marcado, sugestão_de_evento, ...), # Importante para configuraçôes
  * conteudo.
o nome do arquivo será apenas um timestamp de quando foi criado


Atualizar o README com o sistema de Disponibilidade e cruzamento de horário

Funcionalidade de baixar os arquivos 
 * do usuário a partir da página /ui/eu.
 * dos conhecimentos
