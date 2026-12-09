# Interfaces e Integrações

## 1. Protótipos
* Links para Figma ou diretório /assets.

## 2. Hardware
* Impressoras térmicas e leitores de código de barras.

## 3. Software
* Integração com AGHU. 

### [SCHEMA] Interface de Integração (TypeScript)
```typescript
interface IHospitalApi {
  getPatientData(id: string): Promise<PatientRecord>;
  syncProntuario(data: ProntuarioUpdate): Promise<SyncResponse>;
  checkLdapAuth(credentials: AuthInfo): Promise<AuthStatus>;
}
```

## 4. Telas da Macroscopia e do Processamento

As telas abaixo atendem UC010 (Registrar macroscopia) e UC011 (Gerar e versionar laudo macroscópico), além do processamento técnico que liga a Macroscopia à Microscopia. O número interno do caso contém “/” (ex.: `HP-0009/26`). Por isso, a API o recebe no corpo ou na query, nunca no caminho. Todas as mutações gravam histórico do caso e auditoria na mesma transação.

### 4.1 Fila da Macroscopia (`MacroscopiaFila.vue`, rota `/macroscopia`)

- **Perfis:** `macroscopia:registrar` (profissional da macroscopia e residente; decisão provisória de 09/12 pendente de confirmação do SAP quanto à operação da bancada pelo patologista). **Caso de uso:** UC010.
- **API:** `GET /api/ap/macroscopia/fila?situacao=TODAS|PENDENTE|EM_ANDAMENTO` e `POST /api/ap/macroscopia/chegadas` (`{codigo}`).
- **Conteúdo:**
  - urgentes no topo; em seguida, as solicitações mais antigas;
  - colunas: caso (com o código AGHU e a data da solicitação), paciente, procedimento e material, situação na etapa (aguardando chegada ou em andamento, tempo na etapa e quem assumiu) e ação (Assumir ou Abrir);
  - filtros: situação, busca (número interno, AGHU, prontuário ou nome) e “Somente urgentes”; a busca e a urgência filtram a fila já carregada, sem mudar a ordem, e o total mostra “N de M casos”.
- **Leitura:** o campo único aceita a etiqueta AGHU, o número interno ou o código de um item de material (amostra `-F`, cassete `-C`, lâmina `-L`) e assume o caso na bancada.
- **Selos de retorno:** “Revisão da peça” (retorno técnico, pedido pela Microscopia) e “Regularizado após devolução” (retorno por erro). O motivo aparece na dica do selo.
- A fila genérica é o componente `FilaSetor.vue`, também usado pelo Processamento.

### 4.2 Bancada da Macroscopia (`MacroscopiaCaso.vue`, rota `/macroscopia/:numero`)

- **Perfis:** `macroscopia:registrar` para registrar e `macroscopia:concluir` para concluir. **Casos de uso:** UC010 e UC011.
- **API:**
  - `GET /api/ap/macroscopia/registro?numero=`;
  - `PUT /api/ap/macroscopia/registro` (rascunho, com controle de versão);
  - `POST /api/ap/macroscopia/conclusao`.
- **Cabeçalho (`CabecalhoBancada.vue`):** número interno, urgência, status, paciente, prontuário, solicitação AGHU, procedimento e informações clínicas.
- **Registro:**
  - tipo de material (obrigatório), peso e medidas (opcionais);
  - sobra em fixador (Sim ou Não) e rota de processamento (histotécnico ou manual), ambas obrigatórias;
  - descrição por amostra, com o número e a descrição do AGHU ao lado para evitar troca. O botão “Usar máscara” aparece quando há máscara ativa (ver 4.5).
- **Clivagem (`ClivagemMacroscopia.vue`):**
  - API: `POST|PUT|DELETE /api/ap/macroscopia/cassetes` e `POST /api/ap/macroscopia/cassetes/por-amostra`;
  - cassetes por amostra com letra (A, B, B1…), fragmentos (1 a 10 ou “Vários”), descrição e colorações especiais do catálogo. A H&E é implícita;
  - amostra sem cassete exige justificativa (material todo em fixador ou insuficiente).
