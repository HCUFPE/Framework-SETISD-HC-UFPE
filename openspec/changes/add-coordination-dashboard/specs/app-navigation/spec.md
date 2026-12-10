# Spec Delta: app-navigation

## MODIFIED Requirements

### Requirement: Seções do menu lateral
O menu lateral SHALL exibir uma lista principal com os itens de trabalho permitidos à sessão, filtrados pelas permissões do usuário, seguida da seção "Gestão", com título. A seção "Gestão" contém o item "Painel da Coordenação" (`/painel`) e SHALL aparecer somente para usuários com a permissão `painel:consultar`. O acesso direto à rota `/painel` sem a permissão SHALL ser recusado.

#### Scenario: Usuário autenticado abre o sistema
- **WHEN** um usuário com `painel:consultar` vê o menu lateral expandido
- **THEN** são exibidos a lista principal com os itens permitidos e, abaixo dela, a seção "Gestão" com o item "Painel da Coordenação"

#### Scenario: Usuário sem acesso ao painel
- **WHEN** o usuário não possui `painel:consultar`
- **THEN** a seção "Gestão" e o item "Painel da Coordenação" não são exibidos
- **AND** o acesso direto à rota `/painel` é recusado

#### Scenario: Menu recolhido
- **WHEN** o usuário recolhe o menu lateral
- **THEN** o título da seção é ocultado e os itens continuam acessíveis pelos ícones, com o nome exibido como dica
