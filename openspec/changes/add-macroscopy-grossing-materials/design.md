## Context

A Recepção cria as amostras-raiz em `ap_itens_material` na confirmação de entrada e não grava mais itens depois disso. O registro da macroscopia (`add-macroscopy-record`) já indexa a descrição pelo `codigo` do item da amostra. Os cassetes entram como filhos desse item.

## Goals / Non-Goals

**Goals:**

- Árvore amostra → cassete rastreável desde a macroscopia.
- Rótulos e contagens iguais aos da prática do SAP.
- Colorações especiais de cada cassete disponíveis para o Processamento.

**Non-Goals:**

- Lâminas, que são do Processamento (`add-technical-processing`).
- Etiquetas de cassete.

## Decisions

1. **Cassete = bloco.** O cassete registrado na macroscopia é o mesmo item que vira bloco de parafina. O Processamento atualiza o status desse item em vez de criar outro.
2. **Rótulo sugerido em sequência no caso, editável.** O sistema propõe a letra seguinte à maior usada no caso (A … Z, AA …). O usuário subdivide renomeando `B` para `B1` e acrescentando `B2`, `B3`. Valem três regras:
   - o rótulo é único no caso;
   - cada letra pertence a uma só amostra;
   - `B` e `B1` não convivem.

   A notação composta da planilha não é digitada.
3. **“Vários” como marcação própria.** `quantidadeFragmentos` fica nulo e `fragmentosVarios` verdadeiro. Mandar os dois responde 422. Os totais mostram “vários” ou “N fragmentos + vários” e nunca inventam um número.
4. **Fragmentos obrigatórios só na conclusão.** O atalho cria cassetes sem fragmentos, e a conclusão cobra “Informe os fragmentos do cassete A.”.
5. **Colorações por código do catálogo.** Não há texto livre: a TI criticou o texto livre em 11/11, porque impede relatórios. O código (ex.: `GIEMSA`) é o mesmo que o Processamento grava em `coloracao` da lâmina. A H&E não é registrada, e enviá-la responde 422 com explicação.
6. **Escrita imediata, fora do rascunho versionado.** Cada operação de cassete é uma transação curta, auditada (`MACROSCOPIA_CASSETE_*`), que devolve a lista atualizada. A justificativa de amostra sem cassete fica no rascunho, junto da descrição da amostra.
7. **Imutabilidade por ocorrência.** Cada cassete guarda a ocorrência de Macroscopia em que nasceu. Só os cassetes da ocorrência em andamento podem mudar. Depois da conclusão, qualquer operação responde 409.
8. **Retrato na conclusão.** O registro concluído guarda, em cada amostra, os cassetes daquela ocorrência. O texto do laudo e o detalhe do caso vêm desse retrato, que não muda depois.
9. **Remoção lógica.** `DELETE` grava `removidoEm` e `removidoPor` no item. O item sai da árvore e da lista, e o código não é reaproveitado.
10. **Código pelo maior número em uso, comum a cassetes e lâminas** (09/12, recurso comum com PT-0010). `item_material_helper.proximo_codigo` devolve `<número>-C<n>` com `n` = maior sufixo já usado no caso + 1, removidos incluídos. Códigos fora do padrão (blocos e lâminas da carga de demonstração, como `HP-0005/26-A`) ficam fora da conta. A contagem de itens, usada antes, repetiria um código se a numeração tivesse lacunas.
11. **Gravação concorrente refeita** (HC5 RNF005). Se outra gravação já usou o código calculado, a chave primária recusa o `flush`; `EtapaSetorController._com_codigo_unico` desfaz a tentativa e repete a operação inteira até 5 vezes, e só então responde 409. É o mesmo padrão do vínculo de IHQ na Recepção. A colisão aparece antes do *commit* da auditoria, então a tentativa desfeita não deixa registro.

## Risks / Trade-offs

- **Lista de colorações provisória.** Pode faltar alguma coloração usada. Mitigação: o catálogo é uma constante única no backend, e o frontend recebe a lista do backend. O mock e os nomes na árvore usam uma cópia em `constants/ap.ts`.
- **Corrida na criação.** Duas criações simultâneas podem calcular o mesmo código. A segunda é refeita com o código seguinte (decisão 11); o 409 só aparece depois de 5 colisões seguidas.
- **Descrição do AGHU vazia.** O primeiro cassete fica sem descrição pré-preenchida.

## Open Questions

- Qual é a lista oficial de colorações, com nome e código? (Jaque e Silvana ficaram de enviar em 18/11.)
- Existe um limite de fragmentos por cassete que o sistema deva alertar?
