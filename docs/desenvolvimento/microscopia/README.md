# Desenvolvimento de Microscopia

Este roteiro reúne o contexto e os próximos passos da Dupla C. É um guia de
desenvolvimento, não uma substituição da [especificação do projeto](../../especificacao/SPEC.md).
Regras clínicas, permissões e contratos ainda não validados devem ser discutidos
com o SAP e as demais equipes antes da implementação. As decisões tomadas fora
do escopo da especificação ficam registradas em [DECISOES.md](DECISOES.md); o retrato do que já existe (perfis, permissões, abas, API) está em [ESTADO-ATUAL.md](ESTADO-ATUAL.md).

## 1. Objetivo e divisão de trabalho

Pedro e Gabriela são responsáveis pelas frentes de **Microscopia, Laudo e Painel
da Coordenação**, alternando os papéis de desenvolvimento e revisão conforme o
[guia de contribuição](../../../CONTRIBUTING.md). Esta branch,
`feat/microscopia`, é exclusiva da **Microscopia e de suas dependências
diretas**. Laudo e Painel serão desenvolvidos separadamente, com contratos
combinados entre as frentes.

O objetivo integrado é demonstrar o fluxo mínimo para casos histopatológicos
(`HP`): residente registra e envia parecer preliminar; patologista/preceptor
revisa e aprova ou devolve; após aprovação, a frente de Laudo registra a
conclusão e o histórico. O Painel da Coordenação, em outra frente, terá uma
primeira versão somente de leitura; se necessário, sua entrega pode ser
posterior ao fluxo clínico.

Recepção e Arquivo, bem como Macroscopia, Processamento Técnico e IHQ, pertencem
às outras duplas. Esta branch deve consumir dados e alinhar contratos com elas,
sem implementar ou alterar suas funcionalidades por conta própria.

### Integrações provisórias

Os campos e contratos de conexão entre módulos permanecem **em aberto para
alinhamento posterior**. Para desenvolver e demonstrar Microscopia sem depender
da conclusão das outras frentes, usar dados fictícios fixos nas fixtures ou no
mock explícito de desenvolvimento/teste, reaproveitando os exemplos existentes
quando possível. Identificar esses dados como simulados e manter sua origem
separada da lógica da Microscopia, para permitir substituição pelo contrato real.

Isso se aplica ao contexto recebido das etapas anteriores, como macroscopia e
processamento, e aos dados necessários para exercitar a futura integração com
Laudo. A definição dos campos definitivos e a troca de dados entre módulos
continuam pendentes. Não substituir dados reais já disponíveis por valores fixos,
nem simular execução, aprovação ou conclusão como se tivessem ocorrido. Valores
fixos não autorizam avanço clínico em produção e não são fallback para erros ou
indisponibilidade da API.

### Dentro do escopo de Microscopia

- Consulta da fila de casos `HP` em `EM_MICROSCOPIA`, com urgência destacada e
  acesso ao contexto e ao histórico já disponíveis.
- Parecer preliminar do residente: rascunho recuperável, validação e envio para
  revisão.
- Revisão em contexto unificado pelo patologista/preceptor, com aprovação ou
  devolução motivada.
- Persistência, permissões específicas, histórico, auditoria, interface e testes
  necessários a essas ações.
- Contrato para disponibilizar à frente de Laudo o parecer aprovado e seus
  responsáveis, sem concluir o caso nesta branch.

### Fora desta branch ou para outra rodada

- Conclusão, texto de laudo final, documento e bloqueio pós-conclusão: frente de
  **Laudo**, em integração com Microscopia.
- Painel de andamento e indicadores: frente de **Painel da Coordenação**. A
  primeira versão proposta apresenta contagem por etapa e tempo na etapa, sem
  dados identificáveis do paciente.
- Complementos diagnósticos e IHQ (UC016/UC017), triagem citotécnica (UC013),
  confirmação de liberação no AGHU (UC023), máscaras (UC035) e administração de
  usuários/auditoria (UC033/UC034): fora da rodada proposta.
- Integração de escrita no AGHU: não faz parte da solução prevista. Somente o
  patologista/preceptor pode realizar a liberação oficial manual no AGHU; o
  perfil de coordenação/administrador não concede essa autorização. Registrar
  a confirmação no Sistema AP é uma ação distinta, também fora desta branch.

## 2. Usuários e regras de acesso

