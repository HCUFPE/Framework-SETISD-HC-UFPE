## Decisions

1. **Reutilizar não conformidade, devolução e cancelamento existentes.** Não criar um segundo mecanismo. Estender a origem, os motivos e o desfecho.
2. **O usuário informa se a macro já salvou no AGHU** (decisão D6). O sistema não lê o estado de escrita do AGHU (HC5 RNF003). A pergunta fica registrada junto com a não conformidade, para auditoria.
3. **Cada retorno é uma nova ocorrência de etapa** (`case-stage-tracking`). Assim o histórico e o SLA ficam íntegros, e o tempo de retrabalho é mensurável (RF007 de `02-requisitos.md`).
4. **Regularização com nova ocorrência, só para devoluções depois da Recepção.** A Recepção restaura `statusCasoAnterior` (`reception_sqlite_provider.py:438`) para qualquer caso devolvido. A mudança se limita aos casos que têm ocorrência de etapa posterior em `ap_casos_etapa`. A reabertura na própria Recepção continua como está. O `FLUXO_REABERTO` continua sendo registrado, e a nova ocorrência é criada na mesma transação.
5. **Correção de texto não é retorno.** Se o residente ou o staff corrige o texto da macro, isso é uma nova versão do laudo (`add-macroscopy-report`). Só a revisão da peça física volta à fila.
6. **Status `DISPENSADA` com observação padronizada** (decisão D4, provisória). A revisão do Matheus sugere um status próprio (`INTERROMPIDA`) para não confundir com etapas puladas. Criar um status muda o domínio compartilhado de `caso_etapa`, então fica para o acordo com as Duplas A e C. Os indicadores podem separar os casos pela observação.

7. **Endpoint próprio da bancada.** A não conformidade da bancada não passa por `/api/ap/nao-conformidades`. Aquele endpoint é da Recepção e grava setor “Recepção” e devolução sempre. O endpoint da bancada usa os mesmos providers (`adicionar_nao_conformidade`, `adicionar_devolucao`), então os registros aparecem nas mesmas telas.
8. **O cancelamento pela bancada não exige `casos:cancelar`.** É o desfecho da não conformidade, com motivo, histórico e auditoria. Exigir a permissão da coordenação deixaria o desfecho inalcançável para a macro. Fica como pergunta ao SAP.
9. **Observações padronizadas.** `CODIGO: texto`, com os códigos em `caso_etapa_helper.RETORNOS`, que classificam o retorno como técnico ou por erro para a fila e para os indicadores.

## Risks / Trade-offs

- **Resposta errada do usuário sobre o AGHU.** Se o usuário escolher “Devolver” depois de a macro ter salvo, a Recepção não conseguirá cancelar o recebimento no AGHU. Mitigação: texto de ajuda no modal com a regra de 18/11.
- **Dependência da Dupla C** para o gatilho “revisão da peça”. O contrato do evento deve ser acordado antes.
- **Área da Dupla A.** Mudar a reabertura mexe em `reception_controller.py` e `reception_sqlite_provider.py`. Isso pede revisor da Dupla A, e os testes de reabertura em `tests/test_reception_api.py` precisam continuar passando para os casos devolvidos na Recepção.

## Open Questions

- A macro pode cancelar o exame direto da bancada, ou o cancelamento deve passar pela coordenação?

- Quais são os motivos de não conformidade específicos da bancada?
- O status da ocorrência interrompida fica `DISPENSADA` com observação, ou ganha um valor próprio no domínio (D4)?
