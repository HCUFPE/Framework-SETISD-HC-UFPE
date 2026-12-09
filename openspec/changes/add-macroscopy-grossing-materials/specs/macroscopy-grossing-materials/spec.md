## ADDED Requirements

### Requirement: Cassetes como itens-filhos da amostra

O sistema SHALL registrar cada cassete da clivagem como item de material do tipo `BLOCO`, filho do item da amostra de origem e do mesmo caso. Cada cassete SHALL ter código interno opaco e único, rótulo único no caso, quantidade de fragmentos e descrição. Sem rótulo informado, o sistema SHALL sugerir a letra seguinte à maior já usada no caso.

#### Scenario: Clivagem de duas amostras

- **WHEN** o profissional registra 2 cassetes na amostra 1 e 1 cassete na amostra 2, aceitando os rótulos sugeridos
- **THEN** a árvore do caso mostra `A` e `B` sob a amostra 1 e `C` sob a amostra 2

#### Scenario: Subdivisão de cassete

- **WHEN** o profissional renomeia o cassete `B` para `B1` e acrescenta `B2` e `B3`
- **THEN** a árvore mostra `B1`, `B2` e `B3` sob a mesma amostra

#### Scenario: Código depois de remoção

- **WHEN** o caso tem os cassetes `C1` e `C3`, e o `C2` foi removido
- **THEN** o próximo cassete recebe o código `<número>-C4`

#### Scenario: Gravação simultânea

- **WHEN** duas criações simultâneas calculam o mesmo código
- **THEN** a segunda é refeita com o código seguinte e o profissional não vê erro

#### Scenario: Rótulo repetido ou de outra amostra

- **WHEN** o profissional usa um rótulo que já existe no caso, ou uma letra que já pertence a outra amostra
- **THEN** o servidor responde 422 e não grava o cassete

### Requirement: Contagem de fragmentos

A quantidade de fragmentos de um cassete SHALL ser um número de 1 a 10 ou a marcação “Vários”, que significa mais de 10, e nunca as duas ao mesmo tempo.

#### Scenario: Muitos fragmentos

- **WHEN** o profissional marca “Vários” em um cassete
- **THEN** o registro e o texto do laudo mostram “Vários” para esse cassete, sem número

### Requirement: Colorações especiais por cassete

O sistema SHALL permitir indicar, para cada cassete, zero ou mais colorações especiais do catálogo, gravadas pelo código. A H&E SHALL ser considerada implícita e NÃO SHALL ser registrada. Um código fora do catálogo SHALL ser recusado com 422.

#### Scenario: Coloração especial

- **WHEN** o profissional marca Giemsa no cassete `A`
- **THEN** o cassete `A` passa a ter `GIEMSA` entre as colorações especiais, que o Processamento lê para gerar uma lâmina extra

### Requirement: Atalho um cassete por amostra

O sistema SHALL oferecer a criação, de uma vez, de um cassete para cada amostra do caso que ainda não tenha cassete, com rótulos em sequência e a descrição do material da amostra. Repetir o atalho NÃO SHALL criar novos cassetes.

#### Scenario: Biópsia com dois frascos

- **WHEN** o profissional usa o atalho em um caso com duas amostras sem cassete
- **THEN** a amostra 1 recebe o cassete `A` e a amostra 2 recebe o cassete `B`

### Requirement: Cassetes imutáveis após a conclusão

Enquanto a ocorrência de Macroscopia estiver em andamento, a remoção de um cassete SHALL ser lógica, sem exclusão física. Depois da conclusão, o sistema SHALL recusar com 409 a criação, a alteração ou a remoção de cassetes dessa ocorrência.

#### Scenario: Remoção antes da conclusão

- **WHEN** o profissional remove o cassete `A` com a macroscopia em andamento
- **THEN** o cassete sai da árvore, o item continua gravado com a data da remoção e o código não é reaproveitado

#### Scenario: Remoção após a conclusão

- **WHEN** alguém tenta remover um cassete de uma macroscopia concluída
- **THEN** o servidor responde 409 e o item permanece
