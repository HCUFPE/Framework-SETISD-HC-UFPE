## MODIFIED Requirements

### Requirement: Catálogo explícito e evolutivo de permissões

O catálogo SHALL conceder somente permissões explícitas para operações existentes e SHALL distinguir consulta, execução, alteração e aprovação quando esses fluxos forem implementados. O catálogo SHALL evoluir junto com cada módulo; uma matriz global completa SHALL NOT bloquear a conclusão desta mudança. Operações ainda inexistentes SHALL permanecer sem endpoint e sem concessão.

#### Scenario: Pedido de revisão da peça

- **WHEN** uma identidade possui o perfil `MEDICO_RESIDENTE` ou `PATOLOGISTA_PRECEPTOR`
- **THEN** o catálogo concede `macroscopia:solicitar_revisao`
- **AND** `PROFISSIONAL_MACROSCOPIA` não recebe essa permissão
