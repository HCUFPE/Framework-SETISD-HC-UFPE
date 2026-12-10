## MODIFIED Requirements

### Requirement: Catálogo explícito e evolutivo de permissões
O catálogo SHALL conceder `ihq:registrar`, `ihq:concluir` e `documentos:consultar` a `TECNICO_IHQ`, `ihq:gerenciar_catalogos` e `documentos:consultar` a `COORDENACAO_ADMINISTRADOR` e `documentos:consultar` a `MEDICO_RESIDENTE` e `PATOLOGISTA_PRECEPTOR`, mantendo negadas por padrão todas as demais combinações.

#### Scenario: Permissões do módulo de IHQ e documentos
- **WHEN** uma identidade possui apenas o perfil `TECNICO_IHQ`
- **THEN** o catálogo concede `ihq:registrar`, `ihq:concluir` e `documentos:consultar`
- **AND** não concede `ihq:gerenciar_catalogos`
- **AND** perfis como `RECEPCIONISTA`, `PROFISSIONAL_MACROSCOPIA`, `TECNICO_PROCESSAMENTO`, `TECNICO_ARQUIVO` e `COORDENACAO_ADMINISTRADOR` recebem 403 nas rotas de fila, chegada e bancada de IHQ
