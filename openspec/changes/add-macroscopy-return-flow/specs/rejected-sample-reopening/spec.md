## MODIFIED Requirements

### Requirement: Reabertura de caso devolvido

O sistema MUST reativar um caso devolvido regularizado sem apagar nem sobrescrever os registros anteriores da ocorrência. Quando a devolução ocorreu na Recepção, o caso SHALL retornar ao estado ativo salvo na ocorrência. Quando ocorreu em etapa posterior, o sistema SHALL criar uma nova ocorrência `PENDENTE` da etapa de origem da devolução, em vez de restaurar o status anterior. Um caso cancelado SHALL NOT ser reaberto.

#### Scenario: Caso devolvido na Recepção retoma o estado ativo anterior

- **WHEN** a devolução pertence a um caso em `DEVOLVIDO` sem ocorrência de etapa posterior à Recepção e a nova amostra é marcada como recebida
- **THEN** o caso retorna ao estado ativo salvo na ocorrência, ou a `RECEBIDO` quando o registro legado não possuir esse estado, e recebe um evento imutável `FLUXO_REABERTO`

#### Scenario: Caso devolvido na Macroscopia volta à fila

- **WHEN** a devolução foi registrada com a etapa `MACROSCOPIA` e a ocorrência é regularizada
- **THEN** o sistema cria uma nova ocorrência `MACROSCOPIA` `PENDENTE` e registra o evento `FLUXO_REABERTO`
- **AND** o registro e o laudo macroscópicos anteriores permanecem inalterados
