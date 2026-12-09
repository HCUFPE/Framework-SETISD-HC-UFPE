# Tasks

## 1. Backend: permissão, controller e endpoint

- [x] 1.1 Revisar `ApCaso`, `ReceptionProviderInterface.listar_casos()`, `authorization.py` e o registro de routers em `src/main.py` para confirmar o formato do payload (`status`, `etapaAtual`, `etapaAtualDesde`, `urgente`, `solicitacao`) e o padrão de permissões.
- [x] 1.2 Adicionar `Permissao.MICROSCOPIA_CONSULTAR` (`microscopia:consultar`) e concedê-la apenas a `MEDICO_RESIDENTE` e `PATOLOGISTA_PRECEPTOR`, sem alterar as permissões existentes dos perfis.
- [x] 1.3 Criar `MicroscopyController` com o critério (HP, `EM_MICROSCOPIA`, etapa Microscopia), a ordenação (urgentes primeiro, depois `etapaAtualDesde` crescente) e a projeção reduzida do item da fila.
- [x] 1.4 Criar `src/routers/microscopy.py` com `APIRouter` privado por padrão e `GET /api/ap/microscopia/fila` protegido por `exigir_permissao(Permissao.MICROSCOPIA_CONSULTAR)`; registrar o router em `src/main.py`.
- [x] 1.5 Confirmar que o fixture de demonstração existente (`reception_demo.json`) já coloca `HP-0005/26` em `EM_MICROSCOPIA` e que o provider mock só carrega em desenvolvimento/teste; não criar módulo novo nem marca por caso.

## 2. Backend: testes

- [x] 2.1 Criar `tests/test_microscopy_queue.py` cobrindo: elegibilidade (só HP em `EM_MICROSCOPIA`), exclusão de cancelado, devolvido, concluído, `AGUARDANDO_APROVACAO` e de outros tipos/etapas, ordenação, projeção sem payload completo e fila vazia.
- [x] 2.2 Cobrir autorização: residente e patologista acessam; recepcionista, coordenação/administrador, citotécnico e demais perfis recebem 403; sem token recebe 401; perfil combinado soma permissões sem conceder `microscopia:consultar` indevidamente.
- [x] 2.3 Cobrir que o endpoint não altera dados nem grava `audit_logs`, e que, com o fixture de demonstração, `HP-0005/26` aparece na fila.
- [x] 2.4 Executar os testes de Recepção e de perfis (`tests/test_reception_api.py`, `tests/test_sector_access_profiles.py`) para confirmar que não há regressão.

## 3. Frontend: tipos, serviço, store e rota

- [x] 3.1 Declarar em `frontend/src/types/ap.ts` o tipo do item da fila e em `services/ap/types.ts` o contrato do serviço; implementar o serviço HTTP e o mock de desenvolvimento (selecionado só por `VITE_AP_SERVICE_MODE=mock`), reaproveitando os casos HP em `EM_MICROSCOPIA` do seed do mock.
- [x] 3.2 Criar a store da fila (lista, estados de carregamento/erro/indisponibilidade e filtros preservados ao ir e voltar do detalhe).
- [x] 3.3 Registrar a rota `/microscopia` com `requiresPermission: 'microscopia:consultar'` e `menu: 'microscopia'`, e o item "Fila da Microscopia" em seção própria do `DefaultLayout.vue`, visível só com a permissão.

## 4. Frontend: tela

- [x] 4.1 Implementar `FilaMicroscopia.vue` com `DataTable`, busca por número interno, nº AGHU, prontuário e paciente, filtro "Somente urgentes", `FilterChips`, paginação e destaque das linhas urgentes.
- [x] 4.2 Exibir os estados de carregamento, fila vazia, indisponibilidade/erro e acesso negado com mensagens explícitas, sem fallback para mock.
- [x] 4.3 Abrir o detalhe existente ao clicar na linha ou pressionar Enter, preservando a fila e os filtros no retorno.

## 5. Documentação e verificação

- [x] 5.1 Registrar a D-007 em `docs/desenvolvimento/microscopia/DECISOES.md` (permissão apenas para residente e patologista, ordenação por antiguidade, critério HP/`EM_MICROSCOPIA`, dados simulados) e atualizar o roteiro (6.2) com o que foi entregue.
- [x] 5.2 Executar `uv run pytest`, `npx vue-tsc --noEmit` e `npm run build` em `frontend/`.
- [x] 5.3 Executar `python audit_framework.py .` e confirmar 100% de conformidade; corrigir eventuais regressões introduzidas.
- [x] 5.4 Verificar o fluxo no navegador (login como residente e como patologista, fila com urgentes, busca, abertura do caso e retorno) e ao menos um cenário de erro (403 ou API indisponível).
