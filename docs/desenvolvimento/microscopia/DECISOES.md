# Registro de decisões da Microscopia

Este documento registra as decisões tomadas durante o desenvolvimento da
Microscopia que **não estão definidas ou que complementam a especificação**
([SPEC](../../especificacao/SPEC.md)). Ele complementa o
[roteiro de desenvolvimento](README.md), não o substitui.

**Regra de manutenção:** toda decisão fora do escopo da especificação deve ser
registrada aqui, com data, origem, motivo e situação. A especificação continua
sendo a fonte de verdade de negócio: se uma decisão daqui a contrariar, a
divergência deve ser levada ao SAP e à equipe, e a especificação não deve ser
editada unilateralmente.

**Situação:** `DECIDIDA` (definida pelo responsável da frente), `PROPOSTA`
(elaborada, aguardando confirmação) ou `EM ABERTO` (sem decisão).

| ID | Assunto | Situação |
| --- | --- | --- |
| D-001 | Campos e formato do parecer preliminar (texto simples) | DECIDIDA |
| D-002 | Quem aprova o parecer | DECIDIDA |
| D-003 | Retorno do parecer ao residente | PROPOSTA |
| D-004 | "Não fechou o diagnóstico" x devolução do parecer | DECIDIDA |
| D-005 | Recebimento do caso na etapa de Microscopia | EM ABERTO |
| D-006 | Registro do parecer no AGHU | EM ABERTO |
| D-007 | Fila da Microscopia (change `microscopy-queue`) | IMPLEMENTADA (aguarda confirmação) |
| D-008 | Aprovação do parecer conclui o caso (MVP) | PROVISÓRIA |

---

## D-001. Campos do parecer preliminar

- **Data:** 2026-12-03. **Origem:** definição do responsável pela frente.
- **Decisão:** todos os campos do parecer preliminar são obrigatórios para o
  envio. Um rascunho incompleto pode ser salvo e retomado, mas não pode ser
  enviado para revisão nem avançar a etapa (CARE-RF005).
- **Formato do parecer (decidido):** por ora, o parecer é **um texto simples**,
  armazenado em `conteudo` (`registro_diagnostico`, tipo `PARECER_PRELIMINAR`).
  Esse texto é, portanto, o único campo obrigatório. Texto vazio ou só com
  espaços não conta como preenchido.
- **Motivo:** manter a primeira versão simples. O dicionário de dados da planilha
  interna não possui campos de parecer preliminar, e o fluxograma TO-BE registra
  o parecer no AGHU, sem estrutura definida.
- **Evolução:** se o SAP definir um parecer estruturado (por exemplo, diagnóstico
  ou classificação), a lista de campos deve ser registrada aqui antes de alterar
  o modelo e a validação. Os demais campos de `registro_diagnostico` (versão,
  status, autor e aprovador) seguem o modelo de dados, seção 2.7.
- **Referências:** CARE-RF005; modelo de dados, seção 2.7; dicionário de dados da
  planilha interna.

## D-002. Quem aprova o parecer

- **Data:** 2026-12-03. **Origem:** definição do responsável pela frente.
- **Decisão:** somente o **patologista/preceptor** aprova. Nem coordenação nem
  administrador aprovam, e nenhum outro perfil recebe essa permissão.
- **Motivo:** alinha-se ao CARE-RF015 e ao CARE-RF017 e resolve a divergência
  com a tabela de RF025 (que cita aprovação pelo residente).
- **Consequência técnica:** a permissão de aprovação é concedida apenas ao perfil
  `PATOLOGISTA_PRECEPTOR` e verificada no backend, inclusive em chamadas diretas.
  Os testes devem confirmar a negação para os demais perfis, incluindo
  `COORDENACAO_ADMINISTRADOR`, mesmo com perfis combinados.
- **Referências:** CARE-RF015, CARE-RF017; RF025 (divergência).

## D-003. Retorno do parecer ao residente

- **Data:** 2026-12-03. **Origem:** definição do responsável pela frente
  (obrigatoriedade do motivo) e elaboração desta proposta.
- **Decisão (definida):** na devolução, o caso **volta ao residente** e o
  **motivo é obrigatório**. Sem motivo, a devolução é recusada.
