# Spec Delta: coordination-dashboard

## ADDED Requirements

### Requirement: Resumo do andamento por etapa
O sistema SHALL oferecer `GET /api/ap/painel/resumo`, somente leitura, com uma linha por etapa (Recepção, Macroscopia, Processamento, Microscopia, Aprovação e Arquivo, nessa ordem, e outras etapas apenas quando tiverem casos ativos). Cada linha SHALL conter casos ativos, casos urgentes, casos acima do prazo padrão, o prazo padrão em horas e o tempo médio e máximo, em minutos, desde a entrada na etapa atual. Um caso SHALL contar como ativo na etapa da sua ocorrência PENDENTE ou EM_ANDAMENTO mais recente em `ap_casos_etapa`, exceto se estiver `DEVOLVIDO`, `CANCELADO` ou `ARQUIVADO`. A entrada na etapa SHALL ser a conclusão da ocorrência anterior do caso ou, na falta dela, o início registrado da ocorrência.

#### Scenario: Contagem por etapa
- **WHEN** há dois casos com ocorrência ativa no Processamento, um deles urgente, e um caso cancelado com ocorrência ativa na Macroscopia
- **THEN** a linha do Processamento mostra 2 ativos e 1 urgente, e a da Macroscopia mostra 0 ativos

#### Scenario: Retorno de etapa
- **WHEN** um caso teve a ocorrência do Processamento dispensada e voltou à Macroscopia com nova ocorrência pendente
- **THEN** o caso conta apenas na Macroscopia

#### Scenario: Etapa sem casos
- **WHEN** nenhuma ocorrência ativa está na etapa
- **THEN** a linha é exibida com zero casos e sem tempo médio ou máximo

### Requirement: Totais do setor
O resumo SHALL trazer os totais de casos ativos, urgentes ativos, casos acima do prazo, laudos concluídos hoje e nos últimos 7 dias (status `LAUDO_CONCLUIDO`, datados pela conclusão da Aprovação, no dia civil de Recife), casos cancelados e casos devolvidos.

#### Scenario: Concluídos no dia
- **WHEN** um laudo foi concluído às 00h30 de hoje e outro às 23h30 de ontem (horário de Recife)
- **THEN** "concluídos hoje" conta 1 e "últimos 7 dias" conta 2

### Requirement: Painel sem dados identificáveis do paciente
O resumo SHALL NOT conter nome, prontuário, data de nascimento, número da solicitação AGHU nem número interno do caso; apenas contagens e tempos agregados.

#### Scenario: Resposta anonimizada
- **WHEN** a coordenação consulta o resumo com casos de pacientes cadastrados
- **THEN** a resposta não contém nenhum desses dados

### Requirement: Autorização do painel
O endpoint SHALL exigir autenticação e a permissão `painel:consultar`, verificada no servidor, e SHALL NOT gerar registro em `audit_logs`.

#### Scenario: Perfil sem a permissão
- **WHEN** um residente, patologista, recepcionista ou outro perfil sem `painel:consultar` chama o endpoint
- **THEN** o servidor responde 403 sem dados

#### Scenario: Sem autenticação
- **WHEN** a requisição não traz token válido
- **THEN** o servidor responde 401

### Requirement: Tela do Painel da Coordenação
A tela `/painel` SHALL exibir cards com os totais e uma tabela por etapa, destacando urgentes e linhas com casos acima do prazo. A tela SHALL exibir estados de carregamento, de ausência de casos em andamento, de acesso negado e de erro com opção de tentar novamente, e SHALL NOT substituir dados da API por dados simulados.

#### Scenario: API indisponível
- **WHEN** a API do painel falha
- **THEN** a tela mostra a mensagem de erro e o botão "Tentar novamente", sem exibir números
