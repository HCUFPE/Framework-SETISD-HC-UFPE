## ADDED Requirements

### Requirement: Laudo macroscópico versionado no detalhe

O detalhe do caso SHALL exibir, no registro da Macroscopia, o texto da versão vigente do laudo e, havendo correções, as versões anteriores com autor, data/hora, motivo e a diferença em relação à versão anterior.

#### Scenario: Caso com correção

- **WHEN** o usuário abre a aba Macroscopia de um caso com o laudo na versão 2
- **THEN** o registro mostra o texto da versão 2
- **AND** a lista de versões mostra a versão 1 como substituída
