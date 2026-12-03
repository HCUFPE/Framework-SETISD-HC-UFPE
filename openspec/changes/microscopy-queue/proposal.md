## Why

A frente de Microscopia (dupla C, branch `feat/microscopia`) ainda não tem nenhuma tela ou endpoint: hoje o residente só encontra casos pela "Consulta de casos", que lista todos os casos de todos os tipos e etapas. O fluxo TO-BE (raia da Microscopia) começa com o residente recebendo o material e fazendo a análise microscópica preliminar, e o CARE-RF010 e o CARE-RF011 pedem que cada setor trabalhe sobre uma lista própria, com a urgência destacada.

A fila é a primeira entrega do módulo e a menos dependente das decisões em aberto: ela é somente leitura, não depende do formato do parecer (D-001) nem da devolução (D-003) e prepara a porta de entrada para os próximos changes (parecer e revisão). O roteiro `docs/desenvolvimento/microscopia/README.md` (seção 6.2) descreve o escopo e as decisões da frente estão em `docs/desenvolvimento/microscopia/DECISOES.md`.

## What Changes

- **Fila de trabalho da Microscopia (somente leitura):**
  - Novo endpoint `GET /api/ap/microscopia/fila`, privado por padrão, que lista os casos **HP** em `EM_MICROSCOPIA` com a etapa atual em Microscopia.
  - Casos cancelados, devolvidos, concluídos, arquivados ou em outra etapa/status **não** aparecem como trabalho ativo.
  - Cada item traz número interno, nº da solicitação AGHU, paciente, prontuário, material, urgência e data/hora de entrada na etapa.
  - Ordenação: urgentes primeiro e, dentro de cada grupo, os mais antigos na etapa primeiro.
- **Permissão específica de consulta da fila:**
  - Nova permissão `microscopia:consultar`, concedida a `MEDICO_RESIDENTE`, `PATOLOGISTA_PRECEPTOR` e `COORDENACAO_ADMINISTRADOR` (administrador acessa tudo, exceto liberar laudo; ver D-007). Demais perfis não a recebem.
  - A permissão cobre apenas a fila; abrir o detalhe continua usando `casos:consultar`.
- **Tela "Fila da Microscopia" (frontend):**
  - Nova rota `/microscopia`, item de menu em seção própria, busca por texto e filtro "Somente urgentes", linhas urgentes destacadas, paginação e etiquetas de filtros ativos, reaproveitando `DataTable`, `FilterChips`, `Badge` e `Card`.
  - Estados explícitos de carregamento, fila vazia, indisponibilidade e erro, sem fallback silencioso para mock.
  - Abrir um caso leva ao detalhe existente; o retorno ao detalhe preserva a fila e seus filtros.
- **Dados de demonstração:**
  - Como Macroscopia e Processamento ainda não movem casos HP para `EM_MICROSCOPIA`, a demonstração reaproveita o fixture fictício já existente (`reception_demo.json`), que só é carregado com o provider mock em desenvolvimento/teste. Os testes criam seus próprios casos. Dados de demonstração nunca substituem dados reais nem servem de fallback para erros da API.

Fora desta mudança: parecer, revisão/aprovação e devolução (próximos changes), recebimento do caso na etapa (D-005), onde o patologista encontra casos `AGUARDANDO_APROVACAO`, outros tipos de exame (CG, CCV, CO, Revisão), complementos diagnósticos e qualquer escrita no AGHU.

## Capabilities

### New Capabilities
- `microscopy-queue`: fila de casos HP em `EM_MICROSCOPIA` para residente e patologista/preceptor, com critério de elegibilidade, ordenação por urgência, projeção sem dados desnecessários, tela com busca/filtro e abertura do caso.

### Modified Capabilities
- `sector-access-control`: catálogo ganha a permissão `microscopia:consultar` e sua atribuição a `MEDICO_RESIDENTE` e `PATOLOGISTA_PRECEPTOR`.
- `app-navigation`: o menu lateral passa a ter a seção "Microscopia" com o item "Fila da Microscopia", visível apenas com a permissão correspondente.

## Impact

- **Backend:**
  - `src/auth/authorization.py`: nova `Permissao.MICROSCOPIA_CONSULTAR` e atribuição aos dois perfis.
  - `src/controllers/microscopy_controller.py` (novo): critério de elegibilidade, ordenação e projeção da fila, usando `ReceptionProviderInterface.listar_casos()` (sem novo provider nesta etapa).
  - `src/routers/microscopy.py` (novo) e registro em `src/main.py`: `GET /api/ap/microscopia/fila` com `APIRouter(dependencies=[Depends(auth_handler.decode_token)])` e `exigir_permissao(Permissao.MICROSCOPIA_CONSULTAR)`.
  - `tests/test_microscopy_queue.py`. O fixture de demonstração existente é reaproveitado, sem módulo novo.
- **Frontend:**
  - `frontend/src/types/ap.ts` e `frontend/src/services/ap/` (contrato, implementação HTTP e mock explícito de desenvolvimento), `frontend/src/stores/` (store da fila), `frontend/src/views/ap/FilaMicroscopia.vue`, `frontend/src/router/index.ts` e `frontend/src/layouts/DefaultLayout.vue`.
- **Dados / Banco:** nenhuma migração. A fila é derivada de `ap_casos` (`status`, `tipo_exame` e `payload`).
- **Auditoria:** operação somente de leitura; não gera `audit_logs`.
- **Documentação:** `docs/desenvolvimento/microscopia/DECISOES.md` recebe a D-007 com as decisões da fila.