- **Proposta de funcionamento (a confirmar):**
  1. **Quem pode devolver:** apenas o patologista/preceptor, pela mesma permissão
     de revisão da D-002.
  2. **Quando:** somente sobre um parecer enviado e aguardando revisão.
  3. **Para quem volta:** para o residente que **enviou** o parecer (`autor_id`
     da versão devolvida). O caso volta a aparecer na fila desse residente, com
     indicação de "devolvido" e o motivo visível.
  4. **Estado do caso:** sai de `AGUARDANDO_APROVACAO` e volta para
     `EM_MICROSCOPIA`, com a etapa atual de volta em Microscopia.
  5. **Estado do parecer:** a versão devolvida é preservada, sem apagar nem
     sobrescrever. O motivo, o patologista e a data e hora ficam gravados com ela.
  6. **Correção:** o residente edita e reenvia. O reenvio cria uma **nova versão**
     (versão + 1, apontando para `versao_anterior_id`), e a versão devolvida passa
     a `SUBSTITUIDO`. Todos os campos continuam obrigatórios (D-001).
  7. **Quantas vezes:** sem limite. Cada devolução gera um evento próprio.
  8. **Rastreabilidade:** cada devolução gera um evento em `historico_caso` com o
     motivo e um registro em `audit_logs` (categoria `NEGOCIO_CLINICO`, com
     estados anterior e novo, ator e IP).
- **Pontos que fogem do modelo atual (a validar):**
  - O domínio de status do parecer (`RASCUNHO`, `EM_REVISAO`, `APROVADO`,
    `CONCLUIDO`, `LIBERADO_AGHU`, `SUBSTITUIDO`) **não tem** um estado de
    devolvido. Propõe-se acrescentar `DEVOLVIDO` ou registrar a devolução apenas
    como evento. Decidir antes da migração, em conjunto com a frente de Laudo.
  - Não há campo específico para o motivo da devolução. `motivo_correcao` é
    preenchido pelo autor da nova versão, e `observacao` é genérico. Decidir onde
    gravar o motivo.
- **Adotado em `add-microscopy-opinion-review` (2026-12-10, a confirmar com a frente de
  Laudo):** o parecer ganhou o status `DEVOLVIDO` (do parecer, não do caso), e o motivo fica
  na nova coluna `motivo_devolucao`, junto com `revisado_por` e `revisado_em`. A devolução
  conclui a ocorrência `APROVACAO` e abre nova ocorrência `MICROSCOPIA`. No reenvio, a nova
  versão aponta para a devolvida (`versao_anterior_id`) e a devolvida passa a `SUBSTITUIDO`.
  A fila do residente não distingue ainda o residente autor (item 3 da proposta): todos os
  residentes veem o caso devolvido, como na D-007.
- **Atenção ao nome:** o status de caso `DEVOLVIDO` já significa **devolução do
  material à unidade de origem** (CARE-RF021), decorrente de não conformidade.
  Para não confundir, a interface e o código devem tratar este retorno como
  "parecer devolvido para ajustes", sem usar o status de caso `DEVOLVIDO`.
- **Referências:** CARE-RF005, CARE-RF012, CARE-RF017; modelo de dados, seções
  2.2 e 2.7; AUDITORIA_E_LOGS.

## D-004. "Não fechou o diagnóstico" x devolução do parecer

- **Data:** 2026-12-03. **Origem:** leitura do fluxograma TO-BE
  (`docs/análise/processo-to-be.pdf`) e esclarecimento do responsável pela frente.
- **Esclarecimento:** o caminho "Não" de "Fechou o diagnóstico?" **não é uma
  devolução**. Ele faz o caso **retornar a uma etapa anterior** (painel/ampliação
  de IHQ, recorte/coloração especial ou revisão da peça) para que o material seja
  avaliado novamente e, depois, volte à análise microscópica. Corresponde à
  solicitação complementar do CARE-RF007 (UC016/UC017).
- **Decisão:** são dois mecanismos **distintos**, que não se misturam:
  - **Devolução do parecer (D-003):** corrige o texto do parecer do residente. O
    caso permanece na Microscopia.
  - **Retorno a outra etapa ("Não"):** pede nova execução técnica em outro setor e
    gera um evento próprio de solicitação complementar, vinculado ao caso.
- **Escopo desta rodada:** o retorno a outra etapa continua **fora** desta rodada
  (complementos diagnósticos, UC016/UC017). Por ora, a tela de revisão do
  patologista oferece só aprovar e devolver. Não usar a devolução para simular um
  complemento.
- **A confirmar:** a rotina real do SAP para o retorno ao residente (D-003), já
  que o fluxograma não o mostra.

## D-005. Recebimento do caso na etapa de Microscopia

- **Situação:** EM ABERTO.
- **Observação:** o fluxograma TO-BE tem o passo "ler código da amostra e
  registrar recebimento no Sistema AP" ao entrar na Microscopia, e o CARE-RF010
  prevê o mesmo para cada setor. O roteiro descreve apenas uma fila de casos em
  `EM_MICROSCOPIA`.
