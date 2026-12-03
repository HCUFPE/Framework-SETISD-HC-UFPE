# Design: Fila da Microscopia

## Context

A Recepção persiste cada caso em `ap_casos` (`numero_interno`, `tipo_exame`, `status`, `data_entrada`, `payload` JSON). O payload traz `etapaAtual`, `etapaAtualDesde`, `urgente`, `solicitacao` (paciente, prontuário, material) e `historico`. O provider expõe `listar_casos()`, e `GET /api/ap/casos` lista todos os casos sem filtro de tipo, status ou etapa.

Hoje a Recepção cria casos `HP` com status `RECEBIDO` e etapa `MACROSCOPIA`. Nenhum código move um caso para `EM_MICROSCOPIA`: isso dependerá das frentes de Macroscopia e Processamento. O status `EM_MICROSCOPIA` existe no domínio (modelo de dados, seção 2.2) e nas constantes do frontend, e os mocks do frontend já têm casos nesse estado.

O catálogo de permissões não tem nada específico de Microscopia. Residente e patologista só têm `casos:consultar`, e a regra de aprovação exclusiva do patologista (D-002) será tratada no change de revisão.

## Goals / Non-Goals

**Goals:**
- Listar para residente e patologista os casos HP em `EM_MICROSCOPIA`, com urgência em destaque e acesso ao detalhe.
- Autorizar a fila por permissão própria, verificada no backend.
- Permitir demonstrar a fila antes de Macroscopia e Processamento existirem, com dados simulados claramente identificados.

**Non-Goals:**
- Parecer, aprovação, devolução e histórico de microscopia (changes seguintes).
- Alterar status ou etapa de qualquer caso, ou criar casos reais em `EM_MICROSCOPIA`.
- Fila de outros tipos de exame, "recebimento na etapa" (D-005) e lista de `AGUARDANDO_APROVACAO`.
- Novo provider, nova tabela ou migração.

## Decisions

### 1. Elegibilidade da fila
- **Decisão:** um caso entra na fila quando `tipoExame == "HP"`, `status == "EM_MICROSCOPIA"` e `etapaAtual == "MICROSCOPIA"`. Qualquer outro status (cancelado, devolvido, concluído, arquivado, aguardando aprovação) ou etapa fica fora. Não se infere elegibilidade pela etapa sozinha.
- **Motivo:** segue o roteiro (6.2) e evita que casos `REVISAO`, que a Recepção já cria com etapa Microscopia mas status `RECEBIDO`, apareçam por engano.
- **Alternativa descartada:** filtrar só por etapa. Incluiria casos que ainda não foram liberados para a microscopia.

### 2. Endpoint e camadas
- **Decisão:** `GET /api/ap/microscopia/fila` em `src/routers/microscopy.py`, com `MicroscopyController` que usa `provider.listar_casos()` e aplica o critério em Python. Router → Controller → Provider, sem lógica de negócio no router.
- **Motivo:** o volume é pequeno, o provider já devolve o payload completo e não é preciso alterar a interface compartilhada com a Recepção. Se o volume crescer, um método de consulta filtrada no provider é uma evolução local.
- **Segurança:** `APIRouter` privado por padrão (`Depends(auth_handler.decode_token)`) e `exigir_permissao(Permissao.MICROSCOPIA_CONSULTAR)` no endpoint.

### 3. Permissão `microscopia:consultar`
- **Decisão:** nova permissão concedida a `MEDICO_RESIDENTE`, `PATOLOGISTA_PRECEPTOR` e `COORDENACAO_ADMINISTRADOR` (administrador acessa tudo, exceto liberar laudo). Citotécnico e demais perfis não a recebem. O detalhe do caso continua em `casos:consultar`.
- **Motivo:** o catálogo exige permissões explícitas por módulo. A coordenação/administrador só consulta; não recebe parecer, revisão, aprovação ou liberação do laudo (D-002, D-007).
- **Atenção:** `resolver_permissoes` une as permissões de vários perfis; os testes devem cobrir perfil combinado.

