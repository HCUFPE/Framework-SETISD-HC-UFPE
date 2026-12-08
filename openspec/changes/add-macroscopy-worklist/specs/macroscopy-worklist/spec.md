## ADDED Requirements

### Requirement: Fila de trabalho da Macroscopia

O sistema SHALL disponibilizar aos perfis com `macroscopia:registrar` a lista dos casos cuja etapa ativa é `MACROSCOPIA`, com as urgências no topo e, em seguida, os casos de data de solicitação mais antiga. Casos `DEVOLVIDO` ou `CANCELADO` SHALL NOT aparecer na fila.

#### Scenario: Caso urgente

- **WHEN** a fila contém um caso urgente solicitado depois de casos de rotina
- **THEN** o caso urgente aparece antes dos casos de rotina

#### Scenario: Desempate pela data de solicitação

- **WHEN** dois casos de rotina estão na fila
- **THEN** aparece primeiro o de data de solicitação mais antiga, mesmo que tenha entrado depois no sistema

#### Scenario: Perfil sem permissão

- **WHEN** um usuário sem `macroscopia:registrar` chama a fila diretamente
- **THEN** o servidor responde 403

### Requirement: Registro de chegada na bancada

O sistema SHALL permitir assumir um caso pendente na Macroscopia por leitura do código interno, por leitura da etiqueta AGHU ou por seleção na fila. A operação SHALL registrar o responsável autenticado e a data/hora, mudar a ocorrência para `EM_ANDAMENTO` e o status do caso para `EM_MACROSCOPIA`, e registrar o evento `ETAPA_RECEBIDA` no histórico e na auditoria.

#### Scenario: Chegada de caso pendente

- **WHEN** o profissional lê o código interno de um caso `PENDENTE` na Macroscopia
- **THEN** a ocorrência passa a `EM_ANDAMENTO` com o responsável e a data/hora
- **AND** a linha do tempo do caso mostra a chegada na Macroscopia

#### Scenario: Chegada pela etiqueta AGHU

- **WHEN** o profissional bipa a etiqueta AGHU de uma amostra cujo caso está `PENDENTE` na Macroscopia
- **THEN** o sistema localiza o caso pelo número da solicitação e registra a chegada

#### Scenario: Caso devolvido

- **WHEN** o profissional tenta registrar a chegada de um caso `DEVOLVIDO`
- **THEN** o servidor responde 409 e não altera o caso

#### Scenario: Chegada repetida

- **WHEN** o mesmo usuário registra novamente a chegada de um caso já em andamento
- **THEN** o sistema devolve o estado atual sem criar evento duplicado
