## Why

A `master` já possui o vínculo inicial de exames de IHQ na Recepção (`ap_exames_ihq`, códigos `IH-XXXX/26`), o rastreamento de etapas (`ap_casos_etapa`) e o fluxo HP completo da Recepção até a Fila da Microscopia. Entretanto:

- o status da IHQ ainda está dentro do JSON `payload` de `ap_exames_ihq`, impedindo filtro e ordenação em SQL;
- o perfil `TECNICO_IHQ` só possui permissões herdadas da Recepção e não tem fila nem bancada;
- não existem as tabelas de rodadas, anticorpos, laboratórios externos e documentos previstas em `04-modelo-dados.md` (§2.8).

Na reunião de 18/11 (pp. 36–38) e na visita inicial (`Transcrição - Visita ao HC (16_09).md`), a equipe do SAP explicou que a IHQ ocorre em rodadas sucessivas sobre os blocos de parafina do caso de origem (como no exemplo da planilha interna HC2, aba `IHQ`: `HP-2025/24`, bloco `B`, `HER2`, `PMS2`, `MLH1`, `MSH6`, `MSH2`), mantendo o mesmo código `IH-XXXX/26` ao longo de todas as reações. Além disso:

- o técnico prepara as lâminas e executa as reações; a leitura diagnóstica (positivo/negativo por anticorpo) e o laudo próprio da IHQ são ato médico (HC5 RF013, 18/11 pp. 36–38);
- a liberação do HP não fica amarrada à IHQ (18/11: “Ficam independentes, não precisa ficar amarrado”), e a conclusão técnica da IHQ encerra apenas a etapa técnica do complemento (`04-modelo-dados.md` §3.6, regra 9).

Este change consolidado entrega o fluxo interno ponta a ponta da bancada de IHQ (cards **IHQ-0001**, **IHQ-0011**, **IHQ-0002** e **IHQ-0003**), incluindo a base genérica de documentos (`/api/ap/documentos`).

## What Changes

### 1. Fundação de dados, módulo de documentos e permissões (IHQ-0001)
- **Evolução de `ap_exames_ihq` (`src/models/ap_reception.py`):** promover a colunas indexáveis `status` (`VARCHAR(30)`, padrão `'SOLICITADA'`, indexada), `concluida_tecnicamente_em` (`VARCHAR(40)` nullable), `observacao_tecnica` (`TEXT` nullable) e `solicitacao_complementar_id` (`INTEGER` nullable, FK opcional futura).
- **Vínculo de ocorrências em `ap_casos_etapa` (`src/models/ap_caso_etapa.py`):** adicionar coluna `codigo_interno_ihq` (`VARCHAR(40)` nullable, FK `ap_exames_ihq.codigo_interno`, indexada) para identificar a qual exame pertence cada ocorrência `IHQ` sem conflitar com `observacao` (`caso_etapa_helper.RETORNOS`).
- **Novas tabelas de IHQ (`src/models/ap_ihq.py`):**
  - `ap_anticorpos` (`id`, `nome` UNIQUE, `sigla`, `descricao`, `disponivel_internamente_padrao` — apenas sugestão inicial na bancada, `ativo`, autoria/datas);
  - `ap_laboratorios_externos` (`id`, `nome` UNIQUE, `tipo_servico`, `contato`, `ativo`, autoria/datas);
  - `ap_rodadas_ihq` (`id`, `codigo_interno_ihq` FK indexada — sem redundar `caso_numero`, `numero_rodada` UNIQUE com `codigo_interno_ihq`, `via_execucao` `INTERNA`/`EXTERNA`, `laboratorio_externo_id` FK nullable, `blocos_selecionados` JSON validado contra `ap_itens_material`, `status`, `responsavel`, datas `iniciada_em`/`enviada_em`/`recebida_em`/`concluida_em`, `observacao`, timestamps);
  - `ap_rodadas_ihq_anticorpos` (`id`, `rodada_ihq_id` FK indexada, `anticorpo_id` FK, `disponibilidade_verificada` `INTERNO`/`EXTERNO` congelada na decisão, `observacao_tecnica` — apenas nota técnica da reação, `status`, `removido_em` para remoção lógica sem `DELETE` físico).
