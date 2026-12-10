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

#### Scenario: Permissões da Macroscopia

- **WHEN** uma identidade possui o perfil `PROFISSIONAL_MACROSCOPIA` ou `MEDICO_RESIDENTE`
- **THEN** o catálogo concede `macroscopia:registrar` e `macroscopia:concluir`
- **AND** `COORDENACAO_ADMINISTRADOR` não recebe essas permissões de forma implícita
- **AND** `PATOLOGISTA_PRECEPTOR` não recebe `macroscopia:registrar` nem `macroscopia:concluir` (decisão provisória da Dupla B em 09/12, pendente de validação final do SAP), mantendo correção do laudo e solicitação de revisão da peça

#### Scenario: Recepcionista tenta assumir caso na Macroscopia

- **WHEN** um usuário apenas com `RECEPCIONISTA` chama a chegada na Macroscopia
- **THEN** o servidor responde 403

#### Scenario: Permissões do Processamento técnico

- **WHEN** uma identidade possui o perfil `TECNICO_PROCESSAMENTO`
- **THEN** o catálogo concede `processamento:registrar` e `processamento:concluir`
- **AND** os perfis da Macroscopia e `COORDENACAO_ADMINISTRADOR` não recebem essas permissões de forma implícita

