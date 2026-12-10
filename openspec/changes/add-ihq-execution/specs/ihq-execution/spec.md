## ADDED Requirements

### Requirement: Persistência de exames e rodadas de IHQ
O sistema SHALL persistir o status de `ap_exames_ihq` em coluna própria indexada, os catálogos (`ap_anticorpos`, `ap_laboratorios_externos`), as rodadas (`ap_rodadas_ihq`) e os anticorpos por rodada (`ap_rodadas_ihq_anticorpos`). A disponibilidade de cada anticorpo SHALL ser congelada na seleção, e a remoção SHALL ser lógica (`removido_em`).

#### Scenario: Remoção de anticorpo da rodada
- **WHEN** o técnico remove um anticorpo de uma rodada em execução
- **THEN** o registro permanece na tabela com `removido_em` preenchido

### Requirement: Migração sem dados fictícios
A migração Alembic SHALL apenas criar a estrutura e copiar para as novas colunas de `ap_exames_ihq` os valores já presentes no `payload`. Catálogos e rodadas de demonstração SHALL NOT ser criados pela migração.

#### Scenario: Migração em banco existente
- **WHEN** a migração é aplicada a um banco com exames IHQ
- **THEN** `status`, `concluida_tecnicamente_em` e `observacao_tecnica` são preenchidos a partir do `payload`
- **AND** nenhuma rodada, anticorpo ou laboratório é inserido

### Requirement: Normalização dos registros legados da demonstração
Em desenvolvimento e testes, a inicialização SHALL normalizar de forma idempotente os exames `IH-0001/26`, `IH-0002/26` e `IH-0003/26` da carga demo. Casos HP legados em `EM_IHQ` ou `IHQ_AGUARDANDO_EXTERNO` SHALL passar a `EM_MICROSCOPIA` com ocorrência `MICROSCOPIA`, mantendo aberta a ocorrência `IHQ`.

#### Scenario: Rodadas criadas para a carga demo
- **WHEN** a aplicação inicia em desenvolvimento com a carga demo
- **THEN** `IH-0001/26` recebe Rodada 1 interna `CONCLUIDA` com `CK7`, `CK20` e `CDX2`
- **AND** `IH-0002/26` recebe Rodada 1 externa `AGUARDANDO_RESULTADO` com `HER2`
- **AND** `IH-0003/26` recebe Rodada 1 interna `EM_EXECUCAO` com `CD20`, `CD3` e `Ki-67`

#### Scenario: HP legado liberado para a Microscopia
- **WHEN** a carga demo contém `HP-0006/26` em `IHQ_AGUARDANDO_EXTERNO` e `HP-0007/26` em `EM_IHQ`
- **THEN** ambos passam a `EM_MICROSCOPIA` e entram na fila da Microscopia
- **AND** a ocorrência `IHQ` de cada exame continua aberta em paralelo

#### Scenario: Segunda execução
- **WHEN** a normalização é executada novamente
- **THEN** nenhuma rodada, anticorpo, ocorrência ou status é alterado

### Requirement: Fila da IHQ
O sistema SHALL disponibilizar a fila `/ihq` (`GET /api/ap/ihq/fila`) a perfis com `ihq:registrar`, listando exames IHQ ativos de casos não devolvidos nem cancelados. A ordenação SHALL ser por urgência e depois pelo recebimento mais antigo.

#### Scenario: Exames encerrados fora da fila
- **WHEN** um exame está `CANCELADA`, `RETORNADA_MICROSCOPIA` ou `RESULTADO_REGISTRADO`
- **THEN** ele não aparece na fila

#### Scenario: Caso de origem sem blocos
- **WHEN** o caso de origem ainda não possui bloco ativo
- **THEN** a linha exibe o selo "Aguardando blocos do HP"

### Requirement: Chegada por leitura na bancada
A chegada (`POST /api/ap/ihq/chegadas`) SHALL aceitar o código da IHQ, o número do caso de origem, o código de um item de material ou a etiqueta AGHU. A chegada SHALL ser idempotente para exames em andamento e SHALL preservar `ApCaso.status`.

#### Scenario: Chegada por código interno da IHQ
- **WHEN** o técnico lê `IH-0004/26` em `SOLICITADA` e o caso de origem possui bloco ativo
- **THEN** o exame passa a `EM_EXECUCAO_INTERNA` e abre ocorrência `IHQ` com `codigo_interno_ihq = "IH-0004/26"`
- **AND** `ApCaso.status` é preservado, o histórico recebe `ETAPA_RECEBIDA` e a auditoria `IHQ_CHEGADA_REGISTRADA`

