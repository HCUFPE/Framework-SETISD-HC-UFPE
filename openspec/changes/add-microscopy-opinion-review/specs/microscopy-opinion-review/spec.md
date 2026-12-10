## ADDED Requirements

### Requirement: Rascunho do parecer preliminar
O residente com `microscopia:registrar_parecer` SHALL poder salvar o rascunho do parecer preliminar de um caso HP em `EM_MICROSCOPIA` na etapa Microscopia, mesmo vazio ou incompleto, e recuperá-lo depois. O rascunho SHALL NOT avançar o caso. Enquanto houver uma versão enviada aguardando revisão ou aprovada, o parecer SHALL NOT ser editado.

#### Scenario: Rascunho incompleto recuperado
- **WHEN** o residente salva "Fragmentos de mucosa" como rascunho e depois consulta o parecer
- **THEN** o texto é retornado com status `RASCUNHO` e o caso continua em `EM_MICROSCOPIA`

#### Scenario: Edição após o envio
- **WHEN** o residente tenta salvar o rascunho de um parecer já enviado
- **THEN** o servidor responde 409

### Requirement: Envio do parecer para revisão
O envio SHALL exigir que o caso seja HP, esteja em `EM_MICROSCOPIA` na etapa Microscopia e que o texto do parecer não seja vazio nem só espaços. Ao enviar, o sistema SHALL:
- registrar o autor a partir da sessão e a data/hora;
- mudar o parecer para `EM_REVISAO`;
- concluir a ocorrência `MICROSCOPIA`;
- abrir a ocorrência `APROVACAO` e mudar o caso para `AGUARDANDO_APROVACAO`;
- gravar evento no histórico e registro em `audit_logs`.

#### Scenario: Envio válido
- **WHEN** o residente envia um parecer preenchido
- **THEN** o caso fica `AGUARDANDO_APROVACAO` na etapa Aprovação, com a Microscopia concluída e a Aprovação aberta

#### Scenario: Envio vazio
- **WHEN** o residente envia um parecer vazio ou só com espaços
- **THEN** o servidor responde 422 e o caso não avança

#### Scenario: Caso fora da Microscopia
- **WHEN** o residente envia o parecer de um caso que ainda está na Macroscopia
- **THEN** o servidor responde 409 com mensagem que indica o status exigido

### Requirement: Fila de aprovação do patologista
O sistema SHALL listar ao patologista com `microscopia:revisar_parecer` os casos HP em `AGUARDANDO_APROVACAO` na etapa Aprovação. A fila SHALL trazer primeiro os urgentes e, em cada grupo, os mais antigos na etapa. Cada item SHALL ter os mesmos campos da fila da Microscopia.

#### Scenario: Caso enviado entra na fila
- **WHEN** um parecer é enviado para revisão
- **THEN** o caso aparece na fila de aprovação e sai da fila da Microscopia

### Requirement: Devolução do parecer ao residente
O patologista SHALL poder devolver um parecer em revisão informando um motivo obrigatório. A devolução SHALL:
- preservar a versão devolvida com status `DEVOLVIDO`, motivo, patologista e data/hora;
- concluir a ocorrência `APROVACAO` e abrir nova ocorrência `MICROSCOPIA`;
- levar o caso de volta a `EM_MICROSCOPIA`, sem usar o status de caso `DEVOLVIDO`.

#### Scenario: Devolução sem motivo
- **WHEN** o patologista devolve o parecer sem motivo ou só com espaços
- **THEN** o servidor responde 422 e nada muda

#### Scenario: Devolução válida
- **WHEN** o patologista devolve o parecer com motivo
- **THEN** o caso volta a `EM_MICROSCOPIA` e à fila da Microscopia, e a versão devolvida guarda motivo, patologista e data/hora

### Requirement: Versões do parecer no reenvio
Depois de uma devolução, a correção do residente SHALL criar uma nova versão (versão + 1, apontando para a devolvida em `versao_anterior_id`). No envio da nova versão, a devolvida SHALL passar a `SUBSTITUIDO`. Nenhuma versão SHALL ser apagada.

#### Scenario: Reenvio
- **WHEN** o residente reenvia um parecer devolvido
- **THEN** existe a versão 2 em `EM_REVISAO`, que aponta para a versão 1, e a versão 1 fica `SUBSTITUIDO` com o motivo da devolução preservado

### Requirement: Aprovação conclui o caso
O patologista SHALL poder aprovar um parecer em revisão. A aprovação SHALL:
- registrar o patologista e a data/hora no parecer, que passa a `APROVADO` e é o laudo do caso;
- concluir a ocorrência `APROVACAO` com data/hora e abrir `ARQUIVO` via `proxima_etapa`;
- mudar o caso explicitamente para `LAUDO_CONCLUIDO`;
- gravar o evento "Laudo concluído" e o registro em `audit_logs`.

A aprovação SHALL NOT representar liberação no AGHU.

#### Scenario: Aprovação
- **WHEN** o patologista aprova o parecer em revisão
- **THEN** o caso fica `LAUDO_CONCLUIDO` com a Aprovação concluída e o Arquivo aberto, e sai da fila de aprovação

#### Scenario: Painel conta o caso concluído
- **WHEN** um caso é aprovado hoje
- **THEN** o Painel da Coordenação o conta em "concluídos hoje" e não o mostra como ativo na Aprovação

### Requirement: Transições válidas e ações concorrentes
Toda transição SHALL ser validada no servidor. Uma ação fora do estado esperado SHALL receber 409 com mensagem clara. Quando duas ações disputam a mesma transição, só uma SHALL vencer. O caso SHALL NOT avançar se a persistência ou a auditoria falharem.

#### Scenario: Ação repetida
- **WHEN** o patologista aprova um parecer já aprovado, ou devolve um parecer que não está em revisão
- **THEN** o servidor responde 409

### Requirement: Autorização do parecer e da revisão
Salvar e enviar o parecer SHALL exigir `microscopia:registrar_parecer`. Listar a fila de aprovação, devolver e aprovar SHALL exigir `microscopia:revisar_parecer`. Consultar o parecer SHALL exigir `microscopia:consultar`. Toda ação SHALL exigir autenticação.

#### Scenario: Residente tenta aprovar
- **WHEN** o residente chama a aprovação ou a devolução
- **THEN** o servidor responde 403

#### Scenario: Administrador e perfil combinado
- **WHEN** a coordenação/administrador, inclusive com perfil combinado, chama a aprovação ou a devolução
- **THEN** o servidor responde 403 e o caso continua aguardando aprovação

#### Scenario: Sem autenticação
- **WHEN** a requisição não traz token válido
- **THEN** o servidor responde 401
