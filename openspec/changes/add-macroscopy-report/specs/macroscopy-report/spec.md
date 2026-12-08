## ADDED Requirements

### Requirement: Laudo macroscópico na conclusão

A conclusão da macroscopia SHALL gravar a versão 1 do laudo macroscópico, com o texto confirmado pelo responsável, o autor autenticado e a data/hora.

#### Scenario: Conclusão gera laudo

- **WHEN** o profissional conclui a macroscopia de um HP
- **THEN** o caso passa a ter um laudo macroscópico na versão 1

### Requirement: Correções versionadas e auditadas

Uma correção do laudo macroscópico SHALL criar uma nova versão ligada à anterior, com motivo, autor e data/hora. A versão anterior SHALL passar a `SUBSTITUIDO` e SHALL permanecer inalterada e consultável.

#### Scenario: Residente corrige o texto

- **WHEN** um residente registra uma correção com motivo
- **THEN** a nova versão passa a ser a vigente
- **AND** o histórico mostra quem corrigiu, quando e o que mudou

#### Scenario: Correção sem motivo

- **WHEN** a correção é enviada sem motivo
- **THEN** o servidor responde 422

#### Scenario: Correção com lacuna de máscara pendente

- **WHEN** o texto corrigido ainda tem uma lacuna de máscara, como `{{tamanho}}`
- **THEN** o servidor responde 422 e nenhuma versão é gravada, como na conclusão

#### Scenario: Perfil sem permissão

- **WHEN** um recepcionista tenta corrigir o laudo
- **THEN** o servidor responde 403

#### Scenario: Correção concorrente

- **WHEN** dois usuários corrigem a partir da mesma versão vigente
- **THEN** a primeira correção é gravada e a segunda recebe 409, sem criar versão
