## Why

A não conformidade pode ser identificada em qualquer etapa, e não só na recepção:

- **HC5 RF011:** pede o registro com motivo padronizado e a devolução do material à origem em qualquer etapa.
- **HC5 RF012:** pede encaminhamentos e retornos a setores anteriores para ajustes.

O feedback do SAP sobre o BPMN (HC4) lista os retornos que envolvem a Macroscopia:

- **Macroscopia → Recepção**, por erros, como falta ou inversão de peças detectada na bancada.
- **Microscopia → Macroscopia**, para revisão da peça, quando o diagnóstico não fecha.

As reuniões definiram a regra:

- **11/11:** o Barioni separou os **retornos técnicos** (novo corte, nova coloração, revisão da peça) dos **retornos por erro** (a macro percebe que uma peça descrita não veio). O Turmina explicou que, se falta um frasco, a amostra volta com a mesma solicitação e o histórico da rejeição é mantido; se o exame é cancelado, gera-se uma nova solicitação. A lista de motivos deve ser fechada, com “Outros” abrindo um texto livre.
- **18/11:** o AGHU só permite devolver até a macro **salvar** algo no exame. Antes disso, a Recepção cancela o recebimento no AGHU (o exame volta para “coletado”) e a solicitação continua a mesma. Depois, o exame é cancelado e é aberta uma nova solicitação. O número interno cancelado fica marcado como cancelado e não é reaproveitado.
- **04/12:** “a gente não devolve a peça” quando ela já está em processamento. A lista de motivos é fechada, com um campo aberto se o motivo não estiver na lista. Correções de texto da macro são feitas pelo residente ou pelo staff (ou devolvidas ao técnico), com registro de quem, o quê e quando.

O endpoint de não conformidade com contexto `CASO` já existe na Recepção e já é concedido ao perfil de Macroscopia (`recepcao:registrar_nao_conformidade`). Ele move o caso para `DEVOLVIDO` e guarda `statusCasoAnterior`. Ao regularizar, a Recepção devolve o caso a esse status e registra o evento `FLUXO_REABERTO`, sem criar nova ocorrência de etapa. Essa regra está registrada como provisória em `openspec/specs/rejected-sample-reopening/spec.md` (“será revisada junto com a implementação do módulo de macroscopia”), e cabe a este change revisá-la.

O cancelamento do caso inteiro (`/api/ap/casos/cancelamento`, status `CANCELADO`) já existe. O HP recebido não tem cancelamento “por exame”: cancelá-lo significa cancelar o caso.

## What Changes

- **Não conformidade a partir da bancada** (`POST /api/ap/macroscopia/nao-conformidades`, exige `macroscopia:registrar`). Botão “Não conformidade” em `MacroscopiaCaso.vue`, com um modal próprio (`NaoConformidadeBancada.vue`). O modal da Recepção depende dos contextos da conferência, então não foi reaproveitado.
  - Os motivos são um subconjunto da lista padronizada da Recepção, com a mesma codificação (ex.: quantidade ou numeração de frascos divergente, peças não descritas, lateralidade divergente, “Outros”). Os motivos próprios da bancada (peça faltante, peças invertidas) aguardam o SAP. O texto livre só é exigido em “Outros” (422).
  - O usuário responde se a macro já salvou algo no AGHU, e a resposta decide o desfecho:
    - **Não salvou → “Devolver à Recepção (mesma solicitação)”.** O caso fica `DEVOLVIDO` e sai da fila. A devolução aparece em Rejeições e devoluções, aguardando nova amostra. A Recepção cancela o recebimento no AGHU e, quando a amostra voltar, regulariza o caso.
    - **Já salvou → “Cancelar exame (nova solicitação)”.** O caso fica `CANCELADO`, com o motivo, e o novo exame nasce na Recepção com outro número interno. Não há devolução de material (“a gente não devolve a peça”, 04/12).
  - Nos dois casos, a ocorrência de Macroscopia fica `DISPENSADA` com a observação padronizada `DEVOLVIDA_RECEPCAO: …` ou `EXAME_CANCELADO: …`. O rascunho ou o registro existentes são preservados. A não conformidade, o histórico (setor Macroscopia) e a auditoria `MACROSCOPIA_NAO_CONFORMIDADE` são gravados na mesma transação.
- **Regularização de caso devolvido na Macroscopia.** Quando a Recepção regulariza a devolução, o sistema cria uma **nova ocorrência `MACROSCOPIA` `PENDENTE`** (`RETORNO_DEVOLUCAO`) e o caso volta à fila como `RECEBIDO`, aguardando chegada. A regra vale para devoluções cuja ocorrência foi encerrada na própria etapa. A devolução feita pela Recepção continua restaurando o status anterior.
- **Revisão da peça** (`POST /api/ap/macroscopia/revisoes-peca`, exige a nova permissão `macroscopia:solicitar_revisao`, concedida a residente e patologista). Com o caso HP na Microscopia, a ocorrência `MICROSCOPIA` fica `DISPENSADA` (`RETORNO_MACROSCOPIA`) e é aberta uma nova ocorrência `MACROSCOPIA` `PENDENTE` (`REVISAO_PECA`), com motivo e solicitante. O registro e os cassetes anteriores ficam imutáveis. A nova execução gera um novo registro, e as letras dos novos cassetes continuam a sequência do caso. O botão que dispara o retorno é da Dupla C; este change entrega o endpoint e o contrato.
- **Selo do retorno na fila** (`retorno: {codigo, tipo, rotulo, motivo}` no item da fila). O retorno técnico (“Revisão da peça”) é separado do retorno por erro (“Regularizado após devolução”), como o Barioni pediu em 11/11.

## Capabilities

### New Capabilities

- `macroscopy-return-flow`: não conformidade a partir da Macroscopia com os dois desfechos do AGHU, regularização com nova ocorrência e recebimento de retorno para revisão da peça.

### Modified Capabilities

- `sector-access-control`: permissão `macroscopia:solicitar_revisao`.
- `rejected-sample-reopening`: o requisito “Reabertura de caso devolvido” deixa de ser provisório. Um caso devolvido depois da Recepção volta com nova ocorrência da etapa de origem.
- `macroscopy-worklist`: exibe retornos com o tipo (técnico ou erro) e o motivo.

## Impact

- **Backend:**
  - controller e router da Macroscopia;
  - provider de `caso_etapa` (`dispensar_ocorrencia` e observação em `abrir_ocorrencia`), área compartilhada com as Duplas A e C;
  - `reception_controller.py` (Dupla A): a regularização chama `_reabrir_etapa_de_origem`;
  - catálogo de permissões.
  - Não há migração: a observação já existe em `ap_casos_etapa`.
- **Frontend:** `MacroscopiaCaso.vue`, `NaoConformidadeBancada.vue`, `FilaSetor.vue` (selo), store, service HTTP e mock.
- **Dupla C:** o contrato da revisão da peça encerra a ocorrência ativa de Microscopia. Combinar antes do merge.
