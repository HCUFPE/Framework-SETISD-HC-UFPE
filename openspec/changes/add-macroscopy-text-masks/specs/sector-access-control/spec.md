## ADDED Requirements

### Requirement: Permissão de gestão de máscaras

O catálogo SHALL conceder `mascaras:gerenciar` a `COORDENACAO_ADMINISTRADOR`. Os perfis da bancada SHALL consultar só as máscaras ativas, com `macroscopia:registrar`.

#### Scenario: Profissional da macroscopia no cadastro

- **WHEN** uma identidade `PROFISSIONAL_MACROSCOPIA` tenta listar ou criar máscaras no cadastro
- **THEN** o servidor responde 403