| Perfil | Relação com esta frente |
| --- | --- |
| Médico Residente | Consulta a fila e o caso; elabora, salva e envia o parecer para revisão. |
| Patologista/Preceptor | Consulta o contexto, revisa e aprova ou devolve o parecer. A conclusão do laudo cabe à frente de Laudo e exige aprovação prévia. |
| Citotécnico | Usuário da solução geral; triagem e ações clínicas específicas não entram nesta rodada e dependem de validação do SAP. |
| Coordenação/Administrador | Usuário da solução geral e destinatário do painel gerencial. Não pode liberar laudo apenas por esse perfil; demais permissões clínicas e acesso a dados identificáveis devem ser validados. |

A aprovação e a conclusão são exclusivas do patologista/preceptor nos critérios
propostos e nos detalhamentos CARE-RF017 e CARE-RF015. Somente ocultar botões
não protege essas ações: autorização deve ser verificada no backend, inclusive
em chamadas diretas. A autorização existente combina permissões de múltiplos
perfis; conferir esse comportamento nos testes, sem atribuir implicitamente
ações clínicas ao perfil de coordenação. A permissão para registrar no Sistema
AP a confirmação de uma liberação já realizada no AGHU deve ser definida
separadamente e não equivale à permissão para liberar o laudo.

O catálogo atual já possui os quatro perfis e `casos:consultar`, mas **não
possui permissões específicas para parecer ou aprovação**. Residente e
patologista também têm algumas permissões existentes da Recepção; não se deve
descrevê-los como perfis apenas de consulta. Consulte
[authorization.py](../../../src/auth/authorization.py) e
[Autenticação](../../AUTHENTICATION.md). A matriz definitiva de ações,
inclusive o alcance da consulta clínica pela coordenação, precisa de validação.

## 3. Referências e decisões de negócio

| Assunto | Referência |
| --- | --- |
| Processo e responsabilidades | [Fluxo de negócio, seção 3](../../especificacao/00-validacao-negocio.md); [casos de uso e atores](../../especificacao/03-casos-uso.md): UC003, UC020, UC021, UC022, UC023, UC028 e UC030. |
| Rascunho, permissões, etapas e urgência | [Requisitos](../../especificacao/02-requisitos.md): CARE-RF005, RF009, RF010, RF011 e RF012. |
| Aprovação, conclusão e painel | [Requisitos](../../especificacao/02-requisitos.md): CARE-RF015, RF017 e RF024. |
| Dados e integridade | [Modelo de dados](../../especificacao/04-modelo-dados.md), seções 2.2, 2.7 e 3.7. |
| Interfaces e arquitetura | [Interfaces](../../especificacao/05-interfaces.md), [arquitetura](../../ARCHITECTURE.md) e [guia de desenvolvimento](../../GUIA_DESENVOLVIMENTO.md). |
| Trabalho em equipe e revisão | [Guia de contribuição](../../../CONTRIBUTING.md) e [configuração OpenSpec](../../../openspec/config.yaml). |

**Atenção à rastreabilidade:** a matriz de RF em `03-casos-uso.md` usa
numeração diferente da tabela e dos CARE em `02-requisitos.md`. Este roteiro
usa os IDs de `02-requisitos.md` e identifica os UCs separadamente. A tabela
RF025 menciona aprovação pelo residente, enquanto CARE-RF015/017 atribuem
aprovação ao patologista/preceptor; a divergência deve ser esclarecida com o
SAP, sem editar a especificação unilateralmente.

O [modelo lógico](../../especificacao/04-modelo-dados.md) prevê
`registro_diagnostico` com `PARECER_PRELIMINAR` e `LAUDO_FINAL`, autor,
`aprovador_id`, datas, status e versões. Não há nele um campo chamado
`patologista_id`; a representação do patologista responsável pela conclusão e
do residente envolvido deve ser alinhada com a frente de Laudo, preservando o
modelo e suas referências.

## 4. Ponto de partida técnico

- A base atual já possui consulta e detalhe em
  [ConsultaCasos.vue](../../../frontend/src/views/ap/ConsultaCasos.vue) e
  [DetalheCaso.vue](../../../frontend/src/views/ap/DetalheCaso.vue). Não há
  fila ou fluxo de parecer de Microscopia implementados nesta branch.
