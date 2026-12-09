## MODIFIED Requirements

### Requirement: Conclusão com validação, laudo e encaminhamento

O sistema SHALL concluir a macroscopia apenas com os campos obrigatórios preenchidos, com a descrição de todas as amostras e com a clivagem de cada amostra registrada: ao menos um cassete com fragmentos informados, ou uma justificativa de amostra sem cassete (material todo em fixador ou insuficiente). A conclusão SHALL gravar o texto consolidado do laudo, com os cassetes de cada amostra, fechar a ocorrência de Macroscopia, abrir a ocorrência pendente de Processamento, atualizar o estado do caso e registrar o evento `MACROSCOPIA_CONCLUIDA` e a auditoria na mesma transação.

#### Scenario: Conclusão completa

- **WHEN** o profissional com `macroscopia:concluir` conclui um registro completo
- **THEN** o caso passa a `etapaAtual = "PROCESSAMENTO"`
- **AND** o texto do laudo fica gravado com o número interno no topo, a descrição de cada amostra e os cassetes de cada uma
- **AND** a linha do tempo mostra a conclusão com responsável e data/hora

#### Scenario: Amostra sem descrição

- **WHEN** o profissional tenta concluir sem descrever a amostra 2
- **THEN** o servidor responde 422 indicando a amostra
- **AND** o caso permanece na Macroscopia

#### Scenario: Amostra sem clivagem

- **WHEN** o profissional tenta concluir com uma amostra sem cassete e sem justificativa, ou com um cassete sem fragmentos
- **THEN** o servidor responde 422 indicando a amostra ou o cassete

#### Scenario: Amostra justificada

- **WHEN** a amostra 2 não tem cassete e está justificada como material todo em fixador
- **THEN** a conclusão é aceita e o texto do laudo mostra “Sem cassete: material todo em fixador.” na amostra 2

#### Scenario: Registro concluído é imutável

- **WHEN** alguém tenta alterar um registro já concluído
- **THEN** o servidor responde 409