- **Módulo genérico de Documentos (`src/models/ap_documento.py`, `/api/ap/documentos`):**
  - `ap_documentos` (`id`, `caso_numero` FK indexada, `solicitacao_complementar_id` nullable, `rodada_ihq_id` FK nullable, `caso_etapa_id` FK nullable, `tipo_documento`, `nome_arquivo`, `storage_key` UNIQUE, `mime_type`, `tamanho_bytes`, `hash_sha256`, `enviado_por`, `enviado_em`, `removido_em`);
  - roteador `/api/ap/documentos` privado por padrão com listagem e download protegido por `documentos:consultar` e `Cache-Control: no-store`.
- **Migração Alembic encadeada após `b3f1d7e9a240`:** cria as novas tabelas, adiciona as colunas em `ap_exames_ihq` e `ap_casos_etapa` e preenche apenas as colunas promovidas de `ap_exames_ihq` a partir do `payload` (mapeando `resultadoTecnico` legado para `observacao_tecnica`). Nunca cria catálogos nem rodadas fictícias em produção.
- **Permissões RBAC (`src/auth/authorization.py`):**
  - `ihq:registrar` e `ihq:concluir` para `TECNICO_IHQ`;
  - nenhuma permissão de gestão de catálogos: ela será criada junto com o endpoint em `add-ihq-catalogs-management` (IHQ-0006), conforme a regra de operação futura sem concessão;
  - `documentos:consultar` para `TECNICO_IHQ`, `MEDICO_RESIDENTE`, `PATOLOGISTA_PRECEPTOR` e `COORDENACAO_ADMINISTRADOR` (pendente de confirmação na pergunta 10 ao SAP).
- **Configuração (`src/config.py`, `.env.example`):** `AP_DOCUMENTS_DIR` (padrão `data/documentos`, já coberto pelo volume `./data:/app/data` em `compose.yaml`) e `AP_MAX_PDF_BYTES` (padrão `10485760` — 10 MB).

### 2. Normalização idempotente dos registros legados da demo em dev/test (IHQ-0011)
- No `lifespan` de `src/main.py` (restrito a `ENVIRONMENT in ("development", "test", "testing")`), executar `IhqSqliteProvider(session).sincronizar_ihqs_legadas()`:
  - garantir catálogo provisório com grafia padronizada (`HER2`, `PMS2`, `MLH1`, `MSH6`, `MSH2`, `P63`, `Ki-67`, `RE`, `RP`, `CD20`, `CD3`, `CD30`, `CDX2`, `CK7`, `CK20`, `TTF-1`, `S100`) e laboratórios de demonstração (`A.C. Camargo Cancer Center` e `"Laboratório de Referência em Patologia (fictício)"`);
  - criar Rodada 1 idempotente para os três registros da carga demo sem rodadas:
    - `IH-0001/26` (`HP-0005/26`, `RESULTADO_REGISTRADO`): `observacao_tecnica` vinda de `resultadoTecnico`, Rodada 1 interna `CONCLUIDA` com `CK7`, `CK20` e `CDX2`;
    - `IH-0002/26` (`HP-0006/26`, `AGUARDANDO_EXTERNO`): Rodada 1 externa `AGUARDANDO_RESULTADO` no laboratório fictício com `HER2` (`disponibilidade_verificada = "EXTERNO"`);
    - `IH-0003/26` (`HP-0007/26`, `EM_EXECUCAO_INTERNA`): Rodada 1 interna `EM_EXECUCAO` com `CD20`, `CD3` e `Ki-67`.
  - aplicar a regra provisória IHQ-D01 aos casos HP da carga antiga parados em `EM_IHQ`/`IHQ_AGUARDANDO_EXTERNO` (`HP-0006/26` e `HP-0007/26`): o caso passa a `EM_MICROSCOPIA` com ocorrência `MICROSCOPIA` pendente, e a ocorrência `IHQ` do exame continua aberta em paralelo, como já ocorre com `HP-0005/26`.

