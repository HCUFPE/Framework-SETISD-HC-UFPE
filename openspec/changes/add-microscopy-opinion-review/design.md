## Context

Os casos HP chegam à Microscopia pelo Processamento, com uma ocorrência `MICROSCOPIA` PENDENTE em `ap_casos_etapa`. O modelo `registro_diagnostico` (`ApRegistroDiagnostico`) já é versionado e usado no laudo da macro. Ele não tem campos de revisão. O Painel da Coordenação conta como concluído o caso em `LAUDO_CONCLUIDO` (ou depois disso) cuja ocorrência `APROVACAO` foi concluída na janela.

## Goals / Non-Goals

**Goals:** rascunho, envio, devolução, reenvio e aprovação do parecer, com transições validadas no servidor, versões preservadas, auditoria e conclusão do caso no contrato do Painel.

**Non-Goals:** frontend, laudo final separado da aprovação, documento de laudo, complementos (D-004), recebimento na etapa (D-005), escrita no AGHU (D-006) e a fila do residente filtrada pelo autor da versão devolvida.

## Decisions

- **Mesmo modelo, novo tipo:** o parecer fica em `ap_registros_diagnostico` com `tipo = PARECER_PRELIMINAR`. Os status são `RASCUNHO`, `EM_REVISAO`, `DEVOLVIDO`, `APROVADO` e `SUBSTITUIDO`. Só o rascunho é editável; uma versão enviada só muda de status. `DEVOLVIDO` é status do parecer e nunca do caso: o caso volta a `EM_MICROSCOPIA` (D-003).
- **Colunas novas:** `revisado_por` (JSON `{login, nome}`), `revisado_em` e `motivo_devolucao`. O `motivo_correcao` existente continua sendo do autor da correção, como no laudo da macro.
- **Versões:** depois de uma devolução, o próximo rascunho é uma nova linha (versão + 1, `versao_anterior_id` = devolvida). No envio dessa versão, a devolvida passa a `SUBSTITUIDO`. A unicidade `(caso, tipo, versão)` barra criações concorrentes (409).
- **Início da etapa sem recebimento (D-005):** `concluir_ocorrencia` só aceita EM_ANDAMENTO. O primeiro rascunho inicia a ocorrência MICROSCOPIA. No envio, na devolução e na aprovação, a ocorrência ainda PENDENTE é iniciada e concluída no mesmo instante.
- **Devolução conclui APROVACAO** e abre nova ocorrência `MICROSCOPIA` com a observação "Parecer devolvido para ajustes". Assim, o tempo da nova passagem pela Microscopia conta a partir da devolução.
- **Aprovação conclui o caso (D-008):**
  - conclui `APROVACAO`;
  - abre a etapa seguinte com `proxima_etapa` (ARQUIVO);
  - define `status = LAUDO_CONCLUIDO` de forma explícita (`STATUS_CASO_POR_ETAPA["ARQUIVO"]` daria `EM_ARQUIVAMENTO`);
  - grava o evento "Laudo concluído".
- **Concorrência e atomicidade:** as mudanças de status do parecer e da ocorrência são UPDATEs condicionais; quem perde a corrida recebe 409 antes de qualquer outra escrita. O `IntegrityError` vira 409 no router. A auditoria é gravada por último e é ela que confirma a transação: falha de persistência ou de auditoria não deixa o caso avançar.
- **Rotas:** o número interno tem barra e vai em query (GET) ou no corpo. As ações usam substantivos, como no resto da API:
  - `PUT /parecer` (rascunho);
  - `POST /parecer/envio`, `/parecer/devolucao` e `/parecer/aprovacao`;
  - `GET /aprovacao/fila`.

  O GET do parecer usa a permissão `microscopia:consultar`.
- **Fila de aprovação:** reaproveita a projeção e a ordenação da fila da Microscopia (`MicroscopyController`), trocando só o critério (`AGUARDANDO_APROVACAO`, etapa `APROVACAO`).

## Risks / Trade-offs

- **Bancos criados por `create_all`** não ganham colunas novas. O `data/app.db` local precisa da migração Alembic. Se nunca foi marcado (sem `alembic_version`), precisa antes de `alembic stamp b3f1d7e9a240`.
- **Fila sem filtro por autor:** todos os residentes veem o caso devolvido, como na D-007.
- **D-008 é provisória:** a conclusão separada do laudo (frente de Laudo) pode mudar o momento em que o caso chega a `LAUDO_CONCLUIDO`.
