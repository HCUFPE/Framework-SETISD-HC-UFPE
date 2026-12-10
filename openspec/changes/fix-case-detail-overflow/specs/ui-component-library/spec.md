## MODIFIED Requirements

### Requirement: Abas
O sistema SHALL oferecer abas que exibem um painel por vez, indicam a aba ativa, permitem trocar de aba por clique e pelas setas do teclado e podem exibir um contador ao lado do rótulo.

#### Scenario: Troca por clique
- **WHEN** o usuário clica na aba "Histórico"
- **THEN** a aba "Histórico" fica ativa e seu painel é exibido no lugar do anterior

#### Scenario: Troca por teclado
- **WHEN** uma aba tem foco e o usuário pressiona a seta para a direita
- **THEN** a próxima aba recebe foco e fica ativa

#### Scenario: Abas além da largura disponível
- **WHEN** as abas não cabem na largura da faixa
- **THEN** a borda do lado com abas ocultas aparece esmaecida e setas nas extremidades permitem rolar a faixa
- **AND** a aba ativa é trazida para a área visível sempre que muda, por clique ou pelo teclado
- **AND** as setas não entram na ordem de tabulação