### 3. Fila da IHQ e registro de chegada na bancada (IHQ-0002)
- **Endpoints (`/api/ap/ihq`, código sempre em query ou corpo, nunca no path):**
  - `GET /api/ap/ihq/fila` (`ihq:registrar`): filtra em SQL `ap_exames_ihq.status NOT IN ('CANCELADA', 'RETORNADA_MICROSCOPIA', 'RESULTADO_REGISTRADO')` e casos não `DEVOLVIDO`/`CANCELADO`; conta blocos ativos (`BLOCO`/`CELL_BLOCK`) em consulta única em lote no provedor a partir do `payload` de `ap_itens_material`; ordena `urgente DESC`, `recebidaEm ASC`; suporta filtros `situacao`, `somenteUrgentes` e `busca`;
  - `POST /api/ap/ihq/chegadas` (`ihq:registrar`, `{codigo}`): resolve na ordem (1) `IH-XXXX/26`, (2) caso de origem `HP-XXXX/26` (`409` listando códigos se houver mais de uma IHQ ativa no mesmo caso), (3) item em `ap_itens_material`, (4) etiqueta AGHU via `aghu_barcode_helper.py`. Em `SOLICITADA`, muda para `EM_EXECUCAO_INTERNA`, abre/inicia ocorrência `IHQ` com `codigo_interno_ihq` sem alterar `ApCaso.status`, grava `ETAPA_RECEBIDA` (`setor="IHQ"`) e audita `IHQ_CHEGADA_REGISTRADA`. Idempotente se já em andamento; `409` se cancelada ou concluída. Responde `409` ("aguardando blocos do HP") quando o caso de origem ainda não possui bloco ativo.
- **Frontend:** `IhqFila.vue` (`/ihq`), item `"Fila da IHQ"` (`SwatchIcon`) na lista única do `DefaultLayout.vue` e `['ihq:registrar', '/ihq']` em `ROTAS_INICIAIS_POR_PERMISSAO` (`frontend/src/helpers/rotas.ts`).

### 4. Bancada da IHQ, rodadas internas e conclusão técnica (IHQ-0003)
- **Endpoints:**
  - `GET /api/ap/ihq/bancada?codigo=IH-0003/26` (`ihq:registrar`);
  - `POST /api/ap/ihq/rodadas` (`ihq:registrar`): cria rodada interna `EM_EXECUCAO` validando blocos ativos do caso (filtrados no provedor em Python) e anticorpos ativos do catálogo (`disponibilidade_verificada = "INTERNO"`); as rodadas são sequenciais, e a criação responde `422` enquanto houver rodada aberta;
  - `PUT /api/ap/ihq/rodadas` (`ihq:registrar`): edita rodada `EM_EXECUCAO` (acrescenta anticorpos, remove logicamente via `removido_em`, atualiza status e `observacaoTecnica` da reação — sem leitura médica positivo/negativo);
  - `POST /api/ap/ihq/rodadas/conclusao` (`ihq:registrar`): exige ao menos 1 anticorpo `EXECUTADO` e nenhum `SOLICITADO`/`PENDENTE` (`422`), fecha rodada em `CONCLUIDA` e sincroniza resumo de anticorpos no `payload`;
  - `POST /api/ap/ihq/conclusao` (`ihq:concluir`): exige ao menos 1 rodada `CONCLUIDA` e nenhuma rodada aberta (`422`), muda `ap_exames_ihq.status` para `RETORNADA_MICROSCOPIA`, grava `concluida_tecnicamente_em` e `observacao_tecnica`, fecha a ocorrência `IHQ` de `codigo_interno_ihq` em `ap_casos_etapa`, **preserva `ApCaso.status` e `etapaAtual`**, grava `IHQ_CONCLUIDA` no histórico e na auditoria (`NEGOCIO_CLINICO`, rollback atômico em falha). Após conclusão, mutações diretas respondem `409` (exceção futura exclusiva de ampliação em `add-ihq-microscopy-request`).
