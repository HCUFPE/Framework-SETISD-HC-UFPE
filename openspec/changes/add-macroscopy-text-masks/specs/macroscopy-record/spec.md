## ADDED Requirements

### Requirement: Referência à máscara e lacunas pendentes

A descrição de cada amostra SHALL aceitar a referência opcional `mascaraTextoId`. A conclusão SHALL ser recusada com 422 enquanto a descrição de uma amostra ou o texto do laudo contiver uma lacuna `{{…}}`.

#### Scenario: Lacuna esquecida

- **WHEN** o profissional tenta concluir com “medindo {{tamanho}}” na descrição
- **THEN** o servidor responde 422 pedindo o preenchimento das lacunas da máscara
