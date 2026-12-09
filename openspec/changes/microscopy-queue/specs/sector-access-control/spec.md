# Spec Delta: sector-access-control

## MODIFIED Requirements

### Requirement: Catálogo explícito e evolutivo de permissões

O catálogo SHALL conceder somente permissões explícitas para operações existentes e SHALL distinguir consulta, execução, alteração e aprovação quando esses fluxos forem implementados. O catálogo SHALL evoluir junto com cada módulo; uma matriz global completa SHALL NOT bloquear a conclusão desta mudança. Operações ainda inexistentes SHALL permanecer sem endpoint e sem concessão.

#### Scenario: Operação futura sem concessão

- **WHEN** um módulo futuro introduz uma operação ainda não incluída no catálogo
- **THEN** o backend nega a operação por padrão até que ela seja definida e receba uma permissão explícita
- **AND** a falta de uma matriz global completa não bloqueia os módulos já implementados

#### Scenario: Consulta de devoluções pela Recepção

- **WHEN** uma identidade possui o perfil `RECEPCIONISTA` ou `COORDENACAO_ADMINISTRADOR`
- **THEN** o catálogo concede `devolucoes:consultar` para listar rejeições e devoluções existentes
- **AND** concede `devolucoes:alterar_situacao` para atualizar sua situação
- **AND** outros perfis não recebem essas permissões por consequência da consulta de casos

#### Scenario: Consulta da fila da Microscopia

- **WHEN** uma identidade possui o perfil `MEDICO_RESIDENTE`, `PATOLOGISTA_PRECEPTOR` ou `COORDENACAO_ADMINISTRADOR`
- **THEN** o catálogo concede `microscopia:consultar` para consultar a fila de casos da Microscopia
- **AND** nenhum outro perfil recebe essa permissão
- **AND** a permissão não concede, por consequência, parecer, revisão, aprovação ou devolução (inclusive para o administrador, que não libera laudo), que permanecem sem concessão até serem implementados