- **Frontend:** `IhqCaso.vue` (`/ihq/:numero(.*)`), reutilizando `CabecalhoBancada.vue`, e resumo de rodadas + observação técnica na aba `#ihq` de `DetalheCaso.vue`.
- **Cancelamento (`POST /api/ap/ihqs/cancelamento`, já existente na Recepção):** passa a mover as rodadas abertas para `CANCELADA` e a dispensar a ocorrência `IHQ` vinculada (observação `EXAME_CANCELADO`), na mesma transação e com auditoria dos efeitos.
- **Indicador do fluxo do caso:** a IHQ sai da sequência linear e aparece em paralelo, com a situação lida de `ap_exames_ihq.status`.
- **Painel da Coordenação (`PAI-0002`):** o caso ativo em Microscopia e em IHQ conta nas duas linhas e uma vez nos totais; a entrada na IHQ paralela é o início da própria ocorrência.

## Out of Scope

- Rodadas externas com upload de PDF (`add-ihq-external-lab` — IHQ-0004).
- Gestão administrativa de catálogos de anticorpos e laboratórios (`add-ihq-catalogs-management` — IHQ-0006).
- Laudo próprio médico da IHQ com leitura positivo/negativo por anticorpo (`add-ihq-report` — IHQ-0010, com Dupla C).
- Solicitação de painel e ampliação a partir da Microscopia (`add-ihq-microscopy-request` — IHQ-0005, pós-`solicitacao_complementar`).
- Não conformidade na bancada de IHQ (`add-ihq-nonconformity` — IHQ-0007).
- IHQ externa/direta sem HP prévio no sistema (`add-direct-external-ihq` — IHQ-0008).
- Impressão de etiquetas de lâminas de IHQ (fora do MVP pelo HC5, seção 3).

## Capabilities

- **New:** `ihq-execution`, `clinical-documents`.
- **Modified:** `sector-access-control`, `case-stage-tracking`, `app-navigation`, `case-detail`, `coordination-dashboard`.

## Dependencies

- `case-stage-tracking` ainda não existe em `openspec/specs/`: a capacidade é introduzida por `add-macroscopy-worklist` (ainda não arquivada). Este change apenas acrescenta requisitos a ela e deve ser arquivado depois daquele.
- `coordination-dashboard` é introduzida por `add-coordination-dashboard` (ainda não arquivada). O requisito acrescentado aqui (IHQ paralela no painel, dívida técnica `PAI-0002`) exige arquivar aquele change antes deste.

## Impact

- **Backend (áreas compartilhadas — revisão cruzada):** `src/models/ap_reception.py`, `src/models/ap_caso_etapa.py`, `src/models/ap_ihq.py`, `src/models/ap_documento.py`, `alembic/env.py`, nova migração pós-`b3f1d7e9a240`, `src/auth/authorization.py`, `src/config.py`, `.env.example`, `src/dependencies.py`, `src/main.py`, `src/providers/*/caso_etapa_*`, `src/providers/implementations/reception_sqlite_provider.py`.
- **Backend (IHQ e Documentos):** `src/helpers/ihq_helper.py`, `src/providers/*/ihq_*`, `src/providers/*/documento_*`, `src/controllers/ihq_controller.py`, `src/controllers/documento_controller.py`, `src/routers/ihq.py`, `src/routers/documentos.py`, `src/schemas/ihq.py`, `tests/test_ihq_api.py`.
- **Frontend (áreas compartilhadas — revisão cruzada):** `frontend/src/router/index.ts`, `frontend/src/layouts/DefaultLayout.vue`, `frontend/src/helpers/rotas.ts`, `frontend/src/types/ap.ts`, `frontend/src/services/ap/types.ts`, `frontend/src/services/ap/http.ts`, `frontend/src/services/ap/index.ts`, `frontend/src/views/ap/DetalheCaso.vue`.
- **Frontend (IHQ):** `frontend/src/views/ap/IhqFila.vue`, `frontend/src/views/ap/IhqCaso.vue`, `frontend/src/stores/ihq.ts`, `frontend/src/services/ap/mock/ihqServiceMock.ts`.