### 4. Ordenação e projeção
- **Decisão:** urgentes primeiro; dentro de cada grupo, `etapaAtualDesde` crescente (o que está há mais tempo na etapa aparece primeiro). Cada item traz: `numeroInterno`, `tipoExame`, `codigoSolicitacao`, `nomePaciente`, `prontuario`, `material` (resumo), `urgente` e `etapaAtualDesde`. Não traz o payload completo.
- **Motivo:** a fila é uma lista de trabalho; ordem de chegada reduz risco de estagnação (CARE-RF022). Difere da Consulta de casos (mais recente primeiro) por ser uma escolha de uso diferente. Premissa a confirmar com o SAP.
- **Dados do paciente:** exibidos apenas a quem tem a permissão, em consonância com a RN-05.

### 5. Dados de demonstração
- **Decisão:** reaproveitar o fixture de demonstração já existente (`src/providers/fixtures/reception_demo.json`, carregado com `AP_REQUEST_FIXTURE=demo`), que já contém o caso `HP-0005/26` em `EM_MICROSCOPIA`. Não se cria módulo novo nem marca por caso. Os testes montam seus próprios casos HP (urgentes e não urgentes, e casos fora do critério) diretamente no banco de teste.
- **Motivo:** o fixture já é fictício, fica separado da lógica e só é carregado com o provider `mock`, que `Settings.validate_config()` recusa fora de `development`/`test`/`testing`. Em produção, portanto, nenhum dado de demonstração é carregado. O roteiro (seção 1) pede dados identificados como simulados, separados da lógica, sem servir de fallback e sem simular execução, aprovação ou conclusão; o fixture cumpre isso e nenhum parecer ou aprovação é simulado.
- **Correção de premissa:** a versão inicial deste design previa um módulo novo com `simulado: true` por caso, por supor que nenhum caso chegava a `EM_MICROSCOPIA`. O fixture existente já cobre isso.

### 6. Frontend
- **Decisão:** view `FilaMicroscopia.vue` na rota `/microscopia` (`requiresPermission: 'microscopia:consultar'`, `menu: 'microscopia'`), com store e serviço próprios no padrão `services/ap` (contrato em `types`, implementação HTTP e mock selecionado só explicitamente em desenvolvimento). Busca e "Somente urgentes" são aplicados no cliente sobre a lista recebida, com `FilterChips`, paginação e destaque de urgência iguais aos da Consulta de casos.
- **Navegação:** abrir um caso usa `rotaDoCaso` e o detalhe existente. Os filtros ficam na store para que o retorno do detalhe preserve a fila.
- **Estados:** carregamento, vazio ("Nenhum caso na fila"), indisponibilidade (rede/5xx) e erro, sempre explícitos. 403 mostra mensagem de acesso negado. Nenhuma falha troca a fonte para o mock.
- **Menu:** seção "Microscopia" com o item "Fila da Microscopia", exibida só com a permissão. A visibilidade é apenas apresentação; o backend sempre valida.

## Risks / Trade-offs

- **Nenhum caso real chega à fila hoje** → a tela exibirá "vazio" fora de dev/test até Macroscopia e Processamento existirem. É comportamento correto e deve ser exibido como ausência, não como erro.
- **Divergência de status em casos `REVISAO`** (etapa Microscopia, status `RECEBIDO`) → fora do escopo, pois a fila é só HP. Registrar para alinhar com a Recepção quando outros tipos entrarem.
- **Filtro em Python sobre `listar_casos()`** → custo cresce com o volume. Aceitável nesta etapa; revisitar se a quantidade de casos aumentar.
- **Permissão nova no catálogo compartilhado** (`authorization.py`) → área compartilhada com a Recepção; exige revisão adicional conforme o guia de contribuição e teste de regressão da Recepção.
- **Premissa de ordenação por antiguidade** → pode ser trocada sem impacto de dados se o SAP preferir outra ordem.
