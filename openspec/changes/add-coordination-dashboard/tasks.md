# Tasks

## 1. Backend

- [x] 1.1 Adicionar `Permissao.PAINEL_CONSULTAR` (`painel:consultar`) apenas a `COORDENACAO_ADMINISTRADOR`.
- [x] 1.2 Criar `PainelProviderInterface` e `PainelSqliteProvider` (lê `ap_casos` e `ap_casos_etapa`, sem `ap_solicitacoes`) e a fábrica em `src/dependencies.py`.
- [x] 1.3 Criar `PainelController.resumo()` com contagens por etapa, tempos médio/máximo, acima do prazo e totais (concluídos hoje/7 dias no fuso de Recife).
- [x] 1.4 Criar `src/routers/painel.py` (`APIRouter` privado por padrão + `exigir_permissao`) e registrar em `src/main.py`.

## 2. Testes

- [x] 2.1 `tests/test_painel.py`: contagens por etapa e totais numa massa conhecida (inclui retorno, cancelado, devolvido, arquivado e concluídos).
- [x] 2.2 Dia civil de Recife nos concluídos de hoje e dos últimos 7 dias.
- [x] 2.3 Ausência de dados do paciente na resposta; painel vazio; nenhuma gravação em `audit_logs`.
- [x] 2.4 403 para todos os perfis sem a permissão, 200 para perfil combinado com coordenação, 401 sem token.

## 3. Frontend

- [x] 3.1 Tipos `ResumoPainel`/`EtapaPainel`, contrato `PainelService` e implementação HTTP (sem mock).
- [x] 3.2 Store `painel` com estados de carregamento e erro (negado, indisponível, erro).
- [x] 3.3 Tela `PainelCoordenacao.vue` com cards (`Card`), tabela por etapa (`DataTable`, `Badge`) e destaques.
- [x] 3.4 Rota `/painel` com `requiresPermission: 'painel:consultar'` e seção "Gestão" no `DefaultLayout.vue`.

## 4. Verificação

- [x] 4.1 `uv run pytest`
- [x] 4.2 `uv run python audit_framework.py .` com 100%
- [x] 4.3 `npx vue-tsc --noEmit` em `frontend/`
- [x] 4.4 Verificar a tela no navegador (login `admin` e um perfil sem acesso) — feito na revisão do PR #14

## 5. Ajustes da revisão do PR #14

- [x] 5.1 (2.1) Concluídos: Aprovação concluída na janela e status `LAUDO_CONCLUIDO`, `EM_ARQUIVAMENTO` ou `ARQUIVADO`; caso arquivado no teste de contagens e na spec.
- [x] 5.2 (2.2) Linha da Recepção com solicitações aguardando (só COUNT em `ap_solicitacoes`); teste de anonimização com solicitações.
- [x] 5.3 (2.4) Nota "As contagens somam todos os tipos de exame" na tela; quebra por tipo em Pendências.
- [x] 5.4 (2.5) Corrigir no design a frase sobre as datas fixas da carga demo.
- [x] 5.5 (2.7) Delta de app-navigation como MODIFIED; requisito do resumo dividido, com caso ativo e entrada na etapa em cenários próprios.
- [x] 5.6 (2.8) Selo de urgentes em minúsculas, prazo separado do selo, ordem de `ETAPAS`, "Atualizado em" no fuso de Recife e estado vazio único.
