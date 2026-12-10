## ADDED Requirements

### Requirement: Item e rota inicial da Imuno-histoquímica
O menu lateral SHALL exibir o item "Fila da IHQ", apontando para `/ihq`, somente para usuários com `ihq:registrar`. O perfil `TECNICO_IHQ` SHALL ser redirecionado para `/ihq` ao autenticar ou acessar `/`.

#### Scenario: Técnico de IHQ faz login
- **WHEN** o usuário `ihq` efetua login
- **THEN** o sistema o redireciona para `/ihq`
- **AND** exibe "Fila da IHQ" e "Consulta de casos" no menu lateral

#### Scenario: Perfil sem permissão de IHQ
- **WHEN** um usuário sem `ihq:registrar` acessa o sistema
- **THEN** o item "Fila da IHQ" não aparece no menu
