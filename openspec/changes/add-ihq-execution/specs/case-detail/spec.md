## MODIFIED Requirements

### Requirement: Aba IHQ com resumo de rodadas e observação técnica
A aba IHQ do detalhe do caso (`DetalheCaso.vue`) SHALL exibir, além dos metadados do vínculo recebido na Recepção, a observação técnica consolidada (`observacaoTecnica`, com fallback de leitura para `resultadoTecnico` legado) e o resumo cronológico das rodadas do exame (número da rodada, via interna/externa, blocos, anticorpos, status e datas).

#### Scenario: Caso com IHQ contendo rodadas registradas
- **WHEN** o usuário abre o detalhe de um caso com exame IHQ que possui rodadas
- **THEN** a aba IHQ exibe cada rodada com seus blocos, anticorpos, status e datas, sem quebrar a exibição de IHQs ainda em `SOLICITADA` sem rodadas
