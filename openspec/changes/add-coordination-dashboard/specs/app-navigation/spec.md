# Spec Delta: app-navigation

## ADDED Requirements

### Requirement: Seção "Gestão" do menu lateral
O menu lateral SHALL exibir, após os itens principais, a seção "Gestão" com o item "Painel da Coordenação" (`/painel`). A seção SHALL aparecer somente para usuários com `painel:consultar`, e o acesso direto à rota sem a permissão SHALL ser recusado.

#### Scenario: Coordenação abre o sistema
- **WHEN** um usuário com `painel:consultar` vê o menu expandido
- **THEN** a seção "Gestão" aparece com o item "Painel da Coordenação"

#### Scenario: Usuário sem a permissão
- **WHEN** o usuário não possui `painel:consultar`
- **THEN** a seção "Gestão" não é exibida

#### Scenario: Menu recolhido
- **WHEN** o menu está recolhido
- **THEN** o título da seção fica oculto visualmente e o item continua acessível pelo ícone, com o nome como dica
