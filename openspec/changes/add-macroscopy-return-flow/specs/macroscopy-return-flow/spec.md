## ADDED Requirements

### Requirement: Não conformidade identificada na Macroscopia

O sistema SHALL permitir registrar uma não conformidade a partir da Macroscopia, com motivo de uma lista fechada e texto livre obrigatório apenas no motivo “Outros”. O usuário SHALL informar se a macro já salvou algo no AGHU; a resposta SHALL decidir entre devolver à Recepção, mantendo a solicitação, e cancelar o exame. O registro SHALL encerrar a ocorrência de Macroscopia e preservar o rascunho ou o registro existentes.

#### Scenario: Frascos divergentes antes de salvar no AGHU

- **WHEN** o profissional registra “quantidade de frascos divergente” e informa que a macro não salvou no AGHU
- **THEN** o caso fica `DEVOLVIDO` e sai da fila
- **AND** a linha do tempo mostra a não conformidade com a etapa `MACROSCOPIA`

#### Scenario: Erro depois de salvar no AGHU

- **WHEN** o profissional registra a não conformidade e informa que a macro já salvou no AGHU
- **THEN** o caso fica `CANCELADO` e sai da fila
- **AND** o número interno não é reaproveitado

#### Scenario: Motivo “Outros” sem texto

- **WHEN** o profissional escolhe “Outros” sem descrever o motivo
- **THEN** o servidor responde 422

### Requirement: Retorno para revisão da peça

O sistema SHALL aceitar um retorno da Microscopia para a Macroscopia como nova ocorrência pendente, com motivo e solicitante. A nova execução SHALL gerar um novo registro, sem alterar o registro anterior.

#### Scenario: Revisão da peça solicitada

- **WHEN** a Microscopia solicita a revisão da peça de um caso
- **THEN** o caso reaparece na fila da Macroscopia marcado como “Revisão da peça”
- **AND** o registro de macroscopia anterior permanece inalterado

### Requirement: Selo de retorno na fila

A fila da Macroscopia SHALL identificar o caso que voltou por retorno, separando o retorno técnico (revisão da peça) do retorno por erro (regularização após devolução), com o motivo quando houver.

#### Scenario: Caso regularizado após devolução

- **WHEN** a Recepção regulariza a devolução de um caso devolvido pela bancada
- **THEN** o caso aparece na fila como aguardando chegada, com o selo “Regularizado após devolução”

