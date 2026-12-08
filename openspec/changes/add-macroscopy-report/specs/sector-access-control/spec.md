## ADDED Requirements

### Requirement: Permissão de correção do laudo macroscópico

O catálogo SHALL conceder `macroscopia:corrigir_laudo` a `PROFISSIONAL_MACROSCOPIA`, `MEDICO_RESIDENTE` e `PATOLOGISTA_PRECEPTOR` (04/12: técnico, residente e staff corrigem o texto, com registro de quem, o quê e quando).

#### Scenario: Recepção sem a permissão

- **WHEN** uma identidade com perfil `RECEPCIONISTA` tenta corrigir o laudo
- **THEN** o servidor responde 403