- A Recepção usa API e SQLite, com casos e histórico persistidos em
  [ap_reception.py](../../../src/models/ap_reception.py),
  [reception.py](../../../src/routers/reception.py),
  [reception_controller.py](../../../src/controllers/reception_controller.py) e
  [reception_sqlite_provider.py](../../../src/providers/implementations/reception_sqlite_provider.py).
  Os dados atuais usam `ap_casos`, identificador interno e `payload`; o modelo
  lógico descreve `caso_ap`, `caso_etapa` e `registro_diagnostico`. Mapear os
  dois antes de definir migrações, sem criar um segundo caso incompatível.
- As fixtures de demonstração contêm casos e dados de etapas, mas não comprovam
  que Macroscopia, Microscopia ou Laudo estejam implementados. Mostrar ausência
  de dados como ausência; não apresentar valores fictícios como resultados reais.
- O frontend usa HTTP por padrão, com mock local selecionado explicitamente
  apenas em desenvolvimento ([serviços AP](../../../frontend/src/services/ap/index.ts)).
  O backend atualmente só aceita provedor de solicitações AP mock em
  desenvolvimento/teste; a integração institucional ainda não está disponível
  ([configuração](../../../src/config.py)).

## 5. Ambiente e ferramentas

Consulte o [setup](../../SETUP.md) para os pré-requisitos: Python 3.12+, `uv`,
Node.js, npm e Git. Use somente dados fictícios em desenvolvimento, testes,
prints e demonstrações; não envie dados de pacientes ou credenciais a ferramentas
externas. Nunca sobrescreva um `.env` existente ou apague um banco local para
preparar o ambiente.

Para desenvolvimento local:

1. Confirme a branch e crie `.env` a partir de `.env.example` somente se ainda
   não existir. Configure os provedores mock conforme o exemplo e deixe
   `POSTGRES_DSN` vazio se não houver acesso autorizado ao AGHU.
2. Na raiz, execute `uv sync`; em `frontend`, execute `npm ci`.
3. Execute backend e frontend em terminais separados:

   ```powershell
   # Raiz do repositório
   uv run uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
   ```

   ```powershell
   # Raiz do repositório, em outro terminal
   Set-Location frontend
   npm run dev
   ```

4. Acesse `http://localhost:5173` e, para a API, `http://localhost:8000/docs`.
   `AP_REQUEST_FIXTURE=demo` carrega exemplos fictícios no backend. O mock
   local do navegador é independente e deve ser usado apenas quando escolhido
   explicitamente. Use as identidades de teste descritas em
   [Autenticação](../../AUTHENTICATION.md).
5. Ao terminar, encerre apenas os processos iniciados para este trabalho.
   `dev.sh` é destinado a Bash e encerra processos por nome; em ambiente
   compartilhado, prefira os comandos individuais acima.

## 6. Etapas propostas

Cada etapa deve ter critérios de aceite na issue e, para comportamento novo,
um change OpenSpec revisado antes da implementação. A sequência abaixo é
planejamento: caixas desmarcadas não representam funcionalidades prontas.

### 6.1. Alinhamento e contratos

- [ ] Criar ou detalhar os itens de backlog da frente de Microscopia, com
  referências de requisitos, critérios de aceite e dependências. Alinhar os
  itens de Laudo e Painel com suas respectivas entregas; este roteiro não cria
  issues automaticamente.
- [ ] Validar com o SAP a entrada de casos HP na etapa, os campos obrigatórios
  do parecer, o retorno de uma devolução, a matriz de acesso e a relação entre
  aprovação e conclusão. Usar dados fixos fictícios para o contexto de
  Macroscopia e Processamento ainda indisponível, conforme a seção de
  integrações provisórias.
- [ ] Mapear caso, etapa, histórico e registros diagnósticos persistidos ao
  modelo especificado; definir migração e concorrência com as equipes que
  compartilham esses dados.
- [ ] Identificar os dados candidatos para o contrato com Laudo: caso, versão
  e conteúdo do parecer aprovado, residente, aprovador e data/hora, além dos
  estados e pré-condições de conclusão. Manter o contrato definitivo em aberto
  para alinhamento posterior; não simular conclusão ou liberação institucional.

### 6.2. Fila e contexto

- [x] Listar casos HP em `EM_MICROSCOPIA` elegíveis segundo as regras validadas,
  com número interno, identificação AGHU, paciente, material e urgência.
  Caso cancelado, devolvido ou concluído não deve aparecer como trabalho ativo.
- [x] Permitir busca e abertura do caso, preservando filtros e retorno à fila.
  Reutilizar os dados de solicitação, histórico e etapas existentes; apresentar
  explicitamente carregamento, vazio, indisponibilidade e erro.
