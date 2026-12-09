# Spec Delta: microscopy-queue

## ADDED Requirements

### Requirement: Elegibilidade da fila da Microscopia
O sistema SHALL listar na fila da Microscopia somente os casos do tipo `HP` com status `EM_MICROSCOPIA` e etapa atual `MICROSCOPIA`. Casos cancelados, devolvidos, concluídos, arquivados, aguardando aprovação, de outros tipos de exame ou em outra etapa SHALL NOT aparecer como trabalho ativo. A elegibilidade SHALL NOT ser inferida apenas pela etapa.

#### Scenario: Caso HP em microscopia
- **WHEN** existe um caso HP com status `EM_MICROSCOPIA` e etapa `MICROSCOPIA`
- **THEN** o caso aparece na fila

#### Scenario: Caso fora de microscopia
- **WHEN** existe um caso HP em `EM_PROCESSAMENTO`, `AGUARDANDO_APROVACAO`, `CANCELADO`, `DEVOLVIDO` ou `ARQUIVADO`
- **THEN** o caso não aparece na fila

#### Scenario: Outro tipo de exame
- **WHEN** existe um caso `CG`, `CCV`, `CO` ou `REVISAO`, inclusive com etapa atual `MICROSCOPIA`
- **THEN** o caso não aparece na fila

#### Scenario: Fila sem casos
- **WHEN** nenhum caso atende ao critério
- **THEN** o servidor responde sucesso com lista vazia e a tela exibe a mensagem de fila vazia, sem tratá-la como erro

### Requirement: Ordenação e conteúdo dos itens da fila
A fila SHALL listar primeiro os casos urgentes e, dentro de cada grupo, os que estão há mais tempo na etapa (`etapaAtualDesde` crescente). Cada item SHALL conter número interno, tipo de exame, código da solicitação AGHU, nome do paciente, prontuário, resumo do material, urgência e data/hora de entrada na etapa, e SHALL NOT expor o payload completo do caso.

#### Scenario: Urgentes primeiro
- **WHEN** a fila contém casos urgentes e não urgentes
- **THEN** os urgentes aparecem antes, e em cada grupo o caso mais antigo na etapa aparece primeiro

#### Scenario: Projeção reduzida
- **WHEN** o cliente consulta a fila
- **THEN** cada item contém apenas os campos definidos, sem materiais, histórico, não conformidades ou demais dados do payload

### Requirement: Autorização da fila
O endpoint da fila SHALL exigir autenticação e a permissão `microscopia:consultar`, verificada no servidor inclusive em chamadas diretas. A consulta SHALL ser somente leitura: não SHALL alterar dados nem gerar registro em `audit_logs`.

#### Scenario: Residente, patologista e administrador autorizados
- **WHEN** uma identidade com perfil `MEDICO_RESIDENTE`, `PATOLOGISTA_PRECEPTOR` ou `COORDENACAO_ADMINISTRADOR` consulta a fila
- **THEN** o servidor responde com os itens elegíveis

#### Scenario: Perfil sem a permissão
- **WHEN** uma identidade autenticada sem `microscopia:consultar`, como `RECEPCIONISTA` ou `CITOTECNICO`, chama diretamente o endpoint
- **THEN** o servidor responde 403 e não retorna dados da fila

#### Scenario: Sem autenticação
- **WHEN** a requisição não traz token válido
- **THEN** o servidor responde 401

### Requirement: Tela da fila da Microscopia
A tela "Fila da Microscopia" SHALL exibir os itens em tabela paginada, com selo de urgência e linhas urgentes destacadas, e SHALL oferecer busca por número interno, nº da solicitação AGHU, prontuário e nome do paciente, o filtro "Somente urgentes" e a remoção de filtros por etiquetas, combinando-os entre si. Qualquer mudança de filtro SHALL voltar a tabela à primeira página.

#### Scenario: Busca e urgência combinadas
- **WHEN** o usuário digita parte do nome de um paciente e ativa "Somente urgentes"
- **THEN** a tabela exibe apenas os casos urgentes cujo dado corresponde à busca

#### Scenario: Resultado vazio por filtro
- **WHEN** a busca e os filtros não correspondem a nenhum caso da fila
- **THEN** a tela exibe "Nenhum caso encontrado. Revise a busca ou limpe os filtros."

### Requirement: Estados explícitos da tela
A tela SHALL apresentar estados distintos para carregamento, fila vazia, indisponibilidade/erro e acesso negado. Falha na API SHALL NOT fazer a tela exibir dados de mock ou valores fixos como se fossem reais.

#### Scenario: Fila vazia
- **WHEN** a API responde com lista vazia
- **THEN** a tela exibe uma mensagem de fila vazia e nenhuma linha

#### Scenario: API indisponível
- **WHEN** a requisição da fila falha por erro de rede ou resposta 5xx
- **THEN** a tela exibe mensagem de indisponibilidade com opção de tentar novamente e nenhuma linha de dados

#### Scenario: Acesso negado
- **WHEN** a API responde 403
- **THEN** a tela informa que o usuário não tem acesso à fila

### Requirement: Abertura do caso a partir da fila
Clicar em uma linha, ou pressionar Enter com a linha em foco, SHALL abrir o detalhe existente do caso. Ao retornar à fila (pelo botão Voltar do navegador ou pelo menu), a fila SHALL manter a busca e os filtros aplicados; a paginação volta à primeira página, como na Consulta de casos.

#### Scenario: Abrir e voltar
- **WHEN** o usuário filtra a fila, abre um caso e retorna à fila
- **THEN** a fila exibe a mesma busca e os mesmos filtros

### Requirement: Dados de demonstração isolados
Os casos fictícios usados para demonstrar a fila SHALL vir do fixture de demonstração do backend, carregado somente com o provider mock em ambiente de desenvolvimento ou teste, e SHALL permanecer separados da lógica da Microscopia. Esses dados SHALL NOT ser usados como fallback de erro, SHALL NOT substituir casos reais e SHALL NOT simular parecer, aprovação ou conclusão de microscopia.

#### Scenario: Ambiente de produção
- **WHEN** o ambiente é `production`
- **THEN** o provider mock é recusado na validação de configuração e nenhum caso de demonstração é carregado

#### Scenario: Demonstração em desenvolvimento
- **WHEN** a fila é consultada em desenvolvimento com `AP_REQUEST_FIXTURE=demo`
- **THEN** o caso HP de demonstração em `EM_MICROSCOPIA` aparece na fila, sem parecer, aprovação ou conclusão de microscopia registrados pela fila
