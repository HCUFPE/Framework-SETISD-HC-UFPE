## ADDED Requirements

### Requirement: Permissões do parecer preliminar e da revisão
O catálogo SHALL conceder `microscopia:registrar_parecer` somente a `MEDICO_RESIDENTE` e `microscopia:revisar_parecer` somente a `PATOLOGISTA_PRECEPTOR`. `COORDENACAO_ADMINISTRADOR` SHALL NOT receber nenhuma das duas. Um perfil combinado só SHALL recebê-las se incluir o perfil que as concede.

#### Scenario: Concessão exclusiva
- **WHEN** as permissões de cada perfil são resolvidas
- **THEN** apenas o residente registra o parecer e apenas o patologista o revisa

#### Scenario: Perfil combinado com a coordenação
- **WHEN** uma identidade tem os perfis `RECEPCIONISTA` e `COORDENACAO_ADMINISTRADOR`
- **THEN** ela não recebe `microscopia:revisar_parecer`
