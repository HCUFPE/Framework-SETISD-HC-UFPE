## Context

Ver `proposal.md`. O `ApCaso` guarda o estado operacional em `payload` JSON (`etapaAtual`, `etapaAtualDesde`) e no campo `status`. Os registros de etapa exibidos no detalhe do caso (`RegistroEtapa`, em `types/ap.ts:253`) vêm das fixtures de demonstração. A Recepção já usa `AsyncSession` compartilhada entre provider e controller, auditoria na mesma transação e histórico imutável (`ApHistoricoCaso`).

## Goals / Non-Goals

**Goals:**

- Criar a base de `caso_etapa` reutilizável por Processamento, Microscopia e Arquivo.
- Entregar a fila da Macroscopia com as urgências no topo e o registro de chegada auditado.
- Manter `etapaAtual` e `status` do caso coerentes com a ocorrência ativa.

**Non-Goals:**

- Registrar a descrição macroscópica, a clivagem ou o laudo (changes `add-macroscopy-record`, `add-macroscopy-grossing-materials` e `add-macroscopy-report`).
- **Atribuição de responsável** entre os 9 profissionais e filtro “Meus casos / Sem responsável” (18/11). Fica para depois da apresentação. O design atual já é compatível: a fila mostra todos os casos e qualquer profissional autorizado pode assumir.
- **HP derivado de Congelação.** Pelo HC4, esse HP volta à Recepção e começa depois do Corte, pulando a Macroscopia. Hoje a Recepção manda todo HP para `MACROSCOPIA`. Distinguir esse caso é regra da Recepção (Dupla A) e precisa do vínculo com o caso CO. Até lá, esses casos aparecem na fila (limitação conhecida).
- **Revisão de lâmina.** Desde o PR #9, a `REVISAO` vai para `MICROSCOPIA` e nunca entra nesta fila.
- Impressão de etiquetas de cassete ou lâmina, que está fora do MVP pelo HC5.
- **Protocolo de retirada autenticada** (quem levou o material da Recepção para a bancada). Em 11/11 não houve acordo: a Silvana e a Recepção preferem registrar a retirada na própria Recepção, e o Turmina temia o recebimento só na bancada. O tema é coberto pelo card existente “Implementar protocolo digital de entrega/retirada com autenticação na recepção”. Esta chegada registra apenas o início do trabalho na bancada.

## Decisions

1. **`caso_etapa` é a fonte do histórico, e `etapaAtual` é o cache.** Toda transição grava ou atualiza `ApCasoEtapa` e, na mesma transação, atualiza `etapaAtual`, `etapaAtualDesde` e `status` no caso. Assim, as telas e filtros existentes continuam funcionando sem refatoração ampla.
2. **Sequência por caso com restrição `UNIQUE(caso_numero, sequencia)`.** Um retorno à mesma etapa cria uma nova ocorrência e não reaproveita a anterior, conforme `04-modelo-dados.md`.
3. **Chegada idempotente e com guarda de estado.** Só é aceita chegada de uma ocorrência `PENDENTE` de `MACROSCOPIA`.
   - Caso `DEVOLVIDO` ou `CANCELADO`: HTTP 409.
   - Ocorrência já `EM_ANDAMENTO` pelo mesmo usuário: devolve o estado atual sem duplicar evento.
   - Ocorrência já `EM_ANDAMENTO` por outro usuário: devolve 200 e informa quem assumiu, sem bloquear. A ata de 28/10 dispensou travas de edição concorrente.
