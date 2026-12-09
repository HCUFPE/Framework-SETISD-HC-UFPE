## MODIFIED Requirements

### Requirement: Aba Materiais
A aba Materiais SHALL exibir a árvore de materiais do caso (amostra, bloco ou cell-block e lâmina), com código, rótulo, data e hora e responsável de cada item, e o total por tipo de item. O cassete da macroscopia SHALL aparecer como bloco (“Cassete A”), com fragmentos, colorações especiais e descrição, e a lâmina do Processamento como “Lâmina A.1” com a coloração. Itens removidos logicamente NÃO SHALL aparecer.

#### Scenario: Caso com blocos e lâminas
- **WHEN** o caso tem uma amostra com dois blocos e três lâminas
- **THEN** a árvore mostra os itens aninhados e o total "1 amostra · 2 blocos · 3 lâminas"

#### Scenario: Lâminas do Processamento
- **WHEN** o Processamento gerou `A.1` (H&E) e `A.2` (Giemsa) para o cassete `A`
- **THEN** a árvore mostra as duas lâminas sob o cassete `A`, com a coloração de cada uma
