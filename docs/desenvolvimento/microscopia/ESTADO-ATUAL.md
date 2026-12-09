# Estado atual do Sistema AP e da frente de Microscopia

Registro consolidado do que existe hoje no repositório, em 2026-12-03, na branch
`feat/microscopia`. Parte do conteúdo vem da `master` (entregas da Recepção e da
base do sistema) e parte é desta frente. Decisões de negócio ficam em
[DECISOES.md](DECISOES.md); o roteiro de trabalho, em [README.md](README.md).

> Itens marcados com **(não commitado)** estão na árvore de trabalho da
> `feat/microscopia` e ainda não foram commitados.

## 1. Perfis

Catálogo em [`src/auth/authorization.py`](../../../src/auth/authorization.py).
O acesso exige duas etapas: autenticação no AD (mock em desenvolvimento, senha
`demo`) e cadastro ativo no banco local com perfil. Permissões de vários perfis
do mesmo usuário são somadas.

| Perfil | Usuário mock |
| --- | --- |
| `RECEPCIONISTA` | `recepcionista` |
| `PROFISSIONAL_MACROSCOPIA` | `macroscopia` |
| `TECNICO_PROCESSAMENTO` | `processamento` |
| `TECNICO_IHQ` | `ihq` |
| `MEDICO_RESIDENTE` | `residente` |
| `PATOLOGISTA_PRECEPTOR` | `patologista` |
| `CITOTECNICO` | `citotecnico` |
| `TECNICO_ARQUIVO` | `arquivo` |
| `COORDENACAO_ADMINISTRADOR` | `admin` |
| (sem perfil) | `sem-perfil` |
| Recepcionista + Coordenação | `recepcao-coordenacao` |

## 2. Permissões e quem as possui

| Permissão | Recep. | Macro. | Proc. | IHQ | Resid. | Patol. | Citot. | Arquivo | Coord./Admin |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| `casos:consultar` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| `recepcao:receber` | ✔ | | | | | | | | |
| `recepcao:registrar_nao_conformidade` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | | | |
| `recepcao:acionar_plantao` | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | | | ✔ |
| `casos:cancelar` | | | | | | | | | ✔ |
| `devolucoes:consultar` | ✔ | | | | | | | | ✔ |
| `devolucoes:alterar_situacao` | ✔ | | | | | | | | ✔ |
| `microscopia:consultar` **(não commitado)** | | | | | ✔ | ✔ | | | ✔ |
| `seguranca:gerenciar` | | | | | | | | | ✔ |
| `auditoria:consultar` | | | | | | | | | ✔ |

Regra do responsável da frente (2026-12-03): **o administrador acessa tudo,
exceto liberar laudo**. Hoje foi aplicada apenas à fila da Microscopia; as demais
permissões do perfil (por exemplo `recepcao:receber`) seguem como definidas pela
Recepção. Não existe ainda permissão de parecer, revisão, aprovação ou liberação
de laudo; quando existirem, a aprovação será exclusiva do patologista (D-002).

## 3. Abas do menu lateral e rotas

| Seção | Item | Rota | Permissão exigida |
| --- | --- | --- | --- |
| Recepção | Recepção de amostras | `/recepcao` | `recepcao:receber` |
| Recepção | Consulta de casos | `/casos` e `/casos/:numero` (detalhe) | `casos:consultar` |
| Recepção | Devoluções | `/rejeicoes-devolucoes` | `devolucoes:consultar` |
| Microscopia **(não commitado)** | Fila da Microscopia | `/microscopia` | `microscopia:consultar` |
| Outros | Início | `/` | pública |
| Outros | Componentes | `/componentes` | pública |
| Outros | Novidades dos Componentes | `/novidades-componentes` | pública |
| Outros | Exemplo | `/exemplo` | `casos:consultar` |
| Outros | Configurações | `/configuracoes` | `usuarios:gerenciar` (ver pendência 6.1) |
| (sem menu) | Login | `/login` | pública (layout próprio) |

O item só aparece para quem tem a permissão; a rota também é protegida pelo
guard do roteador, e a API valida a permissão no servidor.

## 4. API