4. **Leitura do código na bancada.** A busca aceita o número interno (com ou sem o sufixo da amostra), o código do item de material e a etiqueta AGHU de 9 ou 10 dígitos. A etiqueta AGHU usa a mesma leitura da Recepção (`_extrair_codigo_e_amostra` mais o *fallback* de prefixo literal de 7 dígitos, hoje em `ReceptionController.ler_solicitacao`), extraída para um *helper* compartilhado em vez de copiada.
5. **Ordenação por data de solicitação.** O desempate entre casos de mesma urgência usa a data da solicitação no AGHU, e não a data de entrada no sistema. Casos de Congelação não entram nesta fila (têm etapa própria).
6. **Fila calculada no banco.** A consulta parte de `ap_casos_etapa` (etapa `MACROSCOPIA`, sem `concluida_em`) com *join* em `ap_casos`. Ela não chama `_caso_payload` por caso, porque montar o payload completo de cada caso é caro para uma lista.
7. **Backfill idempotente, com regra única.** A função `etapas_para_backfill` (`src/helpers/caso_etapa_helper.py`) é usada pela migração, por `seed_demo_state` e pela sincronização do startup. Ela parte do array `etapas` do payload, quando existe, e senão cria a ocorrência `RECEPCAO` concluída e a da etapa atual. Caso `DEVOLVIDO` ou `CANCELADO` não fica com ocorrência ativa: a ocorrência que seria `PENDENTE` ou `EM_ANDAMENTO` é gravada como `DISPENSADA`, com observação padronizada. Assim fica registrado onde o caso parou, sem que ele entre em fila (revisão do card M2 em 07/12). Casos que já têm ocorrências são ignorados.
8. **`etapas` sai do payload JSON do caso.** O provider da Recepção grava as sequências ausentes em `ap_casos_etapa` ao salvar o caso e lê a tabela ao montar o detalhe, mantendo o shape `CasoEtapa` do Vue. A confirmação de entrada não precisou mudar.
9. **Provider de etapas compartilhado.** `CasoEtapaProviderInterface` concentra a fila por etapa (uma consulta com *join*), a ocorrência ativa e a transição condicional `PENDENTE → EM_ANDAMENTO` (`UPDATE … WHERE status = 'PENDENTE'`), que resolve chegadas concorrentes sem trava.
10. **Bancos de desenvolvimento.** Em `development` e `test`, as tabelas vêm de `create_all`; a inicialização chama `sincronizar_casos_legados()` para criar ocorrências de casos gravados antes da tabela. Em produção, o backfill é o da migração. As três entradas usam a mesma função da decisão 7.
11. **Regularização de caso devolvido.** Fora deste change. A reabertura na Recepção continua como está, e a nova ocorrência de Macroscopia vem com `add-macroscopy-return-flow` (M6). Até lá, um caso antigo que estava devolvido e foi regularizado não volta à fila.

11. **Busca e “Somente urgentes” na própria tela** (09/12, recurso comum com PT-0003). A fila do setor é pequena e já vem inteira do servidor; filtrar no navegador evita novos parâmetros em `/fila` e preserva a ordem do servidor. A data da solicitação aparece sob o caso, e o tempo na etapa, sob a situação: a coluna “Solicitação” saiu, e a tabela cabe em 1024 px com o menu lateral aberto. O componente é `FilaSetor.vue`, comum às duas bancadas.

## Risks / Trade-offs

- **Dados de entrada da fila dependem da Recepção.** A fila não corrige classificações da Recepção.
  - **Revisão:** o PR #9 reconhece a Revisão pela palavra REVISAO em `descricao_material` (69 linhas no CSV real). É uma heurística provisória: se o SAP indicar outro critério, revisões podem voltar a cair na fila como HP.
  - **HP derivado de Congelação:** continua entrando na Macroscopia (ver Non-Goals).
- **Helper compartilhado em módulo da Dupla A.** Extrair a leitura da etiqueta mexe em `reception_controller.py`. Os testes da Recepção (`771982001`, `0771982001`, `7712390005`) precisam continuar passando.
- **Casos cancelados.** O HP recebido só é cancelado pelo caso inteiro (`/api/ap/casos/cancelamento`, status `CANCELADO`). A fila exclui `CANCELADO` e não lê o status do AGHU.
- **Filtro no navegador.** Se a fila crescer a ponto de exigir paginação no servidor, busca e urgência passam a ser parâmetros de `GET /fila`; a interface não muda.
- **Domínio de status compartilhado.** O status `DISPENSADA` existe no domínio de `caso_etapa`, mas o `04-modelo-dados.md` não define o seu significado. A revisão do Matheus sugere não usá-lo para interrupções. A definição fica para o change de retornos (`add-macroscopy-return-flow`), combinada com as Duplas A e C.

## Migration Plan

1. Confirmar com `alembic heads` que o *head* do `master` é `f24b8f67c2d1` (conferido em 07/12 no `master` `c01952b`).
2. Criar a migração de `ap_casos_etapa` com *backfill* idempotente.
3. Publicar o backend e o frontend juntos. O *rollback* é o *downgrade* da migração, que remove a tabela sem perda, porque `etapaAtual` continua no `payload`.

## Open Questions

- O perfil amplo de técnico (28/10: macroscopia, processamento e congelação com o mesmo perfil) deve receber `macroscopia:registrar` e `macroscopia:concluir`?
- Respondida em 18/11: a macro é feita por técnicos (biópsias simples) e residentes (peças com suspeita de câncer), e tudo passa pelo staff.