- **Decidir:** se o residente registra o recebimento (leitura da etiqueta) antes
  de abrir o caso, e se isso é parte desta rodada.
- **Provisório (`add-microscopy-opinion-review`):** sem recebimento, o primeiro rascunho
  salvo marca o início da ocorrência `MICROSCOPIA` (EM_ANDAMENTO); se o parecer for enviado
  sem rascunho anterior, a ocorrência é iniciada e concluída no envio.

## D-006. Registro do parecer no AGHU

- **Situação:** EM ABERTO.
- **Observação:** o fluxograma TO-BE traz "registrar parecer preliminar no AGHU".
  O Sistema AP só **lê** o AGHU e não escreve nele. Entende-se que o registro no
  AGHU é feito manualmente, copiando o texto salvo no Sistema AP.
- **Decidir/confirmar:** se a interface deve oferecer apoio à cópia do texto para
  o AGHU, como previsto para a macroscopia (CARE-RF014).

## D-007. Fila da Microscopia

- **Data:** 2026-12-03. **Origem:** elaboração do change `microscopy-queue`
  (`openspec/changes/microscopy-queue/`), a confirmar pelo responsável da frente.
- **Proposta:**
  1. **Elegibilidade:** casos `HP` com status `EM_MICROSCOPIA` e etapa `MICROSCOPIA`.
     Outros tipos (CG, CCV, CO, Revisão) ficam fora desta rodada.
  2. **Quem consulta:** nova permissão `microscopia:consultar` para residente e
     patologista/preceptor **e coordenação/administrador** (regra do responsável da
     frente, 2026-12-03: administrador acessa tudo, exceto liberar laudo; aqui ele só
     consulta, sem parecer, aprovação ou devolução).
  3. **Ordenação:** urgentes primeiro e, em cada grupo, os mais antigos na etapa
     primeiro (lista de trabalho). É uma premissa, diferente da Consulta de casos
     (mais recentes primeiro).
  4. **Quem vê a fila:** todos os residentes e patologistas veem a mesma fila. O
     campo "Patologista Designado" da planilha (condicional) não filtra a fila
     nesta rodada.
  5. **Dados de demonstração:** como nenhuma frente move casos HP para
     `EM_MICROSCOPIA`, a demonstração reaproveita o fixture fictício existente
     (`reception_demo.json`, caso `HP-0005/26`), carregado só com o provider mock em
     desenvolvimento/teste e nunca como fallback. Os testes criam os próprios casos.
     Não há marca de "simulado" por caso, pois todo o fixture é fictício.
- **Fora do change:** onde o patologista encontra casos `AGUARDANDO_APROVACAO` (vai
  para o change de revisão) e o recebimento na etapa (D-005).
- **Referências:** roteiro, seções 6.2 e 1 (integrações provisórias); CARE-RF011.

## D-008. Aprovação do parecer conclui o caso (MVP)

- **Situação:** PROVISÓRIA. **Data:** 2026-12-10. **Origem:** responsável pela frente, para o
  demo day; change `add-microscopy-opinion-review`.
- **Decisão:** no MVP, a aprovação do parecer preliminar pelo patologista/preceptor
  **conclui o caso**. Não há etapa separada de laudo final nem documento de laudo (RF025).
- **Contrato (o que o Painel da Coordenação já espera):**
  1. a ocorrência `APROVACAO` em `ap_casos_etapa` é concluída com data/hora (`concluida_em`);
  2. a ocorrência `ARQUIVO` é aberta via `proxima_etapa` (`src/helpers/fluxo_helper.py`);
  3. o status do caso passa a `LAUDO_CONCLUIDO`, atribuído explicitamente (não por
     `STATUS_CASO_POR_ETAPA["ARQUIVO"]`, que daria `EM_ARQUIVAMENTO`);
  4. o parecer aprovado (status `APROVADO`, com patologista e data/hora) é o laudo do caso;
  5. o histórico recebe o evento "Laudo concluído" e a auditoria, a ação `LAUDO_CONCLUIDO`.
- **Não é liberação no AGHU (D-006):** a liberação oficial continua manual, pelo
  patologista, no AGHU. Nada é escrito no AGHU.
- **Revisar quando:** a frente de Laudo definir o laudo final (texto próprio, conclusão
  separada da aprovação, documento para impressão) ou o SAP validar o fluxo.
- **Referências:** CARE-RF015, CARE-RF017; `openspec/changes/add-coordination-dashboard/design.md`
  ("Dependências").
