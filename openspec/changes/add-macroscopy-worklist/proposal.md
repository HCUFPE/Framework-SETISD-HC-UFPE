## Why

O fluxo do Histopatológico (HP) no BPMN oficial do SAP (HC6) segue da Recepção para a **Macroscopia** (“REALIZAR análise macroscópica” → “ELABORAR laudo da Macroscopia”) antes do Processamento técnico. Hoje, depois da confirmação de entrada, o caso HP recebe `etapaAtual = "MACROSCOPIA"` (`reception_controller.py:536`, no `master` de 03/12), mas fica parado: não existe tela, endpoint nem permissão para a bancada de macroscopia ver ou assumir esses casos. O perfil `PROFISSIONAL_MACROSCOPIA` só tem consulta e registro de não conformidade (`src/auth/authorization.py:49`).

Os requisitos mínimos do HC (HC5) pedem:

- **RF010:** cada setor tem uma fila de casos pendentes, com as urgências no topo, e o encaminhamento entre setores fica registrado (envio e recebimento).
- **RF009:** cada setor registra a sua etapa com data/hora e responsável.
- **RF002:** perfis por função, cada um vendo só as telas e ações do seu setor.

Na reunião de 04/12, o HC pediu que, até a apresentação, o caso percorra o **fluxo completo sem retornos**: recepção, macroscopia, cassetes, processamento, microscopia, laudo e arquivo. A fila e a chegada na Macroscopia são o primeiro passo desse fluxo depois da Recepção.

O `04-modelo-dados.md` já prevê a tabela `caso_etapa` para registrar cada passagem do caso por uma etapa, inclusive retornos. Ela ainda não foi implementada: a etapa atual vive só no `payload` JSON de `ApCaso`. A Microscopia (Dupla C) também depende dela, segundo o README de `docs/desenvolvimento/microscopia/`.

## What Changes

- **Registro de passagens por etapa (`ApCasoEtapa`).** Nova tabela, com migração Alembic, conforme a tabela `caso_etapa` de `04-modelo-dados.md`. Campos: caso, etapa, sequência, status (`PENDENTE`, `EM_ANDAMENTO`, `CONCLUIDA`, `CONCLUIDA_EXTERNAMENTE`, `DISPENSADA`), origem da execução, horários e responsáveis de início e fim, e observação.
  - A confirmação de entrada passa a criar a ocorrência `RECEPCAO` como `CONCLUIDA` e a ocorrência da próxima etapa como `PENDENTE`.
  - Casos já existentes ganham as ocorrências por *backfill*, a partir de `etapaAtual`.
- **Permissões da Macroscopia** no catálogo `PERMISSOES_POR_PERFIL`:
  - `macroscopia:registrar` (assumir caso, salvar rascunho, registrar clivagem);
  - `macroscopia:concluir` (concluir a etapa e encaminhar).

  As duas são concedidas a `PROFISSIONAL_MACROSCOPIA` e `MEDICO_RESIDENTE` (decisão provisória da Dupla B em 09/12, PR #11, pendente de confirmação final do SAP na pauta consolidada), mantendo `PATOLOGISTA_PRECEPTOR` com `macroscopia:corrigir_laudo` e `macroscopia:solicitar_revisao`. Em 18/11 o SAP confirmou que a rotina da macro é feita por 3 técnicos e 6 residentes, e em 04/12 confirmou que o staff corrige o laudo macroscópico. A concessão a `TECNICO_PROCESSAMENTO` depende da validação do perfil amplo (ver Open Questions). `COORDENACAO_ADMINISTRADOR` não recebe curinga.
- **Fila de trabalho da Macroscopia** (`GET /api/ap/macroscopia/fila`):
  - lista os casos com `etapaAtual = "MACROSCOPIA"` e ocorrência `PENDENTE` ou `EM_ANDAMENTO`;
  - mostra número interno, tipo de exame, código AGHU, paciente (nome e prontuário), procedimento/material, quantidade de amostras, urgência, data da solicitação e tempo na etapa;
  - ordena por **urgência e, depois, pela data de solicitação mais antiga** (pedido do Barioni em 18/11: “primeiro o urgente e depois por data de solicitação”);
  - filtra por situação: aguardando chegada, em andamento ou todas.
- **Registro de chegada na bancada** (`POST /api/ap/macroscopia/chegadas`, corpo `{codigo}`; o número interno tem barra, então vai no corpo, como nas demais ações da Recepção):
  - leitura do código interno, da **etiqueta AGHU** ou seleção na fila. Em 11/11, o Turmina pediu que o código bipado continue sendo o do AGHU, já associado ao número interno nos outros setores;
  - muda a ocorrência para `EM_ANDAMENTO` e o status do caso para `EM_MACROSCOPIA`;
  - registra o responsável autenticado e a data/hora, o evento `ETAPA_RECEBIDA` no histórico e a auditoria.
- **Tela `MacroscopiaFila.vue`** com rota `/macroscopia`, item de menu condicionado à permissão e os mesmos padrões visuais da fila da Recepção (`PassoLeitura.vue`).

## Capabilities

### New Capabilities

- `case-stage-tracking`: registro imutável e sequencial das passagens do caso por etapa (`caso_etapa`), base para todas as filas setoriais, retornos e indicadores de tempo por etapa.
- `macroscopy-worklist`: fila de trabalho da Macroscopia com priorização de urgências e registro de chegada do material na bancada.

### Modified Capabilities

- `sector-access-control`: inclusão das permissões `macroscopia:registrar` e `macroscopia:concluir` e de suas concessões.
- `sample-reception`: a confirmação de entrada passa a criar as ocorrências de `caso_etapa`. A leitura da etiqueta AGHU passa a usar um *helper* compartilhado.
- `case-detail`: a linha do tempo exibe a chegada na Macroscopia, com responsável e data/hora.

## Impact

- **Backend:**
  - `src/models/` (novo `ApCasoEtapa`) e `alembic/versions/` (migração com *backfill*, encadeada após `f24b8f67c2d1`). Ambos são área compartilhada e exigem revisão de outra dupla. A Dupla C deve revisar o modelo, porque a fila da Microscopia usa a mesma tabela.
  - `src/auth/authorization.py` (catálogo de permissões; área compartilhada).
  - Novos `src/routers/macroscopia.py` e `src/controllers/macroscopia_controller.py`.
  - Novo provider de etapas (`caso_etapa_provider_interface.py` e `caso_etapa_sqlite_provider.py`), reutilizável pelas filas de Processamento e Microscopia; o provider da Recepção delega a ele a gravação e a leitura de `etapas`.
  - Módulo da Dupla A (pede revisor dela): `reception_sqlite_provider.py` passa a gravar e ler `etapas` em `ap_casos_etapa`, e `reception_controller.py` passa a usar o *helper* `src/helpers/aghu_barcode_helper.py`. A confirmação de entrada não muda: ela já montava o array `etapas`.
  - `tests/test_macroscopia_api.py`.
- **Frontend:**
  - Novos `frontend/src/views/ap/MacroscopiaFila.vue`, `stores/macroscopia.ts` e `services/ap/macroscopiaService` (HTTP e mock).
  - Alterações em `router/` e `layouts/` (área compartilhada) e em `types/ap.ts` (área compartilhada).
- **Dados:** nova tabela `ap_casos_etapa` e *backfill* dos casos existentes. Não há dado de paciente novo.
