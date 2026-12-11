## ADDED Requirements

### Requirement: IHQ paralela no Painel da Coordenação
O painel SHALL contar o caso em cada etapa com ocorrência ativa, incluindo a ocorrência `IHQ` vinculada a um exame, que corre em paralelo ao fluxo linear. A entrada na IHQ paralela SHALL ser o início registrado da ocorrência ou, na falta dele, a sua criação. Os totais SHALL contar casos distintos.

#### Scenario: Caso ativo na Microscopia e na IHQ
- **WHEN** um caso HP tem ocorrência ativa na Microscopia e ocorrência `IHQ` ativa vinculada a um exame
- **THEN** o caso conta nas linhas da Microscopia e da IHQ
- **AND** conta uma única vez nos totais de ativos, urgentes e acima do prazo

#### Scenario: IHQ concluída não altera a entrada da etapa linear
- **WHEN** a ocorrência `IHQ` paralela é concluída depois da Microscopia e a Aprovação é aberta
- **THEN** a entrada na Aprovação é a conclusão da Microscopia
