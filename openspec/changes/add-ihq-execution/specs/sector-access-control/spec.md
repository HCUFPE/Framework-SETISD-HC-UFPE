## ADDED Requirements

### Requirement: Permissões do módulo de IHQ e de documentos
O catálogo SHALL conceder `ihq:registrar`, `ihq:concluir` e `documentos:consultar` a `TECNICO_IHQ`. SHALL conceder `documentos:consultar` a `MEDICO_RESIDENTE`, `PATOLOGISTA_PRECEPTOR` e `COORDENACAO_ADMINISTRADOR`. Demais combinações SHALL permanecer negadas por padrão.

#### Scenario: Técnico de IHQ
- **WHEN** uma identidade possui apenas o perfil `TECNICO_IHQ`
- **THEN** o catálogo concede `ihq:registrar`, `ihq:concluir` e `documentos:consultar`

#### Scenario: Perfis sem acesso à bancada de IHQ
- **WHEN** uma identidade possui `RECEPCIONISTA`, `PROFISSIONAL_MACROSCOPIA`, `TECNICO_PROCESSAMENTO`, `TECNICO_ARQUIVO` ou `COORDENACAO_ADMINISTRADOR`
- **THEN** as rotas de fila, chegada e bancada de IHQ respondem 403

#### Scenario: Gestão de catálogos ainda sem permissão
- **WHEN** a gestão de anticorpos e laboratórios externos ainda não possui endpoint (`IHQ-0006`)
- **THEN** o catálogo não contém permissão de gestão de catálogos de IHQ
- **AND** a permissão só é criada junto com o endpoint correspondente
