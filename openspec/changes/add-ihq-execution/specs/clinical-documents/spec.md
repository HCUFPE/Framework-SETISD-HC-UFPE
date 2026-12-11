## ADDED Requirements

### Requirement: Módulo genérico de documentos clínicos
O sistema SHALL manter uma tabela genérica `ap_documentos` e um roteador protegido por padrão (`/api/ap/documentos`) desacoplado de módulos específicos, permitindo listar e baixar documentos anexados a casos, rodadas de IHQ, complementos ou etapas externas apenas para perfis com `documentos:consultar`, com `Cache-Control: no-store` e sem exclusão física (`removido_em`).

#### Scenario: Acesso autorizado e negado a documentos
- **WHEN** um usuário com `documentos:consultar` (`ihq`, `residente`, `patologista` ou `admin`) consulta `GET /api/ap/documentos`
- **THEN** o servidor responde 200
- **AND** usuários sem `documentos:consultar` (como `recepcionista` e `arquivo`) recebem 403
