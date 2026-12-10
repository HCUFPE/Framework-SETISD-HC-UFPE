## 1. Permissões e modelo

- [x] 1.1 Adicionar `microscopia:registrar_parecer` (só `MEDICO_RESIDENTE`) e `microscopia:revisar_parecer` (só `PATOLOGISTA_PRECEPTOR`) em `src/auth/authorization.py`.
- [x] 1.2 Acrescentar `PARECER_PRELIMINAR` e os status do parecer ao modelo `ApRegistroDiagnostico`, com as colunas `revisado_por`, `revisado_em` e `motivo_devolucao`.
- [x] 1.3 Criar a migração Alembic `c7a9e2f4b815` (down_revision `b3f1d7e9a240`).

## 2. Provider, controller e rotas

- [x] 2.1 Criar `ParecerProviderInterface` e `ParecerSqliteProvider` (versões, rascunho e mudanças de status condicionais) e a fábrica em `src/dependencies.py`.
- [x] 2.2 Criar `ParecerController` com rascunho, envio, devolução e aprovação, nas transições e na ordem de escrita do design.
- [x] 2.3 Generalizar `MicroscopyController` para a fila de aprovação.
- [x] 2.4 Criar os schemas e os endpoints em `src/routers/microscopy.py`, com `IntegrityError` tratado como 409.

## 3. Testes

- [x] 3.1 `tests/test_microscopy_opinion.py`:
  - rascunho;
  - envio vazio e fora da Microscopia;
  - envio válido;
  - 403 para residente, admin e perfil combinado;
  - devolução sem motivo e devolução válida;
  - reenvio com versão 2;
  - aprovação que conclui o caso;
  - transições repetidas;
  - 401 sem token.
- [x] 3.2 Teste de integração com o Painel da Coordenação, com relógio fixo.

## 4. Documentação e verificação

- [x] 4.1 Registrar a D-008 (provisória) e os complementos da D-003 e da D-005 em `docs/desenvolvimento/microscopia/DECISOES.md`.
- [x] 4.2 `uv run pytest` e `uv run python audit_framework.py .` com 100%.
- [x] 4.3 `openspec validate add-microscopy-opinion-review --strict`.
- [ ] 4.4 Aplicar a migração ao `data/app.db` local (`alembic stamp` + `upgrade head`), com confirmação do responsável.

## 5. Frontend

- [x] 5.1 Tipos (`VersaoParecer`, `ParecerCaso`), métodos novos do `MicroscopiaService` (HTTP; no modo mock, erro explícito sem dados simulados) e a store `parecer`.
- [x] 5.2 Fila de aprovação (`/aprovacao`) com item de menu visível só com `microscopia:revisar_parecer`; o patologista entra por ela.
- [x] 5.3 Tela de revisão (`/aprovacao/:numero`): contexto do caso, texto e versões do parecer, "Aprovar e concluir" com confirmação e "Devolver" com motivo obrigatório.
- [x] 5.4 Tela do caso na Microscopia (`/microscopia/:numero`): contexto, editor, "Salvar rascunho", "Enviar para revisão" (desabilitado com texto vazio) e aviso "Parecer devolvido para ajustes" com motivo, patologista e data.
- [x] 5.5 Seção "Laudo" no detalhe do caso com o texto aprovado, o patologista e a data/hora; os eventos aparecem no Histórico.
- [x] 5.6 Estados de carregando, vazio, acesso negado e erro, e mensagens do servidor (409/422) nas ações.
- [x] 5.7 `npx vue-tsc --noEmit` sem erros.
- [ ] 5.8 Verificar o fluxo no navegador (residente → patologista → detalhe do caso).