- [ ] Definir onde os casos aguardando aprovação serão encontrados pelo
  patologista. `AGUARDANDO_APROVACAO` é distinto da fila inicial do residente;
  não presumir elegibilidade apenas pelo status.

### 6.3. Parecer e revisão

- [ ] Permitir ao residente salvar rascunho incompleto e retomá-lo. Indicar
  todos os campos obrigatórios faltantes; enquanto incompleto, impedir envio e
  avanço de etapa.
- [ ] Ao enviar um parecer completo, registrar responsável a partir da sessão,
  data/hora e histórico; encaminhá-lo para revisão conforme o contrato validado.
- [ ] Reunir na revisão os dados disponíveis da solicitação, macroscopia,
  materiais, complementos/resultados existentes e parecer. Dados ausentes não
  devem ser apresentados como concluídos. Aprovação registra patologista e
  data/hora; devolução exige observações/motivo e permanece rastreável.
- [ ] Garantir transições válidas no servidor, preservação das versões e
  histórico, prevenção de alterações concorrentes e nenhum avanço após falha
  de persistência ou auditoria.

### 6.4. Integração e documentação de interfaces

- [ ] Preparar o ponto de entrega do parecer aprovado para Laudo, mantendo o
  contrato definitivo em aberto e usando dados fixos fictícios para testes de
  integração provisórios. Não implementar `LAUDO_FINAL`, conclusão, impressão
  ou liberação no AGHU aqui.
- [ ] Documentar as telas, campos, ações, estados e permissões de Microscopia
  com referências aos UCs; alinhar documentação de Laudo e Painel nas
  respectivas frentes. A [especificação de interfaces](../../especificacao/05-interfaces.md)
  ainda é inicial: validar alterações nela conforme o fluxo de revisão do time.
- [ ] Integrar a demonstração com a frente de Laudo somente quando ela existir:
  aprovação antecede conclusão, o histórico exibe o laudo e a conclusão não
  representa liberação oficial no AGHU.

## 7. Implementação e verificação

- Backend: seguir Router → Controller → Provider; usar schemas Pydantic,
  modelos SQLAlchemy e migrações Alembic quando necessários. Rotas clínicas
  devem ser privadas por padrão e verificar permissão por ação no servidor.
- Frontend: usar Vue 3/TypeScript, Router, Pinia e os serviços AP existentes;
  reutilizar componentes e preservar os interceptadores Axios. Exibir erros
  explícitos, sem fallback silencioso para mock.
- Auditoria: mutações clínicas devem registrar categoria `NEGOCIO_CLINICO`,
  ator da sessão, data/hora, IP disponível e estados anterior/novo, conforme
  [auditoria](../../AUDITORIA_E_LOGS.md). Histórico do caso não substitui
  `audit_logs`; operação, histórico e auditoria devem ser consistentes.
- Segurança: seguir [SPEC](../../especificacao/SPEC.md), inclusive proteção dos
  dados sensíveis e exigência de AES-256; validar a solução institucional antes
  de persistir dados sensíveis. Não incluir segredos, exclusão física nem
  dependências fora da arquitetura documentada.

Os testes devem cobrir, no mínimo: filtro HP e urgência; acesso autorizado e
negado por perfil e por API; caso inexistente ou fora da etapa; persistência e
recuperação do rascunho; envio incompleto e completo; aprovação e devolução com
motivo; identidade da sessão; histórico e auditoria; falha/rollback e
concorrência; regressão da Recepção. Testar separadamente a integração com
Laudo quando estiver disponível.

Antes de entregar uma implementação, execute as verificações pertinentes:

```powershell
# Raiz: acrescente os arquivos de teste da funcionalidade à execução
uv run pytest tests/test_reception_api.py tests/test_sector_access_profiles.py
uv run pytest
python audit_framework.py .

# Frontend
Set-Location frontend
npx vue-tsc --noEmit
npm run build
Set-Location ..
```

O auditor é obrigatório após implementação/refatoração e a meta é 100% nos
11 pilares. Registre resultados e eventuais bloqueios em vez de declarar
validação sem execução. O review da dupla deve verificar a especificação,
rodar o fluxo e ao menos um cenário de erro; mudanças em áreas compartilhadas
exigem revisão adicional conforme o [guia de contribuição](../../../CONTRIBUTING.md).