- **Texto do laudo:** gerado a partir das descrições, com o número interno no topo e um parágrafo por amostra, e editável antes de concluir. A conclusão é recusada se houver lacuna de máscara pendente.
- **Depois de concluir:**
  - mostra o laudo vigente, com “Copiar texto” e “Imprimir/PDF” (o laudo fica guardado no sistema; não é transcrito no AGHU);
  - “Corrigir laudo”, com `macroscopia:corrigir_laudo` (`POST /api/ap/macroscopia/laudo/versoes`, com texto, motivo e a versão vigente lida); a correção também é recusada se houver lacuna de máscara pendente. O botão “Corrigir laudo” (`macroscopia:corrigir_laudo`) também fica disponível na aba **Macroscopia** do detalhe do caso (`DetalheCaso.vue`), permitindo a correção pelo patologista sem acesso à bancada;
  - o histórico de versões mostra as diferenças por linha (`HistoricoLaudoMacroscopico.vue`).
- **Não conformidade (`NaoConformidadeBancada.vue`):**
  - API: `POST /api/ap/macroscopia/nao-conformidades`;
  - o motivo vem da lista padronizada, com texto livre só em “Outros”;
  - a pergunta “A macro já salvou algo neste exame no AGHU?” decide o desfecho: devolver à Recepção (mesma solicitação) ou cancelar o exame (nova solicitação);
  - na devolução, os cassetes daquela macroscopia são descartados, porque a amostra que volta é nova;
  - se o caso já tem laudo da macro (revisão da peça), a pergunta não aparece e o único desfecho é cancelar o exame.
- **Mensagens:** pendências da conclusão listadas por campo; conflito de edição (“alterado por outro usuário”) com opção de recarregar.

### 4.3 Revisão da peça (contrato com a Microscopia)

- **API:** `POST /api/ap/macroscopia/revisoes-peca` (`{numeroInterno, motivo}`), com `macroscopia:solicitar_revisao` (residente e patologista).
- A ocorrência de Microscopia fica dispensada, e o caso volta à fila da Macroscopia com o selo “Revisão da peça”. O botão fica na tela da Microscopia (Dupla C).

### 4.4 Processamento técnico (`ProcessamentoFila.vue` e `ProcessamentoCaso.vue`, rotas `/processamento` e `/processamento/:numero`)

- **Perfis:** `processamento:registrar` e `processamento:concluir` (técnico de processamento).
- **API:**
  - `GET /api/ap/processamento/fila` e `POST /api/ap/processamento/chegadas`;
  - `GET /api/ap/processamento/bancada?numero=`;
  - `POST /api/ap/processamento/laminas/sugeridas`, `POST /api/ap/processamento/laminas` e `DELETE /api/ap/processamento/laminas?numero=&codigo=`;
  - `POST /api/ap/processamento/conclusao`.
- **Conteúdo:**
  - card “Da macroscopia”, com rota, sobra em fixador e clivagem;
  - lâminas por cassete, com rótulo `A.1` e coloração. “Gerar lâminas sugeridas” cria a H&E e as colorações especiais marcadas na clivagem. É possível acrescentar e remover lâminas;
  - “Concluir e encaminhar à Microscopia” exige ao menos uma lâmina por cassete; sem cassetes registrados na macro, a tela avisa e o botão fica desabilitado.

### 4.5 Máscaras de texto (`MascarasTexto.vue`, rota `/configuracoes/mascaras`)

- **Perfil:** `mascaras:gerenciar` (coordenação). **Caso de uso:** UC035 (Gerenciar máscaras), em apoio a UC010.
- **API:**
  - `GET|POST /api/ap/mascaras`, `PUT /api/ap/mascaras/{id}` e `PATCH /api/ap/mascaras/{id}/situacao`;
  - na bancada: `GET /api/ap/macroscopia/mascaras` (só as ativas).
- **Conteúdo:**
  - lista com busca por nome ou tipo de material e a opção de mostrar as desativadas;
  - formulário com nome, tipo de material e texto, e pré-visualização dos campos gerados pelas lacunas;
  - desativar ou reativar, sem exclusão.
- **Lacunas:** `{{nome}}` gera um campo a digitar; `{{nome: opção 1 | opção 2}}` gera uma lista de escolha.
- **Na bancada (`AplicarMascaraModal.vue`):** as máscaras do tipo de material informado aparecem primeiro. O modal mostra os campos das lacunas e o texto montado, que é copiado para a descrição. Editar a máscara depois não altera registros existentes.
