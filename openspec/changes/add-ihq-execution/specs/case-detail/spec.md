## MODIFIED Requirements

### Requirement: Fluxo de etapas por tipo
O sistema SHALL adotar as seguintes etapas por tipo de exame:
- HP: Recepção, Macroscopia, Processamento técnico, Microscopia, Aprovação e Arquivo;
- CG: Recepção, Processamento técnico, Microscopia, Aprovação e Arquivo;
- CCV: Recepção, Processamento técnico, Triagem citotécnica, Microscopia, Aprovação e Arquivo;
- CO: Recepção, Congelação, Microscopia, Aprovação e Arquivo.

#### Scenario: Fluxo de um caso CCV
- **WHEN** o usuário abre um caso CCV
- **THEN** o indicador lista Recepção, Processamento técnico, Triagem citotécnica, Microscopia, Aprovação e Arquivo

#### Scenario: Caso com IHQ vinculada
- **WHEN** o caso tem uma IHQ vinculada
- **THEN** a sequência linear do indicador não inclui a etapa IHQ, exibida em paralelo

### Requirement: Abas das etapas posteriores
As abas Macroscopia, Processamento, IHQ, Microscopia, Laudo e Arquivo SHALL exibir, somente para leitura, os registros existentes do caso, com responsável e data e hora de cada um. A aba IHQ SHALL listar as IHQ vinculadas, com código, situação e solicitação do AGHU, além da observação técnica e do resumo das rodadas de cada exame.

#### Scenario: IHQ vinculada pela recepção
- **WHEN** uma IHQ foi vinculada ao caso na recepção
- **THEN** a aba IHQ lista o código da IHQ, a situação "Solicitada", o nº da solicitação AGHU e a data de recebimento

#### Scenario: IHQ com rodadas registradas
- **WHEN** o usuário abre a aba IHQ de um caso cujo exame possui rodadas
- **THEN** cada rodada aparece com número, via, blocos, anticorpos, situação e datas
- **AND** a observação técnica aparece, com leitura de `resultadoTecnico` para registros legados

## ADDED Requirements

### Requirement: IHQ em paralelo no indicador do fluxo
O indicador do fluxo SHALL exibir cada IHQ vinculada fora da sequência linear, com o código e a situação lida de `ap_exames_ihq.status`, nunca derivada do status do caso.

#### Scenario: IHQ em execução com HP na Microscopia
- **WHEN** o caso está em Microscopia e a IHQ está `EM_EXECUCAO_INTERNA`
- **THEN** Microscopia aparece como etapa atual e a IHQ aparece em paralelo como "Em execução interna"

#### Scenario: IHQ cancelada
- **WHEN** a IHQ vinculada ao caso foi cancelada
- **THEN** o indicador a exibe como "Cancelada", nunca como concluída
