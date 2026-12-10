## Why

A coordenação do SAP não tem hoje uma visão consolidada do andamento do setor: para saber quantos casos estão em cada etapa, quantos são urgentes ou há quanto tempo esperam, precisa abrir as filas uma a uma. O CARE-RF024 pede uma interface que sintetize o andamento das etapas, e o CARE-RF013 pede indicadores para o perfil gerencial **sem dados identificáveis do paciente**. O roteiro `docs/desenvolvimento/microscopia/README.md` ("Fora desta branch") já previa uma primeira versão com contagem por etapa e tempo na etapa. Este change entrega esse MVP (Dupla C) para a demonstração.

## What Changes

- **Permissão `painel:consultar`**, concedida somente a `COORDENACAO_ADMINISTRADOR`.
- **Endpoint `GET /api/ap/painel/resumo`** (privado por padrão, somente leitura), calculado a partir de `ap_casos` e `ap_casos_etapa`, sem consultar `ap_solicitacoes`:
  - por etapa (Recepção, Macroscopia, Processamento, Microscopia, Aprovação, Arquivo; outras só se tiverem casos): casos ativos, urgentes, quantos passaram do prazo padrão, tempo médio e máximo na etapa atual;
  - totais: ativos, urgentes, acima do prazo, laudos concluídos hoje e nos últimos 7 dias, cancelados e devolvidos.
- **Tela "Painel da Coordenação"** (`/painel`), em seção "Gestão" própria do menu lateral, com cards de totais e tabela por etapa (destaque para urgentes e tempo acima do prazo), reaproveitando `Card`, `DataTable` e `Badge`; estados de carregamento, vazio e erro, sem mock.

Fora desta mudança: os indicadores completos do RF013 (taxa de retrabalho, laudos no prazo, não conformidades, completude), filtros por período/setor/tipo, exportação, alertas de estagnação (RF022) e atualização automática em tempo real (a tela tem botão "Atualizar").

## Capabilities

### New Capabilities
- `coordination-dashboard`: resumo agregado do andamento dos casos por etapa e totais do setor, sem dados identificáveis do paciente, e a tela que o exibe.

### Modified Capabilities
- `sector-access-control`: nova permissão `painel:consultar`, exclusiva da coordenação/administrador.
- `app-navigation`: nova seção "Gestão" no menu lateral com o item "Painel da Coordenação".

## Impact

- **Backend:** `src/auth/authorization.py`; novos `src/providers/interfaces/painel_provider_interface.py`, `src/providers/implementations/painel_sqlite_provider.py`, `src/controllers/painel_controller.py`, `src/routers/painel.py`; registro em `src/main.py` e fábrica em `src/dependencies.py`; `tests/test_painel.py`.
- **Frontend:** `types/ap.ts`, `services/ap/` (contrato e HTTP, sem mock), `stores/painel.ts`, `views/ap/PainelCoordenacao.vue`, `router/index.ts`, `layouts/DefaultLayout.vue`, `helpers/formato.ts`.
- **Dados / Banco:** nenhuma migração.
- **Auditoria:** somente leitura; não gera `audit_logs`.
