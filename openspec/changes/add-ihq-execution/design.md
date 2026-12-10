## Context

Na `master` atual (após PR #10 e PR #11):
- `ap_exames_ihq` já existe (`src/models/ap_reception.py`), com `codigo_interno`, `caso_numero`, `solicitacao_id` e `payload` JSON;
- `ap_itens_material` guarda `tipoItem`, `origem` e remoção lógica dentro do `payload` JSON;
- `ap_casos_etapa` rastreia ocorrências por caso/etapa e usa `observacao` no formato `CODIGO: texto` (`caso_etapa_helper.RETORNOS`);
- o fluxo HP (`fluxo_helper.FLUXO_POR_TIPO["HP"]`) segue Recepção → Macroscopia → Processamento → Microscopia → Aprovação → Arquivo, sem IHQ, e `MicroscopyController` lista casos HP em `EM_MICROSCOPIA` na etapa `MICROSCOPIA`;
- `compose.yaml` já monta `./data:/app/data`.

## Goals / Non-Goals

**Goals:**
- Entregar a fundação persistente de IHQ e o módulo genérico de documentos (`/api/ap/documentos`).
- Disponibilizar fila, chegada por leitura, execução interna por rodadas e conclusão técnica da IHQ sem quebrar a independência do HP.
- Normalizar de forma idempotente os 3 exames IHQ legados da carga demo em dev/test (`IH-0001/26`, `IH-0002/26` e `IH-0003/26`).

**Non-Goals:**
- Envio externo/upload de PDF (`add-ihq-external-lab`), CRUD de catálogos (`add-ihq-catalogs-management`), laudo médico da IHQ (`add-ihq-report`), ampliação pela Microscopia (`add-ihq-microscopy-request`), não conformidade na bancada (`add-ihq-nonconformity`) e IHQ sem HP (`add-direct-external-ihq`).
- Geração de itens `LAMINA` em `ap_itens_material` por rodada nesta etapa (se adotada após `PT-0010`, deverá obrigatoriamente usar `item_material_helper.proximo_codigo` com maior sufixo `{caso}-L{n}` e `EtapaSetorController._com_codigo_unico`).

## Decisions

1. **Unidade de trabalho por exame (`IH-XXXX/26`), não por caso.** Um mesmo caso pode ter mais de uma IHQ; a fila lista linhas de `ap_exames_ihq` e todas as URLs da API recebem o código com barra (`IH-0003/26`, `HP-0007/26`) em query string ou corpo JSON, nunca no path.
2. **Regra provisória de independência do HP.** Assumir, executar ou concluir uma IHQ **não altera** `ApCaso.status` nem `etapaAtual`. O HP continua livre na fila da Microscopia conforme 18/11 (“se ele quiser liberar, ele libera”), sujeito à confirmação da pergunta 3 ao SAP (`docs/desenvolvimento/ihq/DECISOES.md`).
3. **Vínculo de ocorrências `IHQ` pela coluna `ap_casos_etapa.codigo_interno_ihq`.** Em vez de sobrecarregar `observacao` (que já carrega os códigos `RETORNOS` lidos por `ler_retorno`), adiciona-se a coluna nullable `codigo_interno_ihq` em `ap_casos_etapa`. Isso elimina ambiguidade quando um caso possui duas IHQs simultâneas e mantém compatibilidade total com `AMPLIACAO_IHQ` e `IHQ_INTERROMPIDA` futuros.
4. **Leitura de `ap_itens_material` via `payload` em consulta em lote.** Como `tipoItem` e `origem` ficam no `payload` JSON de `ap_itens_material`, `IhqSqliteProvider` busca itens de todos os casos listados numa única query (`WHERE caso_numero IN (...)`) e filtra `BLOCO`/`CELL_BLOCK` ativos em Python (sem N+1 e sem alterar a tabela da Recepção/Macroscopia/Processamento nesta rodada). `CELL_BLOCK` é previsto no filtro, sabendo que CG/CCV ainda não geram itens.
5. **Máquina de estados e regra de precedência (`src/helpers/ihq_helper.py`):**
   - **Estados de `ap_exames_ihq.status`:** `SOLICITADA`, `EM_EXECUCAO_INTERNA`, `AGUARDANDO_EXTERNO`, `RESULTADO_RECEBIDO`, `RETORNADA_MICROSCOPIA`, `RESULTADO_REGISTRADO`, `CANCELADA`.
   - **Estados de `ap_rodadas_ihq.status`:** `PLANEJADA`, `EM_EXECUCAO`, `AGUARDANDO_RESULTADO`, `CONCLUIDA`, `CANCELADA`.
   - **Regra de precedência (`derivar_status_exame`):**
     1. Se exame já está em `CANCELADA`, `RETORNADA_MICROSCOPIA` ou `RESULTADO_REGISTRADO` → preserva (única reabertura futura será por ampliação em `add-ihq-microscopy-request`, voltando a `SOLICITADA` com nova rodada `PLANEJADA`);
     2. Se existe rodada externa em `AGUARDANDO_RESULTADO` → `AGUARDANDO_EXTERNO`;
     3. Senão, se existe rodada em `EM_EXECUCAO`, ou rodada `PLANEJADA` com ocorrência `IHQ` ativa em `EM_ANDAMENTO` (chegada já registrada) → `EM_EXECUCAO_INTERNA`;
     4. Senão, se existe rodada `PLANEJADA` sem chegada registrada (ou nenhuma rodada e exame ainda não assumido) → `SOLICITADA`;
     5. Senão, se existe rodada externa `CONCLUIDA` com documento recebido e etapa técnica ainda não concluída → `RESULTADO_RECEBIDO`;
     6. Caso contrário (exame assumido sem rodada aberta) → `EM_EXECUCAO_INTERNA`.
   - **Imutabilidade:** após `RETORNADA_MICROSCOPIA`, `RESULTADO_REGISTRADO` ou `CANCELADA`, qualquer mutação na bancada responde `409`.
6. **Separação técnica × médica.** A bancada de IHQ registra apenas status e `observacao_tecnica` da reação (ex.: controle adequado, tecido escasso). Resultado positivo/negativo por marcador e conclusão diagnóstica pertencem exclusivamente ao laudo médico (`add-ihq-report`, IHQ-0010).
7. **Módulo genérico de documentos (`/api/ap/documentos`).** `ap_documentos` já nasce desacoplado do módulo IHQ com `solicitacao_complementar_id`, `rodada_ihq_id` e `caso_etapa_id` opcionais e proteção por `documentos:consultar`, permitindo reuso em futuros fluxos (PDF externo da IHQ, relatórios de etapas externas e laudos).
8. **Desvios documentados em relação a `04-modelo-dados.md`:**
   - chaves estrangeiras por chaves naturais já adotadas no projeto (`ap_exames_ihq.codigo_interno`, `ap_casos.numero_interno`) e responsáveis em JSON `{"login", "nome"}`;
   - `ap_exames_ihq.solicitacao_complementar_id` opcional (a IHQ nasce hoje na Recepção vinculada à solicitação AGHU);
   - inclusão de `CANCELADA` no domínio de `exame_ihq.status` e `rodada_ihq.status`;
   - `blocos_selecionados` (JSON) em `ap_rodadas_ihq` (respaldado pela coluna `BLOCOS` da planilha HC2);
   - `removido_em` em `ap_rodadas_ihq_anticorpos` e `ap_documentos` (soft delete conforme `06-arquitetura.md`);
   - `disponivel_internamente_padrao` em `ap_anticorpos` usado estritamente como sugestão inicial, congelando-se a decisão em `disponibilidade_verificada` (§3.6, regra 6);
   - `ap_casos_etapa.codigo_interno_ihq` para múltiplos exames IHQ por caso.
9. **Separação migração Alembic × startup dev/test (IHQ-0011):**
   - A migração Alembic (`down_revision = "b3f1d7e9a240"`) nunca insere dados fictícios; apenas cria estrutura e copia `status`, `concluidaTecnicamenteEm` e `resultadoTecnico` → `observacao_tecnica` do `payload` para as novas colunas.
   - `sincronizar_ihqs_legadas()` roda apenas em `development`/`test`/`testing`, criando o catálogo provisório, os laboratórios da demo e a Rodada 1 dos 3 registros legados (`IH-0001/26` com `CK7`/`CK20`/`CDX2`, `IH-0002/26` externa com `HER2`, `IH-0003/26` interna com `CD20`/`CD3`/`Ki-67`). Para `IH-0001/26` (`RESULTADO_REGISTRADO` sem laudo em `ap_registros_diagnostico`), a ausência de laudo fica tratada como exceção documentada até `add-ihq-report`.
   - A mesma rotina aplica a IHQ-D01 aos casos HP da carga antiga em `EM_IHQ`/`IHQ_AGUARDANDO_EXTERNO` (`HP-0006/26`, `HP-0007/26`): `EM_MICROSCOPIA`, ocorrência `MICROSCOPIA` pendente com entrada no fim do Processamento e ocorrência `IHQ` mantida aberta.
   - `IH-0002/26` permanece com a rodada externa `AGUARDANDO_RESULTADO`: a conclusão técnica responde `422` até o recebimento do resultado externo, que pertence a `add-ihq-external-lab` (IHQ-0004). O bloqueio é intencional e está registrado em `docs/desenvolvimento/ihq/DECISOES.md` (IHQ-D06).
10. **Catálogo único de eventos de histórico e ações de auditoria:**
    - **Histórico (`ap_historico_caso`):** `ETAPA_RECEBIDA` (`setor="IHQ"`), `IHQ_RODADA_CRIADA`, `IHQ_RODADA_CONCLUIDA`, `IHQ_CONCLUIDA`.
    - **Auditoria (`audit_logs`, categoria `NEGOCIO_CLINICO`):** `IHQ_CHEGADA_REGISTRADA`, `IHQ_RODADA_CRIADA`, `IHQ_RODADA_ATUALIZADA`, `IHQ_RODADA_CONCLUIDA`, `IHQ_CONCLUIDA`.
11. **Regras operacionais acrescentadas na revisão (dívida técnica IHQ-0013 a IHQ-0021):**
    - **Rodadas sequenciais:** a criação de rodada responde `422` enquanto houver rodada `PLANEJADA`, `EM_EXECUCAO` ou `AGUARDANDO_RESULTADO` (os cards IHQ-0003 e IHQ-0005 descrevem rodadas sucessivas).
    - **Chegada sem blocos:** a chegada de IHQ `SOLICITADA` cujo caso não possui `BLOCO`/`CELL_BLOCK` ativo responde `409` ("aguardando blocos do HP"); a fila exibe o selo correspondente.
    - **Cancelamento:** `POST /api/ap/ihqs/cancelamento` move rodadas abertas para `CANCELADA` e dispensa a ocorrência `IHQ` (observação `EXAME_CANCELADO: motivo`), com os efeitos em `dados_anteriores`/`dados_novos` da auditoria `EXAME_IHQ_CANCELADO`.
    - **Indicador do fluxo:** a IHQ não entra na sequência linear do caso; cada exame aparece em paralelo com a própria situação.
    - **Permissões:** `ihq:gerenciar_catalogos` foi retirada até existir o endpoint de catálogos (IHQ-0006).