| Grupo | Endpoints | Proteção |
| --- | --- | --- |
| Autenticação | `POST /api/login`, `POST /api/token/refresh`, `POST /api/logout`, `GET /api/users/me`, `GET /api/auth/options` | login público; demais autenticados |
| Saúde | `GET /api/health` | pública |
| Administração | `GET /api/admin-only-data`, `GET /api/admin/ad-user-search/{username}` | `seguranca:gerenciar` |
| Pacientes / Solicitações (exemplo e CSV) | `/api/paciente`, `/api/solicitacao` | autenticados |
| Recepção (`/api/ap`) | solicitações pendentes e contagem, solicitação e exames, casos (lista, busca, elegíveis para derivação, detalhe), recebimentos (incl. IHQ), cancelamentos (solicitação, caso, IHQ), acionamento de plantão, não conformidades, devoluções (lista e alteração de situação), auditoria | `casos:consultar`, `recepcao:receber`, `casos:cancelar`, `recepcao:acionar_plantao`, `recepcao:registrar_nao_conformidade`, `devolucoes:*`, `auditoria:consultar` |
| Microscopia **(não commitado)** | `GET /api/ap/microscopia/fila` | `microscopia:consultar` |

## 5. Entregas por área

### 5.1 Já na `master` (base do sistema e Recepção)

Arquitetura em camadas (router, controller, provider, resource), auth com AD mock
e cookies HttpOnly, auditoria (`audit_logs`), versão `1.0.0` no rodapé, e os
fluxos da Recepção entregues pelos changes OpenSpec arquivados: fluxo de recepção
de amostras, API da Recepção, perfis de acesso por setor, leitura de etiquetas
AGHU (inclusive 10 dígitos), cancelamento específico de exame, vínculo relacional
de exames derivados (IHQ e revisão), reabertura de amostra rejeitada, ajuste dos
dados AGHU e evolução dos componentes base. Capacidades especificadas em
`openspec/specs/` (17).

### 5.2 Desta frente (Microscopia)

**Documentação (commitada)**
- Roteiro e escopo: [README.md](README.md).
- Decisões fora da especificação: [DECISOES.md](DECISOES.md) (D-001 a D-007).
- Change OpenSpec `microscopy-queue` (proposal, design, specs, tasks) em `openspec/changes/microscopy-queue/`.

**Código (não commitado)**
- Backend: permissão `microscopia:consultar`; `MicroscopyController` (elegibilidade HP + `EM_MICROSCOPIA` + etapa `MICROSCOPIA`, ordenação urgentes primeiro e mais antigos primeiro, projeção reduzida do item); router `microscopy.py`.
- Frontend: tipo `ItemFilaMicroscopia`, serviço HTTP e mock (`VITE_AP_SERVICE_MODE=mock`), store `microscopia.ts`, tela `FilaMicroscopia.vue` (busca, "Somente urgentes", etiquetas, paginação, estados de carregando, vazio, indisponível e acesso negado), rota e item de menu.
- Testes: `tests/test_microscopy_queue.py` (20 testes).

**Verificação em 2026-12-03:** 105 testes passando, auditor `audit_framework.py`
em 11/11 (100%), `vue-tsc` e `npm run build` sem erros, fluxo conferido no
navegador (fila, busca, filtro, abrir caso e voltar, API fora do ar).

## 6. Pendências e pontos de atenção

1. **Configurações inacessível:** a rota `/configuracoes` e o menu exigem
   `usuarios:gerenciar`, permissão que não existe no catálogo do backend (que usa
   `seguranca:gerenciar`). Nenhum perfil a recebe, então o item não aparece nem
   para o administrador. Falha da base, anterior a esta frente; precisa de decisão
   (alinhar o frontend para `seguranca:gerenciar`).
2. **Administrador "tudo, exceto liberar laudo":** estender às demais permissões
   (por exemplo recebimento e não conformidade) exige revisar a spec e os testes
   de `sector-access-control`, definidos pela Recepção.
3. **D-003** (status do parecer devolvido e onde gravar o motivo), **D-005**
   (recebimento do caso na etapa) e **D-006** (parecer no AGHU): em aberto.
4. **D-007:** ordenação por antiguidade e fila única para todos aguardam
   confirmação do responsável da frente.
5. **Próximos changes:** `preliminary-opinion` (parecer preliminar com rascunho
   e envio) e `opinion-review` (revisão, aprovação e devolução).
6. O link "Voltar" do detalhe do caso aponta para `/casos`; o retorno à fila é
   pelo botão Voltar do navegador ou pelo menu.
7. Dados de demonstração: o fixture `reception_demo.json` (`AP_REQUEST_FIXTURE=demo`)
   traz um único caso na fila (`HP-0005/26`, não urgente); a ordenação por
   urgência está coberta por testes.
