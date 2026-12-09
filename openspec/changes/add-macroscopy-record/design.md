## Context

A chegada na bancada já cria a ocorrência `EM_ANDAMENTO` (change `add-macroscopy-worklist`). O detalhe do caso exibe registros de etapa no formato `{ etapa, titulo, campos[], texto, responsavel, registradoEm }`, hoje vindos das fixtures. As amostras do caso e a descrição de cada uma já existem em `ApItemMaterial`, criadas no recebimento.

## Goals / Non-Goals

**Goals:**

- Substituir as colunas de macroscopia da planilha HC2 por um registro estruturado.
- Registrar a macro amostra por amostra, para a conferência na Microscopia.
- Impedir a conclusão incompleta e permitir rascunho.
- Guardar o laudo no sistema e oferecer cópia e PDF (RF016).
- Encaminhar automaticamente ao Processamento.

**Non-Goals:**

- Cassetes, fragmentos e coloração especial (`add-macroscopy-grossing-materials`).
- Versões do laudo e correções posteriores com registro de quem, o quê e quando (`add-macroscopy-report`).
- Máscaras de texto (`add-macroscopy-text-masks`). Este change deixa o campo de descrição pronto para recebê-las.
- Aprovação do laudo dentro do sistema. Em 18/11 e 04/12, o SAP explicou que o residente grava e o staff libera no AGHU.
- Registro de peças em congelação, cuja análise macroscópica preliminar pertence à Congelação (HC4 e HC6).

## Decisions

1. **Um registro por ocorrência de etapa.** Uma nova passagem pela Macroscopia, como a revisão da peça pedida pela Microscopia, cria um novo registro vinculado à nova ocorrência. O registro anterior concluído é imutável.
2. **Descrição por amostra, texto consolidado na conclusão.** O sistema guarda a descrição de cada amostra separadamente (para a Microscopia) e gera o texto único do laudo, guardado no sistema. O texto consolidado confirmado é gravado como foi confirmado, mesmo que o responsável o tenha ajustado.
3. **Controle otimista em vez de trava.** A ata de 28/10 arquivou a trava de edição por responsável. O campo `versao` evita a perda silenciosa de dados (HC5 RNF005) sem bloquear a bancada.
4. **Obrigatoriedade definida no backend.** O zod no frontend espelha as regras, mas a validação autoritativa é a do Pydantic na conclusão. Campos obrigatórios nunca ficam ocultos na tela, uma lição do item 2.1 da revisão do PR #9.
5. **Encaminhamento pela configuração de fluxo.** A próxima etapa vem de um mapa por tipo de exame (HP → `PROCESSAMENTO`) centralizado num único módulo, e não de um literal na conclusão. Esse mapa é o mesmo que a Recepção deve usar.
6. **Responsável sempre derivado do token.** O payload não aceita autor.
7. **Laudo guardado no sistema** (decisão D1, tomada pela Dupla B em 08/12, a defender na apresentação). O laudo da macro é registrado e versionado no sistema, para que o profissional não precise alternar com o AGHU. Copiar e imprimir continuam disponíveis (RF016), e o sistema não grava no AGHU (RNF003).
8. **Descrição indexada pelo item da amostra.** Cada descrição é guardada pelo `codigo` do `ApItemMaterial` da amostra (`codigoAmostra`), conforme a revisão do card M4 em 07/12. É o mesmo item que será pai dos cassetes (`add-macroscopy-grossing-materials`). Número e descrição do material vêm do AGHU: `numeroAmostraAghu` do item e, nos itens antigos sem esse campo, a amostra de `solicitacao.amostras` na mesma posição. A carga de demonstração não traz `numeroAmostraAghu`, e a conferência visual mostrou o rótulo do item virando número da amostra.
9. **Projeção no detalhe pelo backend.** O provider da Recepção acrescenta a `registros` os registros concluídos, já no formato `RegistroEtapa`, marcados com `registroMacroscopiaId`. Ao salvar o caso, esses itens não voltam ao JSON, para não duplicar.
10. **Texto do laudo.** O número interno vem na primeira linha e é seguido de um parágrafo por amostra: `Amostra N (DESCRIÇÃO DO AGHU): texto`. A mesma regra existe em `laudo_macroscopia_helper.py` e, para a pré-visualização, em `frontend/src/helpers/laudoMacroscopia.ts`.
11. **Macro da carga de demonstração como registro** (09/12). Os casos HP da demo que já passaram pela Macroscopia guardavam a macro só no `payload`; sem registro, a revisão da peça (409) e a bancada do Processamento não reconheciam a macro concluída. Em `development` e `test`, a inicialização chama `sincronizar_macroscopias_legadas()` antes de `sincronizar_laudos_legados()`: cria o registro `CONCLUIDO` ligado à ocorrência concluída, com o texto original na primeira amostra e no laudo (número interno no topo), e retira a entrada do `payload` para o detalhe não mostrar a macro duas vezes. É idempotente e não toca casos com registro próprio. Os blocos legados não têm fragmentos, então o registro não traz retrato da clivagem, para o resumo não informar uma contagem que não existe. Em produção não há carga demo, e nada muda.

## Risks / Trade-offs

- **Divergência com o AGHU.** Se o residente ou o staff corrigir o texto direto no AGHU, o sistema fica com a versão anterior. Mitigação futura: registrar a correção também no sistema (`add-macroscopy-report`).
- **Estado após a conclusão.** O status `EM_PROCESSAMENTO` é atribuído antes de o Processamento registrar a chegada. A ocorrência `PENDENTE` diferencia “aguardando” de “em andamento”.
- **Campos sujeitos a validação com o SAP.** Peso e medidas ficam opcionais até a validação.
- **Formato do número interno.** O código gera `HP-0001/26`. Em 04/12 foi citado “HP-5001-2026”. O cabeçalho do texto usa o número como o sistema o gera, e a dúvida está em M1.

## Open Questions

- Quais campos são obrigatórios na rotina? A planilha não preenche peso e medidas em biópsias.
- O texto consolidado deve já sugerir “idem” para as demais amostras do AGHU?
