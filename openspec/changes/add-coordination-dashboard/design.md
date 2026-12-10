## Decisões

- **Fonte de dados:** `ap_casos` (status e marca `urgente` do payload) e `ap_casos_etapa`. De `ap_solicitacoes`, onde ficam nome, prontuário e nascimento, o provider só faz um `COUNT(DISTINCT codigo_solicitacao)`: nenhuma coluna é lida para o Python, então a resposta não tem como carregar dado do paciente. A resposta também não traz número interno nem código AGHU (só agregados).
- **Linha da Recepção:** mostra as solicitações aguardando recebimento, com a mesma regra do contador do menu (códigos AGHU distintos em `AGUARDANDO_RECEBIMENTO`). Urgentes, tempo médio/máximo e prazo ficam vazios ("—"). A urgência está no payload da solicitação, junto com os dados do paciente, e o AGHU só fornece a data da solicitação, sem a hora; não há dado confiável para medir a espera sem ler o payload. As solicitações não entram no total de casos ativos. Hoje nenhum caso fica com ocorrência RECEPCAO ativa (a Recepção grava RECEPCAO já concluída); se ficar, ele conta só nos totais.
- **Ordem das etapas:** a de `ETAPAS` em `frontend/src/constants/ap.ts` (Congelação e IHQ na posição do fluxo, não no fim), aplicada no backend e repetida na tela.
- **Caso ativo numa etapa:** a ocorrência PENDENTE ou EM_ANDAMENTO mais recente do caso, desde que o caso não esteja `DEVOLVIDO`, `CANCELADO` ou `ARQUIVADO` (mesma regra das filas setoriais, mais o arquivado). Um caso `LAUDO_CONCLUIDO` com Arquivo pendente conta como ativo no Arquivo.
- **Entrada na etapa:** conclusão da ocorrência anterior do caso (quando foi encaminhado); sem ela, `iniciada_em`; sem este, `criado_em`. Uma ocorrência PENDENTE ainda não tem `iniciada_em`, então usar só o início subestimaria a espera na fila.
- **Laudo concluído:** caso com status `LAUDO_CONCLUIDO`, `EM_ARQUIVAMENTO` ou `ARQUIVADO`, datado pela conclusão mais recente da etapa `APROVACAO` (o Arquivo vem depois e não tira o caso da contagem). "Hoje" é o dia civil de Recife (UTC−3, sem horário de verão); "últimos 7 dias" vai de 00h de seis dias atrás até agora.
- **Tempo alto:** comparado ao prazo padrão por etapa (`PRAZO_ETAPA_HORAS`, igual ao do frontend). Valores **provisórios** até validação do SAP (RF022).
- **Sem mock:** o serviço do painel usa sempre a API, inclusive com `VITE_AP_SERVICE_MODE=mock`; indicadores simulados não devem ser mostrados à gestão.

## Dependências

- **Aprovação do laudo (escopo do Pedro, branch `feat/microscopia-parecer`, cards MIC-0002 e LAU-0001):** a contagem de laudos concluídos (hoje e últimos 7 dias) depende de a ação de aprovação, ao ser implementada:
  1. concluir a ocorrência `APROVACAO` em `ap_casos_etapa`, gravando a data/hora em `concluida_em`;
  2. colocar o caso em `LAUDO_CONCLUIDO`;
  3. abrir a ocorrência `ARQUIVO` via `proxima_etapa` de `src/helpers/fluxo_helper.py`, como o Processamento faz ao encaminhar para a Microscopia (`processamento_controller.py`).

  Até lá, nenhum caso novo entra nessa contagem. A carga de demonstração (`reception_demo.json`) tem datas fixas (setembro e outubro de 2026): seus casos antigos aparecem acima do prazo e não entram em "concluídos hoje" (nem nos últimos 7 dias). A carga demo não é alterada por este change. Este change também não cria endpoint, permissão nem helper de aprovação.

## Pendências

- **Quebra por tipo de exame:** as contagens somam todos os tipos (HP, CG, CCV, CO, IHQ), como a tela informa. Separar por tipo (filtro ou colunas) fica para um próximo change.
