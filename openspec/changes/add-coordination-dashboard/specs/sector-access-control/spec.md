# Spec Delta: sector-access-control

## ADDED Requirements

### Requirement: Consulta do Painel da Coordenação
O catálogo SHALL conceder `painel:consultar` somente ao perfil `COORDENACAO_ADMINISTRADOR`. A permissão SHALL cobrir apenas a leitura do resumo agregado do painel.

#### Scenario: Concessão exclusiva
- **WHEN** as permissões de cada perfil são resolvidas
- **THEN** apenas `COORDENACAO_ADMINISTRADOR` recebe `painel:consultar`
- **AND** um perfil combinado que inclua a coordenação também a recebe
