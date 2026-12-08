## ADDED Requirements

### Requirement: Registro sequencial de passagens por etapa

O sistema SHALL registrar cada passagem de um caso por uma etapa como uma ocorrência própria, com sequência única por caso, status, responsáveis e horários de início e conclusão. Um retorno a uma etapa já executada SHALL criar uma nova ocorrência, sem sobrescrever as anteriores.

#### Scenario: Confirmação de entrada de um HP

- **WHEN** a Recepção confirma a entrada de um caso HP
- **THEN** o sistema cria a ocorrência `RECEPCAO` com status `CONCLUIDA` e a ocorrência `MACROSCOPIA` com status `PENDENTE`
- **AND** o caso mantém `etapaAtual = "MACROSCOPIA"`

#### Scenario: Confirmação de entrada de uma Revisão de Lâmina

- **WHEN** a Recepção confirma a entrada de um caso `REVISAO`
- **THEN** o sistema cria a ocorrência `RECEPCAO` com status `CONCLUIDA` e a ocorrência `MICROSCOPIA` com status `PENDENTE`
- **AND** nenhuma ocorrência `MACROSCOPIA` é criada

#### Scenario: Retorno à mesma etapa

- **WHEN** um caso volta a uma etapa já concluída
- **THEN** o sistema cria uma nova ocorrência com a próxima sequência
- **AND** as ocorrências anteriores permanecem inalteradas

### Requirement: Coerência entre ocorrência ativa e estado do caso

Toda transição de etapa SHALL atualizar, na mesma transação, a ocorrência de etapa, `etapaAtual`, `etapaAtualDesde` e o `status` do caso. Uma falha em qualquer gravação SHALL desfazer a operação inteira.

#### Scenario: Falha na auditoria

- **WHEN** a gravação da auditoria falha durante uma transição de etapa
- **THEN** nenhuma alteração de ocorrência ou de caso é persistida

### Requirement: Backfill sem ocorrência ativa para caso interrompido

O backfill das ocorrências de casos existentes (migração, carga de demonstração e sincronização de desenvolvimento) SHALL usar uma única regra. Caso `DEVOLVIDO` ou `CANCELADO` NÃO SHALL ficar com ocorrência `PENDENTE` ou `EM_ANDAMENTO`. A ocorrência da etapa em que ele parou SHALL ser gravada como `DISPENSADA`, com observação padronizada.

#### Scenario: Caso devolvido na Macroscopia antes da migração

- **WHEN** o backfill encontra um HP `DEVOLVIDO` com `etapaAtual = "MACROSCOPIA"`
- **THEN** o caso recebe `RECEPCAO` concluída e `MACROSCOPIA` `DISPENSADA`, e não aparece na fila

#### Scenario: Backfill repetido

- **WHEN** o backfill roda duas vezes
- **THEN** nenhuma ocorrência é duplicada
