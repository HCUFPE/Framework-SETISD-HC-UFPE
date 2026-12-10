## ADDED Requirements

### Requirement: Vínculo opcional de ocorrência a exame de IHQ
A tabela `ap_casos_etapa` SHALL possuir a coluna opcional `codigo_interno_ihq` para identificar a ocorrência `IHQ` de cada exame. A coluna `observacao` SHALL permanecer exclusiva para os códigos padronizados de retorno.

#### Scenario: Duas IHQs simultâneas no mesmo caso
- **WHEN** duas IHQs ativas do mesmo caso são assumidas na bancada
- **THEN** cada uma gera sua própria ocorrência `IHQ` com o respectivo `codigo_interno_ihq`
- **AND** uma ocorrência pode ser consultada e encerrada sem afetar a outra

#### Scenario: Cancelamento da IHQ
- **WHEN** uma IHQ com ocorrência ativa é cancelada
- **THEN** a ocorrência vinculada é encerrada como `DISPENSADA` com a observação `EXAME_CANCELADO` e o motivo
