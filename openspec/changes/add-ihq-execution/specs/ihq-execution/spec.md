## ADDED Requirements

### Requirement: Persistência e normalização de exames e rodadas de IHQ
O sistema SHALL persistir o status operacional de `ap_exames_ihq` em coluna própria indexada, bem como catálogos (`ap_anticorpos`, `ap_laboratorios_externos`), rodadas sequenciais (`ap_rodadas_ihq`) e anticorpos por rodada (`ap_rodadas_ihq_anticorpos`) com `disponibilidade_verificada` congelada no momento da seleção e remoção lógica via `removido_em` (sem `DELETE` físico). A migração Alembic SHALL apenas preencher as novas colunas de `ap_exames_ihq` a partir do `payload`, enquanto a normalização dos registros legados de demonstração (`IH-0001/26`, `IH-0002/26` com `HER2` externo e `IH-0003/26` com `Ki-67`) SHALL ocorrer apenas em ambiente de desenvolvimento e testes.

#### Scenario: Normalização idempotente dos registros legados da demo
- **WHEN** a aplicação inicia em desenvolvimento ou testes com `AP_REQUEST_FIXTURE=demo`
- **THEN** `IH-0001/26` (`HP-0005/26`) recebe `observacao_tecnica` a partir de `resultadoTecnico` e Rodada 1 interna `CONCLUIDA` com `CK7`, `CK20` e `CDX2`
- **AND** `IH-0002/26` (`HP-0006/26`) recebe Rodada 1 externa `AGUARDANDO_RESULTADO` com `HER2` (`disponibilidade_verificada = "EXTERNO"`) no laboratório fictício
- **AND** `IH-0003/26` (`HP-0007/26`) recebe Rodada 1 interna `EM_EXECUCAO` com `CD20`, `CD3` e `Ki-67`
- **AND** uma segunda execução não duplica rodadas nem anticorpos

### Requirement: Fila da IHQ e chegada por leitura na bancada
O sistema SHALL disponibilizar a fila de trabalho `/ihq` (`GET /api/ap/ihq/fila`) para perfis com `ihq:registrar`, listando exames IHQ ativos (`status NOT IN ('CANCELADA', 'RETORNADA_MICROSCOPIA', 'RESULTADO_REGISTRADO')`) vinculados a casos não devolvidos nem cancelados, ordenados por urgência e depois pela data de recebimento mais antiga, sinalizando quando o caso de origem ainda não possui blocos disponíveis. A chegada (`POST /api/ap/ihq/chegadas`) SHALL aceitar código interno da IHQ, número do caso de origem, código de item de material ou etiqueta AGHU, ser idempotente para exames já em andamento e preservar `ApCaso.status`.

#### Scenario: Chegada por código interno da IHQ
- **WHEN** o técnico de IHQ lê `IH-0004/26` em status `SOLICITADA`
- **THEN** o exame passa para `EM_EXECUCAO_INTERNA`, abre ocorrência `IHQ` em `ap_casos_etapa` com `codigo_interno_ihq = "IH-0004/26"`, preserva `ApCaso.status`, grava `ETAPA_RECEBIDA` no histórico e audita `IHQ_CHEGADA_REGISTRADA`

#### Scenario: Leitura do caso de origem com duas IHQs ativas
- **WHEN** o técnico lê o número `HP-0007/26` e o caso possui duas IHQs ativas simultâneas
- **THEN** o servidor responde 409 listando os códigos `IH` ativos para desambiguação

#### Scenario: Exame cancelado ou já concluído
- **WHEN** o técnico tenta registrar chegada de uma IHQ `CANCELADA`, `RETORNADA_MICROSCOPIA` ou `RESULTADO_REGISTRADO`
- **THEN** o servidor responde 409

### Requirement: Execução interna por rodadas e conclusão técnica
O sistema SHALL permitir criar e editar rodadas internas sequenciais sob o mesmo código `IH-XXXX/26` validando blocos ativos do caso de origem e anticorpos ativos do catálogo, registrando apenas status e `observacaoTecnica` da reação (sem campo de resultado diagnóstico positivo/negativo para o técnico). A conclusão da rodada SHALL exigir ao menos um anticorpo `EXECUTADO` e nenhum `SOLICITADO`/`PENDENTE`. A conclusão técnica da IHQ (`POST /api/ap/ihq/conclusao`, exigindo `ihq:concluir`) SHALL exigir ao menos uma rodada `CONCLUIDA` e nenhuma rodada aberta, transitar o exame para `RETORNADA_MICROSCOPIA`, fechar apenas a ocorrência `IHQ` daquele exame, preservar `ApCaso.status`, auditar atomicamente e tornar o exame imutável (409) para mutações diretas.

#### Scenario: Múltiplas rodadas internas sob o mesmo código
- **WHEN** o técnico conclui a Rodada 1 e cria a Rodada 2 no mesmo `IH-0003/26`
- **THEN** ambas as rodadas compartilham o código `IH-0003/26`, a Rodada 1 permanece somente leitura (409 se editada) e a Rodada 2 inicia em `EM_EXECUCAO`

#### Scenario: Tentativa de conclusão com rodada aberta ou sem rodada concluída
- **WHEN** o técnico tenta concluir a IHQ sem nenhuma rodada `CONCLUIDA` ou com uma rodada ainda `EM_EXECUCAO`
- **THEN** o servidor responde 422 indicando as pendências e mantém o exame inalterado

#### Scenario: Conclusão técnica preserva independência do HP e reverte em falha de auditoria
- **WHEN** o técnico conclui uma IHQ com todas as rodadas concluídas
- **THEN** a IHQ passa a `RETORNADA_MICROSCOPIA`, a ocorrência `IHQ` vinculada é fechada, o caso HP permanece em sua etapa/status atual sem sair da fila da Microscopia e o histórico + `audit_logs` são gravados na mesma transação
- **AND** se a auditoria falhar, toda a operação é revertida sem alterar o exame nem a ocorrência
