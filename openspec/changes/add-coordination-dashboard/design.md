## Decisões

- **Fonte de dados:** `ap_casos` (status e marca `urgente` do payload) e `ap_casos_etapa`. O provider não lê `ap_solicitacoes`, onde ficam nome, prontuário e nascimento; assim a resposta não tem como carregar dado do paciente. A resposta também não traz número interno nem código AGHU (só agregados).
- **Caso ativo numa etapa:** a ocorrência PENDENTE ou EM_ANDAMENTO mais recente do caso, desde que o caso não esteja `DEVOLVIDO`, `CANCELADO` ou `ARQUIVADO` (mesma regra das filas setoriais, mais o arquivado). Um caso `LAUDO_CONCLUIDO` com Arquivo pendente conta como ativo no Arquivo.
- **Entrada na etapa:** conclusão da ocorrência anterior do caso (quando foi encaminhado); sem ela, `iniciada_em`; sem este, `criado_em`. Uma ocorrência PENDENTE ainda não tem `iniciada_em`, então usar só o início subestimaria a espera na fila.
- **Laudo concluído:** caso com status `LAUDO_CONCLUIDO`, datado pela conclusão mais recente da etapa `APROVACAO`. "Hoje" é o dia civil de Recife (UTC−3, sem horário de verão); "últimos 7 dias" vai de 00h de seis dias atrás até agora.
- **Tempo alto:** comparado ao prazo padrão por etapa (`PRAZO_ETAPA_HORAS`, igual ao do frontend). Valores **provisórios** até validação do SAP (RF022).
- **Sem mock:** o serviço do painel usa sempre a API, inclusive com `VITE_AP_SERVICE_MODE=mock`; indicadores simulados não devem ser mostrados à gestão.

## Dependências

- **Aprovação do laudo (escopo do Pedro, branch `feat/microscopia-parecer`, cards MIC-0002 e LAU-0001):** a contagem de laudos concluídos (hoje e últimos 7 dias) depende de a ação de aprovação, ao ser implementada:
  1. concluir a ocorrência `APROVACAO` em `ap_casos_etapa`, gravando a data/hora em `concluida_em`;
  2. colocar o caso em `LAUDO_CONCLUIDO`;
  3. abrir a ocorrência `ARQUIVO` via `proxima_etapa` de `src/helpers/fluxo_helper.py`, como o Processamento faz ao encaminhar para a Microscopia (`processamento_controller.py`).

  Até lá, só os casos da carga de demonstração entram nessa contagem. Este change não cria endpoint, permissão nem helper de aprovação.