#### Scenario: Caso de origem sem blocos
- **WHEN** o técnico registra a chegada de uma IHQ `SOLICITADA` cujo caso não possui bloco ativo
- **THEN** o servidor responde 409 informando que o exame está aguardando blocos do HP

#### Scenario: Leitura do caso de origem com duas IHQs ativas
- **WHEN** o técnico lê o número do caso e o caso possui duas IHQs ativas
- **THEN** o servidor responde 409 listando os códigos `IH` para desambiguação

#### Scenario: Exame cancelado ou já concluído
- **WHEN** o técnico lê uma IHQ `CANCELADA`, `RETORNADA_MICROSCOPIA` ou `RESULTADO_REGISTRADO`
- **THEN** o servidor responde 409

### Requirement: Rodadas internas sequenciais
O sistema SHALL permitir criar e editar rodadas internas sob o mesmo código `IH-XXXX/26`, validando blocos ativos do caso e anticorpos ativos do catálogo. Uma nova rodada SHALL exigir que nenhuma outra esteja aberta. A bancada SHALL registrar apenas status e observação técnica da reação, sem resultado diagnóstico.

#### Scenario: Múltiplas rodadas sob o mesmo código
- **WHEN** o técnico conclui a Rodada 1 e cria a Rodada 2 em `IH-0003/26`
- **THEN** ambas compartilham o código, a Rodada 1 fica somente leitura (409 se editada) e a Rodada 2 inicia em `EM_EXECUCAO`

#### Scenario: Nova rodada com rodada aberta
- **WHEN** o técnico tenta criar uma rodada enquanto outra está aberta
- **THEN** o servidor responde 422 indicando a rodada a concluir

### Requirement: Conclusão da rodada
A conclusão da rodada SHALL exigir ao menos um anticorpo `EXECUTADO` e nenhum `SOLICITADO` ou `PENDENTE`.

#### Scenario: Rodada com anticorpo pendente
- **WHEN** o técnico tenta concluir uma rodada com anticorpo `SOLICITADO`
- **THEN** o servidor responde 422 listando os anticorpos pendentes

### Requirement: Conclusão técnica da IHQ
A conclusão técnica (`POST /api/ap/ihq/conclusao`, `ihq:concluir`) SHALL exigir ao menos uma rodada `CONCLUIDA` e nenhuma aberta. SHALL levar o exame a `RETORNADA_MICROSCOPIA`, fechar só a ocorrência `IHQ` do exame, preservar `ApCaso.status` e auditar atomicamente. Depois, mutações diretas SHALL responder 409.

#### Scenario: Conclusão com pendências
- **WHEN** o técnico tenta concluir sem rodada `CONCLUIDA` ou com rodada `EM_EXECUCAO`
- **THEN** o servidor responde 422 e mantém o exame inalterado

#### Scenario: Conclusão preserva o HP
- **WHEN** o técnico conclui uma IHQ com todas as rodadas concluídas
- **THEN** a IHQ passa a `RETORNADA_MICROSCOPIA` e a ocorrência `IHQ` vinculada é fechada
- **AND** o caso HP permanece na fila da Microscopia com o mesmo status

#### Scenario: Falha de auditoria
- **WHEN** a gravação da auditoria falha durante a conclusão
- **THEN** toda a operação é revertida

### Requirement: Cancelamento da IHQ encerra a execução
O cancelamento de uma IHQ (`POST /api/ap/ihqs/cancelamento`, `casos:cancelar`) SHALL, na mesma transação, mover as rodadas abertas para `CANCELADA`, dispensar a ocorrência `IHQ` vinculada e auditar esses efeitos, sem alterar o caso de origem.

#### Scenario: Cancelamento de IHQ em execução
- **WHEN** a Coordenação cancela uma IHQ `EM_EXECUCAO_INTERNA` com rodada `EM_EXECUCAO`
- **THEN** a rodada passa a `CANCELADA` e a ocorrência `IHQ` passa a `DISPENSADA`
- **AND** a auditoria `EXAME_IHQ_CANCELADO` registra as rodadas e a ocorrência anteriores e novas
