# Spec Delta: coordination-dashboard

## ADDED Requirements

### Requirement: Resumo do andamento por etapa
O sistema SHALL oferecer `GET /api/ap/painel/resumo`, somente leitura, com uma linha por etapa. Recepção, Macroscopia, Processamento, Microscopia, Aprovação e Arquivo SHALL aparecer sempre; as demais etapas (Congelação, IHQ, Triagem citotécnica, Laboratório externo), apenas quando tiverem casos ativos. Cada linha de casos SHALL conter casos ativos, casos urgentes, casos acima do prazo padrão, o prazo padrão em horas e o tempo médio e máximo, em minutos, desde a entrada na etapa atual.

#### Scenario: Contagem por etapa
- **WHEN** há dois casos com ocorrência ativa no Processamento, um deles urgente
- **THEN** a linha do Processamento mostra 2 ativos e 1 urgente

#### Scenario: Etapa sem casos
- **WHEN** nenhuma ocorrência ativa está numa das etapas sempre exibidas
- **THEN** a linha é exibida com zero casos e sem tempo médio ou máximo

### Requirement: Ordem das linhas e linha da Recepção
As linhas do resumo SHALL seguir a ordem Recepção, Macroscopia, Congelação, Processamento, IHQ, Triagem citotécnica, Microscopia, Aprovação, Arquivo e Laboratório externo. A linha da Recepção SHALL conter a quantidade de solicitações aguardando recebimento (códigos AGHU distintos), obtida apenas por contagem, sem urgência, tempo nem prazo.

#### Scenario: Etapa fora do fluxo HP com casos
- **WHEN** há um caso ativo na IHQ e outro na Congelação
- **THEN** as linhas da Congelação e da IHQ aparecem na sua posição da ordem, e não no fim da tabela

#### Scenario: Recepção com solicitações aguardando
- **WHEN** há três grupos de exame aguardando recebimento, dois deles com o mesmo código de solicitação
- **THEN** a linha da Recepção mostra 2 solicitações, sem urgentes, tempo nem prazo

### Requirement: Caso ativo e entrada na etapa
Um caso SHALL contar como ativo na etapa da sua ocorrência PENDENTE ou EM_ANDAMENTO mais recente em `ap_casos_etapa`, exceto se estiver `DEVOLVIDO`, `CANCELADO` ou `ARQUIVADO`. O tempo na etapa SHALL ser medido a partir da entrada: a conclusão da ocorrência anterior do caso ou, na falta dela, o início registrado da ocorrência.

#### Scenario: Caso ativo
- **WHEN** um caso cancelado, um devolvido e um arquivado têm ocorrência pendente
- **THEN** nenhum deles conta como ativo

#### Scenario: Retorno de etapa
- **WHEN** um caso teve a ocorrência do Processamento dispensada e voltou à Macroscopia com nova ocorrência pendente
- **THEN** o caso conta apenas na Macroscopia

#### Scenario: Entrada pela conclusão da etapa anterior
- **WHEN** a Macroscopia de um caso foi concluída há 60 horas e o Processamento foi iniciado há 30 horas
- **THEN** o caso está há 60 horas no Processamento e conta como acima do prazo de 48 horas

#### Scenario: Entrada sem etapa anterior concluída
- **WHEN** a ocorrência ativa não tem ocorrência anterior concluída
- **THEN** o tempo na etapa é contado a partir do início registrado da ocorrência

### Requirement: Totais do setor
O resumo SHALL trazer os totais de casos ativos, urgentes ativos, casos acima do prazo, laudos concluídos hoje e nos últimos 7 dias, casos cancelados e casos devolvidos. Um laudo SHALL contar como concluído quando o caso estiver em `LAUDO_CONCLUIDO`, `EM_ARQUIVAMENTO` ou `ARQUIVADO` e a conclusão da Aprovação cair na janela, no dia civil de Recife. As solicitações aguardando recebimento SHALL NOT entrar no total de casos ativos.

#### Scenario: Concluídos no dia
- **WHEN** um laudo foi concluído às 00h30 de hoje, outro às 23h30 de ontem e um caso foi aprovado às 09h de hoje e arquivado às 11h (horário de Recife)
- **THEN** "concluídos hoje" conta 2 (o de 00h30 e o arquivado) e "últimos 7 dias" conta 3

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
A tela `/painel` SHALL exibir cards com os totais e uma tabela por etapa, destacando urgentes e linhas com casos acima do prazo, e SHALL informar que as contagens somam todos os tipos de exame. A data de atualização SHALL ser exibida no horário de Recife. A tela SHALL exibir estados de carregamento, um único estado de ausência de casos em andamento, de acesso negado e de erro com opção de tentar novamente, e SHALL NOT substituir dados da API por dados simulados.

#### Scenario: API indisponível
- **WHEN** a API do painel falha
- **THEN** a tela mostra a mensagem de erro e o botão "Tentar novamente", sem exibir números

#### Scenario: Nada em andamento
- **WHEN** não há casos ativos nem solicitações aguardando recebimento
- **THEN** a tela exibe apenas a mensagem "Nenhum caso em andamento no momento." no lugar da tabela
