## MODIFIED Requirements

### Requirement: Item e rota inicial da Imuno-histoquímica
O menu lateral unificado (sem títulos de seção) SHALL exibir o item `"Fila da IHQ"` apontando para `/ihq`, com ícone distinto das demais filas (`SwatchIcon`), visível somente para usuários com `ihq:registrar`. Ao autenticar ou acessar `/`, o perfil `TECNICO_IHQ` SHALL ser redirecionado diretamente para `/ihq`.

#### Scenario: Técnico de IHQ faz login
- **WHEN** o usuário `ihq` efetua login
- **THEN** o sistema o redireciona para `/ihq` e exibe `"Fila da IHQ"` e `"Consulta de casos"` no menu lateral
