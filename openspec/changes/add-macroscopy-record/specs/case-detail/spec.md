## ADDED Requirements

### Requirement: Registro de macroscopia no detalhe do caso

O detalhe do caso SHALL exibir, na aba Macroscopia, cada registro concluído com a descrição de cada amostra, o texto consolidado, o responsável e a data/hora. Os rascunhos SHALL NOT aparecer como registro concluído.

#### Scenario: Caso com macroscopia concluída

- **WHEN** um usuário com `casos:consultar` abre um caso cuja macroscopia foi concluída
- **THEN** a aba Macroscopia mostra a descrição de cada amostra, com o responsável e a data/hora
