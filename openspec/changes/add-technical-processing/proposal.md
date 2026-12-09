## Why

Na reunião de 04/12, o HC pediu que, até a apresentação, o caso percorra o fluxo completo sem retornos: recepção, macroscopia, cassetes, **processamento**, microscopia, laudo e arquivo. O HC também aceitou um padrão único e simples de registro por etapa.

Em 18/11, o Turmina e a Jaque descreveram o Processamento técnico como uma etapa simples:

- recebe os cassetes vindos da macro (a quantidade de blocos vem da macro);
- gera as lâminas de cada cassete: uma por padrão (H&E) e uma a mais por coloração especial indicada na macro;
- pode gerar uma lâmina nova quando necessário;
- encaminha à Microscopia;
- não tem laudo.

O HC4 (item 4) e o HC6 mostram o Processamento entre a Macroscopia e a Microscopia. O HC5 pede fila por setor com as urgências no topo (RF010) e registro da etapa com data/hora e responsável (RF009). Sem este change, o caso para em `PROCESSAMENTO` e nunca chega à fila da Microscopia (Dupla C).

## What Changes

- **Permissões:** `processamento:registrar` e `processamento:concluir`, concedidas a `TECNICO_PROCESSAMENTO`.
- **Base comum das bancadas.** Fila, leitura do código e chegada saem do controller da Macroscopia para `EtapaSetorController`, com a etapa como parâmetro. A Macroscopia passa a herdar dele, sem mudança de comportamento.
- **Endpoints** (`/api/ap/processamento`). O número interno tem barra, então vai no corpo ou na *query*, como na Macroscopia:
  - `GET /fila` e `POST /chegadas` (exigem `processamento:registrar`). A chegada aceita o número interno, o código de um cassete ou lâmina e a etiqueta AGHU, e registra o evento `ETAPA_RECEBIDA`.
  - `GET /bancada?numero=`: caso, dados da macro (rota, tipo de material, sobra), cassetes e lâminas.
  - `POST /laminas/sugeridas`, `POST /laminas` e `DELETE /laminas?numero=&codigo=`.
  - `POST /conclusao` (exige `processamento:concluir`).
- **Lâminas por cassete.** Cada lâmina é um `ApItemMaterial` do tipo `LAMINA`, filho do cassete, com:
  - código opaco `<número>-L<n>`, nunca reaproveitado;
  - rótulo `A.1`, `A.2`, `B1.1` (cassete e ordem no cassete);
  - `coloracao` em código (`HE`, `GIEMSA`…), o mesmo catálogo da macro;
  - a ocorrência de Processamento em que foi criada.

  A sugestão cria uma H&E por cassete e uma lâmina por coloração especial anotada na macro, só para cassetes ainda sem lâmina. O técnico pode acrescentar ou remover lâminas (remoção lógica) antes de concluir.
- **Conclusão:**
  - exige ao menos uma lâmina por cassete (422 indicando o cassete);
  - fecha a ocorrência `PROCESSAMENTO` e abre `MICROSCOPIA` `PENDENTE`, com `status = "EM_MICROSCOPIA"`;
  - grava o registro da etapa no caso (aba Processamento), o evento `PROCESSAMENTO_CONCLUIDO` e a auditoria, na mesma transação.
- **Telas** `/processamento` (fila) e `/processamento/<número>` (bancada), com menu próprio. A fila e o cabeçalho viram componentes comuns às duas bancadas (`FilaSetor.vue`, `CabecalhoBancada.vue`). A árvore do detalhe mostra amostra → cassete → lâmina, com a coloração.

## Capabilities

### New Capabilities

- `technical-processing`: fila, chegada, geração de lâminas por cassete e conclusão do Processamento técnico, com encaminhamento à Microscopia.

### Modified Capabilities

- `sector-access-control`: permissões do Processamento.
- `case-detail`: lâminas na árvore e registro do Processamento na aba da etapa.

## Impact

- **Backend:**
  - novos `etapa_setor_controller.py`, `processamento_controller.py`, router, schemas, helper e provider de lâminas;
  - `macroscopia_controller.py` passa a herdar da base;
  - catálogo de permissões e `main.py` (área compartilhada).
  - Sem tabela nova nem migração: as lâminas ficam em `ap_itens_material` e o registro da etapa no `payload` do caso.
- **Frontend:** telas, store, service (HTTP e mock), rota e menu (área compartilhada); `ArvoreMateriais.vue` e `constants/ap.ts` (Dupla C).
- **Dupla C:** o caso passa a chegar à fila da Microscopia em `EM_MICROSCOPIA`, com cassetes e lâminas reais. Avisar a Dupla C antes do merge.
- **Fora do escopo:** subetapas detalhadas, Citopatológico, IHQ, retornos técnicos da Microscopia e etiquetas de lâmina.
