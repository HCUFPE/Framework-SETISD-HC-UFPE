## ADDED Requirements

### Requirement: Fila e chegada no Processamento

O sistema SHALL disponibilizar aos perfis com `processamento:registrar` a fila dos casos HP cuja etapa ativa é `PROCESSAMENTO`, com as urgências no topo e, em seguida, os de data de solicitação mais antiga, e SHALL registrar a chegada com responsável e data/hora. A leitura SHALL aceitar o número interno, o código de cassete ou lâmina e a etiqueta AGHU.

#### Scenario: Caso concluído na Macroscopia

- **WHEN** a Macroscopia conclui um caso HP
- **THEN** o caso aparece na fila do Processamento como aguardando chegada

#### Scenario: Leitura do cassete

- **WHEN** o técnico lê o código `HP-0009/26-C1`
- **THEN** o caso `HP-0009/26` é assumido no Processamento e a linha do tempo mostra “Recebido no Processamento”

#### Scenario: Exame ainda não atendido

- **WHEN** o técnico tenta assumir um caso CG que está no Processamento
- **THEN** o servidor responde 409

### Requirement: Lâminas por cassete

O sistema SHALL sugerir, para cada cassete do caso ainda sem lâmina, uma lâmina H&E e uma lâmina por coloração especial indicada na macro, e SHALL permitir acrescentar ou remover lâminas antes da conclusão. Cada lâmina SHALL ser um item de material do tipo `LAMINA`, filho do cassete, com a coloração em código. A remoção SHALL ser lógica, e o código e a sequência da lâmina NÃO SHALL ser reaproveitados.

#### Scenario: Cassete com coloração especial

- **WHEN** o técnico gera as lâminas sugeridas de um caso cujo cassete `B` tem Giemsa
- **THEN** o sistema cria `B.1` (H&E) e `B.2` (Giemsa)

#### Scenario: Sugestão repetida

- **WHEN** o técnico gera as lâminas sugeridas de novo
- **THEN** nenhuma lâmina é criada

#### Scenario: Gravação simultânea de lâmina

- **WHEN** duas gravações simultâneas calculam o mesmo código de lâmina
- **THEN** a segunda é refeita com o código seguinte, sem erro para o técnico

#### Scenario: Caso com lâminas legadas

- **WHEN** alguém abre a bancada de um caso cujas lâminas foram gravadas antes do padrão `-L<n>`
- **THEN** a bancada exibe as lâminas, em modo de leitura, sem erro

### Requirement: Conclusão com encaminhamento à Microscopia

A conclusão SHALL exigir ao menos uma lâmina por cassete, fechar a ocorrência de Processamento, abrir a ocorrência pendente de Microscopia, atualizar o caso para `EM_MICROSCOPIA`, gravar o registro da etapa e registrar o evento e a auditoria na mesma transação. Depois da conclusão, as lâminas SHALL ficar imutáveis.

#### Scenario: Conclusão completa

- **WHEN** o técnico conclui o Processamento de um caso com lâminas em todos os cassetes
- **THEN** o caso passa a `etapaAtual = "MICROSCOPIA"` e `status = "EM_MICROSCOPIA"`
- **AND** a aba Processamento do detalhe mostra as lâminas de cada cassete, o responsável e a data/hora

#### Scenario: Cassete sem lâmina

- **WHEN** o técnico tenta concluir com um cassete sem lâmina
- **THEN** o servidor responde 422 indicando o cassete

#### Scenario: Falha na auditoria

- **WHEN** a gravação da auditoria falha na conclusão
- **THEN** o caso continua no Processamento, com a ocorrência em andamento
