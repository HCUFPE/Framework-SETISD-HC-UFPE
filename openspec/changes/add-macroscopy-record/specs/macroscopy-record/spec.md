## ADDED Requirements

### Requirement: Rascunho do registro de macroscopia

O sistema SHALL permitir salvar e retomar o registro de macroscopia como rascunho, sem exigir completude, para o caso cuja ocorrência de Macroscopia está em andamento.

#### Scenario: Salvar rascunho incompleto

- **WHEN** o profissional salva o registro apenas com o tipo de material
- **THEN** o sistema grava o rascunho e devolve a nova versão

### Requirement: Descrição macroscópica por amostra

O registro SHALL conter uma descrição macroscópica para cada amostra recebida no caso, indexada pelo código do item de material da amostra e exibida ao lado do número e da descrição do material vindos do AGHU. Uma descrição para item que não é amostra do caso SHALL ser recusada com 422.

#### Scenario: Caso com três amostras

- **WHEN** o profissional abre o registro de um caso com três amostras
- **THEN** a tela mostra três blocos de descrição, cada um com o número e a descrição do material da amostra

### Requirement: Controle de concorrência otimista

Cada gravação SHALL informar a versão lida. O sistema SHALL recusar com 409 uma gravação feita sobre uma versão desatualizada, informando quem gravou por último, e a tela SHALL oferecer recarregar o estado atual.

#### Scenario: Dois usuários editam o mesmo registro

- **WHEN** um usuário grava com uma versão anterior à última gravada
- **THEN** o servidor responde 409 indicando quem gravou a versão atual
- **AND** nenhuma informação gravada pelo outro usuário é perdida

### Requirement: Conclusão com validação, laudo e encaminhamento

O sistema SHALL concluir a macroscopia apenas com os campos obrigatórios preenchidos e com a descrição de todas as amostras. A conclusão SHALL gravar o texto consolidado do laudo, fechar a ocorrência de Macroscopia, abrir a ocorrência pendente de Processamento, atualizar o estado do caso e registrar o evento `MACROSCOPIA_CONCLUIDA` e a auditoria na mesma transação.

#### Scenario: Conclusão completa

- **WHEN** o profissional com `macroscopia:concluir` conclui um registro completo
- **THEN** o caso passa a `etapaAtual = "PROCESSAMENTO"`
- **AND** o texto do laudo fica gravado com o número interno no topo e a descrição de cada amostra
- **AND** a linha do tempo mostra a conclusão com responsável e data/hora

#### Scenario: Amostra sem descrição

- **WHEN** o profissional tenta concluir sem descrever a amostra 2
- **THEN** o servidor responde 422 indicando a amostra
- **AND** o caso permanece na Macroscopia

#### Scenario: Registro concluído é imutável

- **WHEN** alguém tenta alterar um registro já concluído
- **THEN** o servidor responde 409

### Requirement: Cópia e impressão do laudo

O sistema SHALL guardar o laudo da macroscopia como registro do caso, sem exigir que ele seja transcrito no AGHU, e SHALL permitir copiar o texto consolidado e imprimi-lo em PDF (HC5 RF016). O sistema SHALL NOT gravar nada no AGHU (HC5 RNF003).

#### Scenario: Copiar o texto do laudo

- **WHEN** o profissional aciona “Copiar texto” em um registro concluído
- **THEN** o texto consolidado vai para a área de transferência
