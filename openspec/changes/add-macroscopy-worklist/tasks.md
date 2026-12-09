## 1. Base de etapas do caso (M2)

- [x] 1.1 Criar o modelo `ApCasoEtapa` e a migração Alembic encadeada após `f24b8f67c2d1`, com `UNIQUE(caso_numero, sequencia)` e índices por etapa e status. Verificar com `alembic upgrade head` e `alembic downgrade -1` em banco de teste.
- [x] 1.2 Implementar o *backfill* idempotente a partir de `etapaAtual`, com a mesma função na migração, na carga demo e no startup, e sem ocorrência ativa para casos `DEVOLVIDO` ou `CANCELADO` (revisão de 07/12). Verificar com testes que rodam a migração duas vezes sem duplicar ocorrências e que casos `REVISAO` recebem a ocorrência `MICROSCOPIA`, e não `MACROSCOPIA`.
- [x] 1.3 Criar as ocorrências na confirmação de entrada na mesma transação. Verificar que o `rollback` não deixa ocorrência órfã. (`vincular_ihq` não cria caso: o IHQ entra no caso de origem, sem nova ocorrência.)

## 2. Permissões (M2)

- [x] 2.1 Adicionar `MACROSCOPIA_REGISTRAR` e `MACROSCOPIA_CONCLUIR` ao catálogo e às concessões. Verificar 403 para perfis sem concessão e 401 sem token.

## 3. Fila e chegada (M3)

- [x] 3.1 Implementar `GET /api/ap/macroscopia/fila` com ordenação por urgência e data de solicitação e filtro por situação. Verificar a ordenação e a exclusão de casos `DEVOLVIDO` e `CANCELADO`. Verificar também a ausência de consulta por caso (teste com 200 casos).
- [x] 3.2 Implementar `POST /api/ap/macroscopia/chegadas` com evento `ETAPA_RECEBIDA` e auditoria. Verificar a idempotência, o 409 para estados terminais e o autor derivado do token.
- [x] 3.3 Criar `MacroscopiaFila.vue`, a store, o service (HTTP e mock), a rota e o menu condicionado à permissão. Verificar urgências no topo, leitura por código interno e por etiqueta AGHU e ação “Assumir”. Conferido no navegador em 07/12 (fila, assumir, recusa de devolvido e linha do tempo).
- [x] 3.4 Extrair `_extrair_codigo_e_amostra` e o *fallback* de 7 dígitos de `ReceptionController.ler_solicitacao` para um *helper* compartilhado e usá-lo na busca da bancada. Verificar com os mesmos casos de teste da Recepção (`771982001`, `0771982001`, `7712390005`), sem regressão em `tests/test_reception_api.py`. Isso mexe no módulo da Dupla A, então pede revisor dela.

- [x] 3.5 Acrescentar busca (número interno, AGHU, prontuário, nome) e “Somente urgentes” à fila comum (`FilaSetor.vue`, PT-0003) e ajustar as colunas para 1024 px. Verificar no navegador (09/12) as duas filas a 1024 e 1440 px, o filtro de urgentes, a busca por nome e a mensagem de busca sem resultado.

## 4. Verificação integrada

- [x] 4.1 Executar `uv run pytest`, `npx vue-tsc --noEmit`, `npm run build` e `python audit_framework.py .` (100%).
