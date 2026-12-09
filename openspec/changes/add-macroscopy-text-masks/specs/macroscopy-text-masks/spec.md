## ADDED Requirements

### Requirement: Cadastro auditado de máscaras

O sistema SHALL permitir a usuários com `mascaras:gerenciar` criar, editar e desativar máscaras de texto por tipo de material, registrando cada alteração na auditoria com a categoria `CONFIGURACAO`. Máscaras SHALL NOT ser excluídas fisicamente.

#### Scenario: Desativar máscara

- **WHEN** a coordenação desativa uma máscara
- **THEN** ela deixa de aparecer no seletor
- **AND** os registros que a usaram continuam íntegros

### Requirement: Lacunas na máscara

Uma máscara SHALL poder conter lacunas de texto livre e de escolha entre opções. Ao aplicá-la, o sistema SHALL pedir o valor de cada lacuna e montar o texto.

#### Scenario: Máscara com medida

- **WHEN** o profissional aplica uma máscara com a lacuna `{{tamanho}}` e informa “2,0 cm”
- **THEN** a descrição da amostra recebe o texto com “2,0 cm” no lugar da lacuna

### Requirement: Aplicação editável no registro

A aplicação de uma máscara SHALL copiar o texto montado para a descrição da amostra, que permanece livremente editável sem alterar a máscara.

#### Scenario: Ajuste do texto aplicado

- **WHEN** o profissional aplica uma máscara e edita o texto
- **THEN** o registro guarda o texto editado
- **AND** a máscara original permanece inalterada
