# Spec Delta: app-navigation

## MODIFIED Requirements

### Requirement: Seções do menu lateral
O menu lateral SHALL exibir as seções "Recepção", "Microscopia" e "Outros", cada uma com título. A seção "Recepção" contém Recepção de amostras, Consulta de casos e Devoluções, nessa ordem. A seção "Microscopia" contém Fila da Microscopia e SHALL aparecer somente para usuários com a permissão `microscopia:consultar`. A seção "Outros" contém Início, Componentes, Novidades dos Componentes, Exemplo e Configurações, nessa ordem.

#### Scenario: Usuário autenticado abre o sistema
- **WHEN** o usuário autenticado vê o menu lateral expandido
- **THEN** são exibidas as seções "Recepção" e "Outros", com os itens na ordem definida, e o item de devoluções se chama "Devoluções"
- **AND** a seção "Microscopia" aparece entre elas somente quando o usuário tem a permissão `microscopia:consultar`

#### Scenario: Usuário sem a permissão de microscopia
- **WHEN** o usuário não possui `microscopia:consultar`
- **THEN** a seção "Microscopia" e o item "Fila da Microscopia" não são exibidos
- **AND** o acesso direto à rota `/microscopia` é recusado

#### Scenario: Menu recolhido
- **WHEN** o usuário recolhe o menu lateral
- **THEN** os títulos das seções são ocultados e os itens continuam acessíveis pelos ícones, com o nome exibido como dica
