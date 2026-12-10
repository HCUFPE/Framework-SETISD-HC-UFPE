## MODIFIED Requirements

### Requirement: Vínculo opcional de ocorrência a exame de IHQ
A tabela `ap_casos_etapa` SHALL possuir a coluna opcional `codigo_interno_ihq` (FK `ap_exames_ihq.codigo_interno`, indexada) para identificar individualmente ocorrências da etapa `IHQ` em casos com múltiplos exames IHQ, preservando `observacao` exclusiva para os códigos padronizados de `caso_etapa_helper.RETORNOS`.

#### Scenario: Duas IHQs simultâneas no mesmo caso
- **WHEN** duas IHQs ativas do mesmo caso são assumidas na bancada de IHQ
- **THEN** cada uma gera sua própria ocorrência `IHQ` com o respectivo `codigo_interno_ihq`, permitindo consultar e encerrar uma ocorrência sem afetar a outra
