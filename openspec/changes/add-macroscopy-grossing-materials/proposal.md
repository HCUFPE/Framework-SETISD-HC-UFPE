## Why

Na macroscopia, cada amostra é clivada em fragmentos acondicionados em cassetes, que dão origem aos blocos de parafina do Processamento técnico. Hoje isso é anotado à mão na ficha e na planilha HC2. A coluna “Nº Fragmentos” usa uma notação como `A1-A2=01B1-B2=03`, que junta cassete e quantidade de fragmentos.

As reuniões definiram a prática do SAP:

- **18/11:**
  - as letras seguem a ordem do caso inteiro: se a amostra 1 gerou os cassetes A e B, a amostra 2 começa em C;
  - um mesmo cassete pode ser subdividido (`B1` a `B8`);
  - cada cassete tem a sua descrição;
  - a quantidade de fragmentos é registrada de 1 a 10, ou como “Vários” quando passa de 10;
  - há cerca de 20 colorações, que não mudam. A H&E é implícita. Uma coloração especial gera uma lâmina a mais no Processamento e é anotada na macro.
- **11/11:** a árvore amostra → cassete → lâmina foi elogiada. Em biópsias, cada frasco costuma gerar um bloco.
- **04/12:** “dividi em cassete, registrei o código em cassete” faz parte do fluxo mínimo pedido para a apresentação.

O `02-requisitos.md` pede o registro dos materiais produzidos (RF019). O `04-modelo-dados.md` determina que os cassetes sejam itens-filhos da amostra em `item_material`, e não texto livre.

## What Changes

- **Cassetes por amostra.** Os endpoints exigem `macroscopia:registrar`. O número interno tem barra, então vai no corpo ou na *query*, como no registro:
  - `POST /api/ap/macroscopia/cassetes` cria um cassete;
  - `PUT /api/ap/macroscopia/cassetes` altera um cassete;
  - `DELETE /api/ap/macroscopia/cassetes?numero=&codigo=` remove um cassete;
  - `POST /api/ap/macroscopia/cassetes/por-amostra` executa o atalho.
- **Cada cassete é um `ApItemMaterial` do tipo `BLOCO`, filho do item da amostra.** Ele tem:
  - código interno opaco (`<número>-C<n>`), nunca reaproveitado;
  - **rótulo** sugerido na sequência do caso (A, B, C…), editável, único no caso e com subdivisão opcional (B1, B2…);
  - **fragmentos**: de 1 a 10 ou “Vários”;
  - **descrição**: o primeiro cassete de cada amostra herda a descrição do material no AGHU;
  - **colorações especiais** do catálogo (códigos como `GIEMSA`; a H&E é implícita);
  - a ocorrência de Macroscopia em que foi criado.
- **Atalho “um cassete por amostra”:** cria um cassete para cada amostra que ainda não tem nenhum e é idempotente.
- **Catálogo provisório de colorações:** uma constante única (`src/helpers/clivagem_helper.py`) até a lista oficial do SAP. A bancada recebe o catálogo do backend.
- **Consistência com o registro.** A conclusão passa a exigir, por amostra, ao menos um cassete com fragmentos informados ou uma justificativa (material todo em fixador ou insuficiente). O texto do laudo e o detalhe mostram os cassetes de cada amostra e o total (“3 cassetes · 5 fragmentos + vários”).
- **Edição só antes da conclusão.** Enquanto a etapa está em andamento, a remoção é lógica (`removidoEm`, sem `DELETE` físico). Depois da conclusão, criar, alterar ou remover cassetes responde 409.
- **Tela.** A seção “Clivagem” em `MacroscopiaCaso.vue` traz um bloco por amostra, com os cassetes gravados na hora. A árvore do detalhe (`ArvoreMateriais.vue`) mostra “Cassete A”, os fragmentos, as colorações e a descrição.
- **Ficha.** Não é reimpressa: em 11/11, a Silvana decidiu que a ficha só é impressa na recepção.

## Capabilities

### New Capabilities

- `macroscopy-grossing-materials`: cassetes como itens-filhos das amostras, com rótulo na sequência do caso, fragmentos, descrição e colorações especiais, e imutáveis depois da conclusão.

### Modified Capabilities

- `macroscopy-record`: a conclusão exige a clivagem registrada ou justificada, e o texto do laudo inclui os cassetes.
- `case-detail`: a árvore de materiais mostra os cassetes com fragmentos e colorações.

## Impact

- **Backend:**
  - `macroscopia_controller.py` e `macroscopia_sqlite_provider.py`, com escrita em `ap_itens_material`;
  - helper `clivagem_helper.py`;
  - `reception_sqlite_provider.py` (Dupla A) deixa os itens removidos fora da árvore.
  - Não há tabela nova nem migração: o `payload` do item ganha `rotulo`, `quantidadeFragmentos`, `fragmentosVarios`, `descricao`, `coloracoesEspeciais`, `ocorrenciaMacroscopiaId` e `removidoEm`.
- **Frontend:**
  - `ClivagemMacroscopia.vue` e `CasseteLinha.vue`;
  - store e service (HTTP e mock);
  - `ArvoreMateriais.vue` e `constants/ap.ts` (área compartilhada, com revisão cruzada).
- **Processamento técnico (`add-technical-processing`):** lê as colorações de cada cassete pelo mesmo código para gerar as lâminas.
- **Fora do escopo:** etiquetas de cassete e de lâmina.
