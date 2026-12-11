/**
 * Tipos de domínio do Sistema de Anatomia Patológica (AP).
 *
 * Os nomes de entidades, campos e códigos seguem `docs/especificacao/04-modelo-dados.md`,
 * convertidos para camelCase. Datas são strings ISO 8601.
 */

// ---------------------------------------------------------------------------
// Domínios controlados
// ---------------------------------------------------------------------------

/** Tipos de exame (tabela `tipo_exame`). IHQ é complementar: nunca vira caso próprio. */
export type TipoExame = 'HP' | 'CG' | 'CCV' | 'CO' | 'REVISAO' | 'IHQ';

/** Tipos que originam um `caso_ap`. */
export type TipoCasoPrincipal = Exclude<TipoExame, 'IHQ'>;

/** Etapas do fluxo (tabela `etapa`). */
export type EtapaCodigo =
  | 'RECEPCAO'
  | 'MACROSCOPIA'
  | 'CONGELACAO'
  | 'PROCESSAMENTO'
  | 'IHQ'
  | 'TRIAGEM_CITO'
  | 'MICROSCOPIA'
  | 'APROVACAO'
  | 'ARQUIVO'
  | 'EXTERNO';

/** Status operacionais do caso (`caso_ap.status`). */
export type StatusCaso =
  | 'RECEBIDO'
  | 'EM_MACROSCOPIA'
  | 'EM_CONGELACAO'
  | 'EM_PROCESSAMENTO'
  | 'EM_IHQ'
  | 'IHQ_AGUARDANDO_EXTERNO'
  | 'EM_MICROSCOPIA'
  | 'AGUARDANDO_APROVACAO'
  | 'LAUDO_CONCLUIDO'
  | 'EM_ARQUIVAMENTO'
  | 'ARQUIVADO'
  | 'DEVOLVIDO'
  | 'CANCELADO';

/** Origem do atendimento/material (`solicitacao_aghu.origem`). */
export type OrigemAtendimento = 'AMBULATORIO' | 'INTERNACAO' | 'CIRURGIA' | 'EXTERNO';

/** Códigos de status do item no AGHU (`cod_status_item`, ver `data/dicionario_dados.md`). */
export type CodStatusItemAghu = 'LI' | 'AC' | 'EX' | 'AE' | 'CA' | 'CO' | 'EC' | 'PE';

/** Situação local da solicitação AGHU diante da recepção do SAP. */
export type SituacaoRecepcaoSolicitacao = 'AGUARDANDO_RECEBIMENTO' | 'RECEBIDA' | 'DEVOLVIDA' | 'CANCELADA';

/** Resultado da conferência (`conferencia_recebimento.resultado`). */
export type ResultadoConferencia = 'ACEITA' | 'REJEITADA' | 'PENDENTE';

/** Situação da execução de uma etapa (`caso_etapa.status`). */
export type StatusEtapaCaso = 'PENDENTE' | 'EM_ANDAMENTO' | 'CONCLUIDA' | 'CONCLUIDA_EXTERNAMENTE' | 'DISPENSADA';

/** Tipos de item material (`item_material.tipo_item`). */
export type TipoItemMaterial = 'AMOSTRA' | 'FRAGMENTO' | 'BLOCO' | 'CELL_BLOCK' | 'LAMINA';

/** Origem do item material (`item_material.origem`). */
export type OrigemItemMaterial = 'ROTINA' | 'COMPLEMENTAR' | 'EXTERNA' | 'CONGELACAO';

/** Status do item material (`item_material.status`). */
export type StatusItemMaterial =
  | 'DISPONIVEL'
  | 'EM_PROCESSAMENTO'
  | 'EM_USO'
  | 'ARQUIVADO'
  | 'EMPRESTADO'
  | 'DESCARTADO_CONFORME_REGRA';

/** Catálogo de tipos de não conformidade (`tipo_nao_conformidade.codigo`). */
export type TipoNaoConformidadeCodigo =
  | 'SEM_SOLICITACAO_OU_ETIQUETA'
  | 'EXAME_NAO_CORRESPONDE_MATERIAL'
  | 'FALTA_DESCRICAO_FRASCO'
  | 'IDENTIFICACAO_ILEGIVEL'
  | 'NUMERACAO_FRASCOS_DIVERGENTE'
  | 'QUANTIDADE_FRASCOS_DIVERGENTE'
  | 'LATERALIDADE_DIVERGENTE'
  | 'FALTA_CARIMBO_ASSINATURA'
  | 'ACONDICIONAMENTO_INADEQUADO'
  | 'SOLICITACOES_DUPLICADAS'
  | 'PECAS_NAO_DESCRITAS'
  | 'SISCAN_INCORRETO'
  | 'SEM_AGENDAMENTO_CMCE'
  | 'OUTROS';

/** Status da não conformidade (`nao_conformidade.status`). */
export type StatusNaoConformidade = 'ABERTA' | 'EM_TRATAMENTO' | 'RESOLVIDA' | 'CANCELADA';

/** Situação da devolução (`devolucao.status`). */
export type SituacaoDevolucao = 'AGUARDANDO_NOVA_AMOSTRA' | 'NOVA_AMOSTRA_RECEBIDA' | 'ENCERRADA';

/** Status da IHQ (`exame_ihq.status`). */
export type StatusExameIhq =
  | 'SOLICITADA'
  | 'EM_EXECUCAO_INTERNA'
  | 'AGUARDANDO_EXTERNO'
  | 'RESULTADO_RECEBIDO'
  | 'RESULTADO_REGISTRADO'
  | 'RETORNADA_MICROSCOPIA'
  | 'CANCELADA';

/** Categorias da trilha de auditoria (`audit_logs`). */
export type CategoriaAuditoria = 'SEGURANCA' | 'NEGOCIO_CLINICO' | 'CONFIGURACAO';

/** Formatos de impressão física disponíveis no navegador. */
export type TipoImpressao = 'ETIQUETAS' | 'FICHA_TRABALHO';

// ---------------------------------------------------------------------------
// Entidades
// ---------------------------------------------------------------------------

/** Usuário responsável por uma ação (vem sempre da sessão, nunca digitado). */
export interface Responsavel {
  login: string;
  nome: string;
}

/** Amostra de uma solicitação AGHU (uma linha da view do AGHU). */
export interface AmostraAghu {
  /** `numero_amostra`: sequencial da amostra dentro da solicitação. */
  numeroAmostra: string;
  /** `sigla_exame` solicitado para a amostra. */
  siglaExame: string;
  /** `nome_exame` solicitado para a amostra. */
  nomeExame: string;
  /** `descricao_material`: pode vir vazia (exame CITO). */
  descricaoMaterial: string;
  /** `cod_status_item` (ver `STATUS_ITEM_AGHU`). */
  codStatusItem: string;
  /** `status_item_exame` como veio do AGHU. */
  statusItemDescricao: string;
}

/**
 * Grupo de amostras de um mesmo tipo de exame dentro de uma solicitação AGHU.
 *
 * A conferência é feita por solicitação, mas cada tipo de exame (HP, CG, CCV, CO, IHQ) é recebido,
 * devolvido e cancelado como uma unidade: todas as amostras do tipo juntas, gerando um caso (ou
 * um vínculo de IHQ). Tipos diferentes da mesma solicitação podem ser recebidos em momentos
 * diferentes. Somente leitura no SAP.
 */
export interface SolicitacaoAghu {
  /** Chave do grupo: `<codigoSolicitacao>:<tipoExame>` (ex.: "1479377:HP"). */
  id: string;
  /** Código da solicitação no AGHU (repete-se entre os exames da mesma solicitação). */
  codigoSolicitacao: string;
  /** Vazio para Paciente Externo. */
  prontuario: string;
  /** Nome completo do paciente, como veio do AGHU. */
  nomePaciente: string;
  /** Data de nascimento (AAAA-MM-DD). Pode vir vazia. */
  dataNascimento: string;
  /** Nulo quando a origem do AGHU não é reconhecida. */
  origem: OrigemAtendimento | null;
  unidade: string;
  /** Vazia para Paciente Externo. */
  especialidade: string;
  /** Data da solicitação (AAAA-MM-DD, sem hora). */
  dataSolicitacao: string;
  /** Siglas distintas dos exames das amostras do grupo (ex.: "MBIOP, MPCIR"). */
  siglaExame: string;
  /** Nomes distintos dos exames das amostras do grupo. */
  nomeExame: string;
  /** Tipo de exame do SAP identificado a partir das siglas do AGHU (define o grupo). */
  tipoExameSugerido: TipoExame;
  informacoesClinicas: string;
  /** Amostras do exame, em ordem de número. */
  amostras: AmostraAghu[];
  situacaoRecepcao: SituacaoRecepcaoSolicitacao;
  cancelamento?: CancelamentoExame;
  /** Caso criado a partir do exame (casos principais). */
  casoNumero?: string;
  /** IHQ registrada a partir do exame e o caso de origem. */
  ihqCodigo?: string;
  ihqCasoNumero?: string;
  /** Devolução que encerrou o exame na recepção. */
  devolucaoId?: number;
  /** Ocorrência anterior preservada após a regularização do grupo. */
  devolucaoRegularizada?: DevolucaoRegularizada;
}

/** Metadados imutáveis da devolução regularizada que reabriu o grupo. */
export interface DevolucaoRegularizada {
  id: number;
  situacao: SituacaoDevolucao;
  devolvidaEm: string;
  regularizadaEm: string;
  tipo?: TipoNaoConformidadeCodigo;
  descricao?: string;
  observacao?: string;
  unidadeOrigem?: string;
  rejeicaoNaRecepcao: boolean;
}

/** Conferência de recebimento (`conferencia_recebimento`). */
export interface ConferenciaRecebimento {
  id: number;
  /** Chave do exame conferido (`SolicitacaoAghu.id`). */
  solicitacaoId: string;
  /** Código da solicitação no AGHU. */
  solicitacaoCodigo: string;
  casoNumero?: string;
  /** Números das amostras conferidas. */
  amostras: string[];
  resultado: ResultadoConferencia;
  observacao?: string;
  conferidoPor: Responsavel;
  conferidoEm: string;
}

/** Item da árvore de materiais (`item_material`). */
export interface ItemMaterial {
  /** Código único do item (`codigo_item`), usado no código de barras. */
  codigo: string;
  tipoItem: TipoItemMaterial;
  rotulo: string;
  descricao?: string;
  /** Número da amostra no AGHU (apenas amostras-raiz recebidas). */
  numeroAmostraAghu?: string;
  /** Cassete (`BLOCO`) da clivagem: fragmentos de 1 a 10 ou “Vários”. */
  quantidadeFragmentos?: number | null;
  fragmentosVarios?: boolean;
  /** Códigos do catálogo de colorações especiais; a H&E é implícita. */
  coloracoesEspeciais?: string[];
  /** Lâmina (`LAMINA`) do Processamento: coloração em código (`HE`, `GIEMSA`…). */
  coloracao?: string;
  origem: OrigemItemMaterial;
  status: StatusItemMaterial;
  criadoPor: Responsavel;
  criadoEm: string;
  filhos: ItemMaterial[];
}

/** Passagem do caso por uma etapa (`caso_etapa`). */
export interface CasoEtapa {
  id?: number;
  etapa: EtapaCodigo;
  sequencia: number;
  status: StatusEtapaCaso;
  codigoInternoIhq?: string;
  iniciadaEm?: string;
  concluidaEm?: string;
  responsavelInicio?: Responsavel;
  responsavelFim?: Responsavel;
  observacao?: string;
}

/** Par rótulo/valor exibido nas abas somente leitura das etapas. */
export interface CampoRegistro {
  rotulo: string;
  valor: string;
}

/** Registro técnico/diagnóstico de uma etapa posterior à recepção (somente leitura neste fluxo). */
export interface RegistroEtapa {
  etapa: EtapaCodigo;
  titulo: string;
  campos: CampoRegistro[];
  texto?: string;
  responsavel: Responsavel;
  registradoEm: string;
}

/** Evento imutável da linha do tempo do caso (`historico_caso`). */
export interface HistoricoCaso {
  id: number;
  evento: string;
  titulo: string;
  descricao?: string;
  setor: string;
  usuario: Responsavel;
  ocorridoEm: string;
}

/** IHQ vinculada ao caso de origem (`exame_ihq`). */
export interface ExameIhq {
  codigoInternoIhq: string;
  status: StatusExameIhq;
  solicitacaoAghuCodigo: string;
  recebidaEm: string;
  registradaPor: Responsavel;
  anticorpos: string[];
  laboratorioExterno?: string;
  resultadoTecnico?: string;
  observacaoTecnica?: string | null;
  concluidaTecnicamenteEm?: string | null;
  observacao?: string;
  cancelamento?: Cancelamento;
  rodadas?: RodadaIhqResumo[];
}

/** Não conformidade (`nao_conformidade`). */
export interface NaoConformidade {
  id: number;
  casoNumero?: string;
  solicitacaoCodigo?: string;
  /** Grupos de exame associados à ocorrência na conferência. */
  solicitacaoIds?: string[];
  tipo: TipoNaoConformidadeCodigo;
  /** Texto informado quando o tipo é "Outros" (vazio nos demais). */
  descricao: string;
  /** Observação opcional. */
  observacao?: string;
  setor: string;
  /** Etapa em que foi identificada, como exibida ao usuário (ex.: "Recepção (conferência)"). */
  etapa: string;
  etapaCodigo: EtapaCodigo;
  unidadeOrigem: string;
  registradoPor: Responsavel;
  registradoEm: string;
  status: StatusNaoConformidade;
}

/** Devolução do material à unidade de origem (`devolucao`). */
export interface Devolucao {
  id: number;
  naoConformidadeId: number;
  casoNumero?: string;
  solicitacaoCodigo?: string;
  /** Grupos de exame associados à devolução quando ela ocorre na conferência. */
  solicitacaoIds?: string[];
  unidadeOrigem: string;
  devolvidoPor: Responsavel;
  novaAmostraSolicitada: boolean;
  situacao: SituacaoDevolucao;
  devolvidaEm: string;
}

/** Cancelamento administrativo do caso (`cancelamento`). */
export interface Cancelamento {
  motivo: string;
  canceladoPor: Responsavel;
  canceladoEm: string;
}

/** Caso de anatomia patológica (`caso_ap`) com suas relações para exibição. */
export interface CasoAp {
  numeroInterno: string;
  tipoExame: TipoCasoPrincipal;
  casoOrigemNumero?: string | null;
  tipoDerivacao?: 'REVISAO' | null;
  casoOrigem?: CasoOrigemResumo | null;
  examesDerivados?: ExameDerivadoResumo[];
  /** Cópia da solicitação AGHU que originou o caso. */
  solicitacao: SolicitacaoAghu;
  status: StatusCaso;
  /** Etapa atual; `null` quando o fluxo terminou (arquivado). */
  etapaAtual: EtapaCodigo | null;
  etapaAtualDesde: string;
  dataEntradaSap: string;
  responsavelEntrada: Responsavel;
  urgente: boolean;
  procedimento: string;
  quantidade: number;
  observacoes?: string;
  conferencia?: ConferenciaRecebimento;
  etapas: CasoEtapa[];
  registros: RegistroEtapa[];
  /** Versões do laudo macroscópico, da 1 à vigente (add-macroscopy-report). */
  laudoMacroscopico?: LaudoMacroscopicoVersao[];
  materiais: ItemMaterial[];
  ihqs: ExameIhq[];
  naoConformidades: NaoConformidade[];
  devolucoes: Devolucao[];
  cancelamento?: Cancelamento;
  historico: HistoricoCaso[];
  plantaoAcionadoEm?: string;
}

/** Dados específicos necessários para imprimir uma etiqueta de caso ou IHQ recebida. */
export interface DadosEtiquetaRecepcao {
  numeroInterno: string;
  tipoExame: TipoExame;
  solicitacao: SolicitacaoAghu;
  urgente: boolean;
  dataEntradaSap: string;
  materiais: ItemMaterial[];
}

/** Registro da trilha de auditoria (espelha `audit_logs` / `registrar_auditoria()`). */
export interface AuditLog {
  id: number;
  usuario: Responsavel;
  categoria: CategoriaAuditoria;
  acao: string;
  recurso: string;
  dadosAnteriores: Record<string, unknown> | null;
  dadosNovos: Record<string, unknown> | null;
  ocorridoEm: string;
}

/** Devolução com a não conformidade que a originou, para a tela de rejeições e devoluções. */
export interface DevolucaoDetalhada extends Devolucao {
  naoConformidade: NaoConformidade;
  /** `true` quando a devolução ocorreu na recepção, antes de existir caso. */
  rejeicaoNaRecepcao: boolean;
}

// ---------------------------------------------------------------------------
// Entradas das operações
// ---------------------------------------------------------------------------

/** Confirmação da entrada de um caso principal. */
export interface ConfirmarEntradaInput {
  /** Chave do exame recebido (`SolicitacaoAghu.id`). */
  solicitacaoId: string;
  tipoExame: TipoCasoPrincipal;
  urgente: boolean;
  procedimento?: string;
  observacoes?: string;
  casoOrigemNumero?: string;
  tipoDerivacao?: 'REVISAO';
  divergenciaConfirmada?: boolean;
}

/** Resumo navegável da origem de uma Revisão derivada. */
export interface CasoOrigemResumo {
  numeroInterno: string;
  tipoExame: TipoCasoPrincipal;
  status: StatusCaso;
  dataEntradaSap: string;
  nomePaciente: string;
  prontuario: string;
}

/** Projeção de apresentação que unifica IHQs e casos derivados. */
export interface ExameDerivadoResumo {
  codigoInterno: string;
  numeroInterno?: string;
  tipo: 'IHQ' | 'REVISAO';
  status: string;
  data?: string;
  solicitacaoAghuCodigo?: string;
  navegavel: boolean;
}

/** Confirmação de uma IHQ vinculada a um caso existente. */
export interface VincularIhqInput {
  /** Chave do exame recebido (`SolicitacaoAghu.id`). */
  solicitacaoId: string;
  casoOrigemNumero: string;
  /** Confirmação explícita quando o prontuário do caso difere do da solicitação. */
  divergenciaConfirmada: boolean;
  observacoes?: string;
}

/** Onde a não conformidade foi identificada. */
export type ContextoNaoConformidade =
  | { tipo: 'SEM_ETIQUETA' }
  /** Conferência: devolve os grupos (tipos de exame) pendentes indicados. */
  | { tipo: 'SOLICITACAO'; solicitacaoIds: string[] }
  | { tipo: 'CASO'; casoNumero: string };

/** Registro de não conformidade com a devolução obrigatória. */
export interface RegistrarNaoConformidadeInput {
  contexto: ContextoNaoConformidade;
  tipo: TipoNaoConformidadeCodigo;
  /** Obrigatória quando o tipo é "Outros". */
  descricao?: string;
  observacao?: string;
  /** Exigida quando não há solicitação nem caso. */
  unidadeOrigem?: string;
  novaAmostraSolicitada: boolean;
}

// ---------------------------------------------------------------------------
// Resultados das operações
// ---------------------------------------------------------------------------

/** Resultado da leitura de uma solicitação na recepção. */
export type LeituraSolicitacao =
  /** A solicitação tem tipos de exame aguardando recebimento: abre a conferência da solicitação. */
  | {
      tipo: 'PENDENTE';
      codigoSolicitacao: string;
      exames: SolicitacaoAghu[];
      /** Número da amostra bipada (quando extraído de código de 10 dígitos ou formato código-amostra). */
      amostraBipada?: string | null;
      /** ID do grupo pendente correspondente à amostra bipada. */
      grupoSelecionadoId?: string | null;
      /** Lista com o grupo pendente correspondente à amostra bipada (ou vazia). */
      examesFiltrados?: SolicitacaoAghu[];
      /** Metadados quando a amostra bipada pertence a grupo já recebido/devolvido. */
      amostraBipadaSituacao?: AmostraBipadaSituacao | null;
    }
  /** Todos os exames da solicitação já foram recebidos. */
  | { tipo: 'RECEBIDA'; solicitacao: SolicitacaoAghu; recebimentos: RecebimentoExame[]; amostraBipada?: string | null }
  | {
      tipo: 'DEVOLVIDA';
      solicitacao: SolicitacaoAghu;
      devolvidaEm: string;
      tipoNaoConformidade: TipoNaoConformidadeCodigo;
      amostraBipada?: string | null;
    }
  | { tipo: 'CANCELADA'; solicitacao: SolicitacaoAghu; cancelamentos: (CancelamentoExame | undefined)[]; amostraBipada?: string | null }
  | { tipo: 'NAO_ENCONTRADA' };

/** Situação da amostra bipada que pertence a um grupo já tratado (recebido/devolvido). */
export interface AmostraBipadaSituacao {
  grupoId: string;
  tipoExame: TipoExame;
  situacaoRecepcao: SituacaoRecepcaoSolicitacao;
  casoNumero?: string;
  ihqCodigo?: string;
  devolucaoId?: number;
  cancelamento?: CancelamentoExame;
}

/** Metadados administrativos do cancelamento de um grupo de exame. */
export interface CancelamentoExame {
  motivo: string;
  canceladoPor: Responsavel;
  canceladoEm: string;
}

/** Exame já recebido e o caso (ou IHQ) que gerou. */
export interface RecebimentoExame {
  siglaExame: string;
  nomeExame: string;
  /** Caso criado, ou caso de origem da IHQ. */
  casoNumero: string;
  ihqCodigo?: string;
}

/** Caso resumido para a lista de resultados da busca global (F2). */
export interface CasoResumoBusca {
  numeroInterno: string;
  tipoExame: TipoCasoPrincipal;
  nomePaciente: string;
  prontuario: string;
  /** Código da solicitação AGHU que originou o caso. */
  codigoSolicitacao: string;
  status: StatusCaso;
}

/** Resultado da busca global de casos: os primeiros itens e o total encontrado. */
export interface ResultadoBuscaCasos {
  itens: CasoResumoBusca[];
  total: number;
}

/** Resultado da confirmação na recepção. */
export type ResultadoRecepcao =
  | { tipo: 'CASO'; caso: CasoAp; etiqueta: DadosEtiquetaRecepcao }
  | { tipo: 'IHQ'; caso: CasoAp; ihq: ExameIhq; etiqueta: DadosEtiquetaRecepcao };

/** Caso elegível como origem de uma IHQ. */
export interface CasoElegivelIhq {
  numeroInterno: string;
  tipoExame: TipoCasoPrincipal;
  nomePaciente: string;
  prontuario: string;
  descricaoMaterial: string;
  status: StatusCaso;
  elegivel: boolean;
  motivoInelegivel?: string;
}

/* ------------------------------------------------------------------------------------------------
 * Macroscopia (change add-macroscopy-worklist)
 * ---------------------------------------------------------------------------------------------- */

/** Filtro da fila da bancada (`GET /api/ap/macroscopia/fila?situacao=`). */
export type SituacaoFilaMacroscopia = 'PENDENTE' | 'EM_ANDAMENTO' | 'TODAS';

/** Ocorrência reaberta por retorno; o tipo separa o retorno técnico do retorno por erro (11/11). */
export interface RetornoEtapa {
  codigo: string;
  tipo: 'TECNICO' | 'ERRO';
  rotulo: string;
  motivo: string | null;
}

/** Linha da fila da Macroscopia: resumo do caso, da solicitação e da ocorrência ativa. */
export interface ItemFilaMacroscopia {
  numeroInterno: string;
  tipoExame: TipoCasoPrincipal;
  status: StatusCaso;
  codigoSolicitacao: string;
  nomePaciente: string;
  prontuario: string;
  procedimento: string;
  /** Descrições do material de cada amostra, como vieram do AGHU. */
  materiais: string[];
  quantidadeAmostras: number;
  urgente: boolean;
  dataSolicitacao: string;
  dataEntradaSap: string;
  /** Desde quando o caso está na etapa (encaminhamento pela Recepção). */
  naEtapaDesde: string;
  situacao: Extract<StatusEtapaCaso, 'PENDENTE' | 'EM_ANDAMENTO'>;
  iniciadaEm?: string | null;
  responsavel?: Responsavel | null;
  /** Retorno técnico (revisão da peça) ou por erro (regularização após devolução), para o selo. */
  retorno?: RetornoEtapa | null;
}

/** Resposta da chegada na bancada; `registrada = false` quando o caso já estava em andamento. */
export interface ResultadoChegadaMacroscopia {
  registrada: boolean;
  ocorrencia: CasoEtapa;
  assumidoPor?: Responsavel | null;
  caso: CasoAp;
}

/** Rota inicial do processamento indicada na macroscopia (`registro_macroscopia.rota_processamento`). */
export type RotaProcessamento = 'HISTOTECNICO' | 'MANUAL';

/** Amostra recebida: item-raiz da árvore de materiais, com número e descrição do material vindos do AGHU. */
export interface AmostraMacroscopia {
  /** `codigo` do item da amostra (`ApItemMaterial`); chave da descrição e pai dos cassetes. */
  codigoAmostra: string;
  numeroAmostra: string;
  descricaoMaterial: string;
}

/** Motivo de uma amostra sem cassete; sem cassete nem motivo, a macroscopia não conclui. */
export type JustificativaSemCassete = 'MATERIAL_EM_FIXADOR' | 'MATERIAL_INSUFICIENTE';

/** Cassete da clivagem: item `BLOCO` filho da amostra, com letra na sequência do caso. */
export interface CasseteMacroscopia {
  /** Código interno opaco do item (`ap_itens_material.codigo`). */
  codigo: string;
  codigoAmostra: string;
  /** Letra no caso (A, B…), com subdivisão opcional (B1, B2…). */
  rotulo: string;
  quantidadeFragmentos: number | null;
  /** Mais de 10 fragmentos (18/11). */
  fragmentosVarios: boolean;
  descricao: string | null;
  coloracoesEspeciais: string[];
  ocorrenciaMacroscopiaId: number;
  criadoPor: Responsavel;
  criadoEm: string;
}

/** Coloração especial do catálogo (provisório até a lista oficial do SAP). */
export interface ColoracaoEspecial {
  codigo: string;
  nome: string;
}

/** Descrição macroscópica de uma amostra (11/11: a descrição é por amostra). */
export interface DescricaoAmostraMacroscopia extends AmostraMacroscopia {
  texto: string;
  justificativaSemCassete?: JustificativaSemCassete | null;
  /** Máscara aplicada (só referência; o texto foi copiado). */
  mascaraTextoId?: number | null;
  /** Retrato dos cassetes gravado na conclusão. */
  cassetes?: Pick<CasseteMacroscopia, 'codigo' | 'rotulo' | 'quantidadeFragmentos' | 'fragmentosVarios' | 'descricao' | 'coloracoesEspeciais'>[];
}

/** Registro da macroscopia (`registro_macroscopia`) em rascunho ou concluído. */
export interface RegistroMacroscopia {
  id: number;
  casoNumero: string;
  casoEtapaId: number;
  situacao: 'RASCUNHO' | 'CONCLUIDO';
  /** Controle otimista: a próxima gravação deve informar esta versão. */
  versao: number;
  tipoMaterial: string | null;
  descricoesAmostras: DescricaoAmostraMacroscopia[];
  /** Texto do laudo confirmado na conclusão, guardado no sistema (D1). */
  descricaoMacroscopica: string | null;
  sobraEmFixador: boolean | null;
  pesoGramas: number | null;
  medidas: string | null;
  rotaProcessamento: RotaProcessamento | null;
  responsavel: Responsavel;
  criadoEm: string;
  atualizadoEm: string;
  registradoEm: string | null;
}

/** Dados da tela da bancada (`GET /api/ap/macroscopia/registro?numero=`). */
export interface BancadaMacroscopia {
  caso: Pick<
    CasoAp,
    'numeroInterno' | 'tipoExame' | 'status' | 'etapaAtual' | 'urgente' | 'procedimento' | 'quantidade' | 'dataEntradaSap' | 'solicitacao'
  >;
  amostras: AmostraMacroscopia[];
  ocorrencia: CasoEtapa | null;
  registro: RegistroMacroscopia | null;
  /** Falso quando o caso não foi assumido, já foi concluído ou está bloqueado. */
  editavel: boolean;
  /** Cassetes ativos do caso, ordenados pelo rótulo. */
  cassetes: CasseteMacroscopia[];
  /** Versões do laudo; copiar e imprimir usam a vigente. */
  laudos: LaudoMacroscopicoVersao[];
  catalogoColoracoes: ColoracaoEspecial[];
  justificativasSemCassete: { codigo: JustificativaSemCassete; rotulo: string }[];
}

/** Formulário do registro; `versao = 0` quando ainda não há registro para a ocorrência. */
export interface RegistroMacroscopiaInput {
  numeroInterno: string;
  versao: number;
  tipoMaterial: string | null;
  descricoesAmostras: { codigoAmostra: string; texto: string; justificativaSemCassete: JustificativaSemCassete | null; mascaraTextoId?: number | null }[];
  sobraEmFixador: boolean | null;
  pesoGramas: number | null;
  medidas: string | null;
  rotaProcessamento: RotaProcessamento | null;
}

/** Campos editáveis de um cassete; fragmentos de 1 a 10 ou “Vários”, nunca os dois. */
export interface CasseteCamposInput {
  quantidadeFragmentos: number | null;
  fragmentosVarios: boolean;
  descricao: string | null;
  coloracoesEspeciais: string[];
}

/** Novo cassete; sem rótulo, o sistema sugere a próxima letra do caso. */
export interface NovoCasseteInput extends Partial<CasseteCamposInput> {
  numeroInterno: string;
  codigoAmostra: string;
  rotulo?: string;
}

/** Alteração de cassete (rótulo para subdividir ou corrigir). */
export interface AlterarCasseteInput extends CasseteCamposInput {
  numeroInterno: string;
  codigo: string;
  rotulo: string;
}

/** Resposta das operações de clivagem: a lista atualizada de cassetes do caso. */
export interface ClivagemMacroscopia {
  cassetes: CasseteMacroscopia[];
  criados?: number;
}

/** Conclusão: o formulário mais o texto do laudo confirmado. */
export interface ConcluirMacroscopiaInput extends RegistroMacroscopiaInput {
  textoLaudo: string;
}

// --- Processamento técnico (change add-technical-processing) -----------------------------

/** Lâmina gerada no Processamento: `ApItemMaterial` do tipo `LAMINA`, filha do cassete. */
export interface LaminaProcessamento {
  codigo: string;
  codigoCassete: string;
  /** `A.1`, `A.2`, `B1.1`: cassete de origem e ordem da lâmina no cassete. */
  rotulo: string;
  rotuloCassete: string;
  sequencia: number;
  /** Código do catálogo (`HE` ou coloração especial). */
  coloracao: string;
  ocorrenciaProcessamentoId: number;
  criadoPor: Responsavel;
  criadoEm: string;
}

/** Bancada do Processamento: caso, dados da macro, cassetes e lâminas. */
export interface BancadaProcessamento {
  caso: BancadaMacroscopia['caso'];
  amostras: AmostraMacroscopia[];
  ocorrencia: CasoEtapa | null;
  /** Última passagem concluída pelo Processamento (responsável e data/hora da conclusão). */
  ultimaConclusao: CasoEtapa | null;
  /** Falso quando o caso não foi assumido, já foi concluído, está bloqueado ou não é HP. */
  editavel: boolean;
  macroscopia: {
    tipoMaterial: string | null;
    rotaProcessamento: RotaProcessamento | null;
    sobraEmFixador: boolean | null;
    responsavel: Responsavel;
    registradoEm: string | null;
  } | null;
  cassetes: CasseteMacroscopia[];
  laminas: LaminaProcessamento[];
  /** H&E e colorações especiais, em código. */
  catalogoColoracoes: ColoracaoEspecial[];
}

/** Resposta das operações de lâmina: a lista atualizada (e quantas a sugestão criou). */
export interface LaminasProcessamento {
  laminas: LaminaProcessamento[];
  criadas?: number;
}

export interface NovaLaminaInput {
  numeroInterno: string;
  codigoCassete: string;
  coloracao: string;
}

// --- Não conformidade e retornos na Macroscopia (change add-macroscopy-return-flow) ------

/** A resposta sobre o AGHU decide o desfecho: devolver (não salvou) ou cancelar o exame (já salvou). */
export interface NaoConformidadeMacroscopiaInput {
  numeroInterno: string;
  tipo: TipoNaoConformidadeCodigo;
  descricao?: string | null;
  observacao?: string | null;
  macroSalvaNoAghu: boolean;
}

export interface ResultadoNaoConformidadeMacroscopia {
  desfecho: 'DEVOLVER_RECEPCAO' | 'CANCELAR_EXAME';
  caso: CasoAp;
}

// --- Laudo macroscópico versionado (change add-macroscopy-report) ------------------------

/** Versão do laudo (`registro_diagnostico`); a vigente é a única não substituída. */
export interface LaudoMacroscopicoVersao {
  id: number;
  casoNumero: string;
  tipo: 'LAUDO_MACROSCOPICO';
  casoEtapaId: number | null;
  registroMacroscopiaId: number | null;
  versao: number;
  versaoAnteriorId: number | null;
  texto: string;
  autor: Responsavel;
  registradoEm: string;
  motivoCorrecao: string | null;
  status: 'CONCLUIDO' | 'SUBSTITUIDO';
}

export interface CorrecaoLaudoInput {
  numeroInterno: string;
  texto: string;
  motivo: string;
  /** Versão vigente lida; se outra correção entrou antes, o servidor responde 409. */
  versaoVigente: number;
}

export interface LaudoMacroscopicoVersoes {
  vigente: LaudoMacroscopicoVersao;
  versoes: LaudoMacroscopicoVersao[];
}

// --- Máscaras de texto da macroscopia (change add-macroscopy-text-masks) -----------------

/** Lacuna `{{nome}}` (digitar) ou `{{nome: opção 1 | opção 2}}` (escolher). */
export interface LacunaMascara {
  nome: string;
  opcoes: string[];
}

export interface MascaraTexto {
  id: number;
  nome: string;
  tipoMaterial: string;
  etapa: 'MACROSCOPIA';
  texto: string;
  lacunas: LacunaMascara[];
  ativo: boolean;
  criadoPor: Responsavel;
  criadoEm: string;
  atualizadoPor: Responsavel;
  atualizadoEm: string;
}

export interface MascaraInput {
  nome: string;
  tipoMaterial: string;
  texto: string;
}

/** Item da fila de trabalho da Microscopia: caso HP em microscopia, sem o payload completo. */
export interface ItemFilaMicroscopia {
  numeroInterno: string;
  tipoExame: TipoCasoPrincipal;
  codigoSolicitacao: string;
  nomePaciente: string;
  prontuario: string;
  /** Resumo das descrições do material (ex.: "BIÓPSIA GÁSTRICA · ÚTERO"). */
  material: string;
  urgente: boolean;
  /** Data/hora de entrada na etapa atual (ISO). */
  etapaAtualDesde: string;
}

// --- Imuno-histoquímica (change add-ihq-execution) ---------------------------------------

/** Filtro de situação da fila da IHQ (`GET /api/ap/ihq/fila?situacao=`). */
export type SituacaoFilaIhq =
  | 'TODAS'
  | 'SOLICITADA'
  | 'EM_EXECUCAO_INTERNA'
  | 'AGUARDANDO_EXTERNO'
  | 'RESULTADO_RECEBIDO';

export interface FiltrosFilaIhq {
  situacao?: SituacaoFilaIhq;
  somenteUrgentes?: boolean;
  busca?: string;
}

export interface AnticorpoRodadaResumo {
  id: number;
  rodadaIhqId: number;
  anticorpoId: number;
  nome: string;
  sigla: string | null;
  disponibilidadeVerificada: 'INTERNO' | 'EXTERNO';
  observacaoTecnica: string | null;
  status: 'SOLICITADO' | 'EXECUTADO' | 'PENDENTE' | 'CANCELADO';
}

export interface RodadaIhqResumo {
  id: number;
  codigoInternoIhq: string;
  numeroRodada: number;
  viaExecucao: 'INTERNA' | 'EXTERNA';
  laboratorioExternoId: number | null;
  laboratorioExternoNome: string | null;
  blocosSelecionados: string[];
  status: 'PLANEJADA' | 'EM_EXECUCAO' | 'AGUARDANDO_RESULTADO' | 'CONCLUIDA' | 'CANCELADA';
  responsavel: Responsavel | null;
  iniciadaEm: string | null;
  enviadaEm: string | null;
  recebidaEm: string | null;
  concluidaEm: string | null;
  observacao: string | null;
  criadoEm: string;
  atualizadoEm: string;
  anticorpos: AnticorpoRodadaResumo[];
}

/** Linha da fila da IHQ: unidade de trabalho por exame (`IH-XXXX/26`). */
export interface ItemFilaIhq {
  codigoInternoIhq: string;
  casoNumero: string;
  tipoExameOrigem: TipoCasoPrincipal;
  statusCasoOrigem: StatusCaso;
  status: Exclude<StatusExameIhq, 'CANCELADA' | 'RETORNADA_MICROSCOPIA' | 'RESULTADO_REGISTRADO'>;
  solicitacaoAghuCodigo: string;
  codigoSolicitacaoCaso: string;
  nomePaciente: string;
  prontuario: string;
  procedimento: string;
  urgente: boolean;
  recebidaEm: string;
  quantidadeBlocos: number;
  possuiBlocos: boolean;
  quantidadeRodadas: number;
  anticorpos: string[];
  quantidadeAnticorpos: number;
  laboratorioExterno: string | null;
  /** Dias desde o envio da rodada externa aberta; só em `AGUARDANDO_EXTERNO`. */
  diasAguardandoExterno: number | null;
  /** Retorno padronizado da ocorrência `IHQ` ativa (ex.: ampliação futura). */
  retorno: RetornoEtapa | null;
  iniciadaEm: string | null;
  responsavel: Responsavel | null;
}

/** Resposta de `POST /api/ap/ihq/chegadas`; `registrada = false` quando já estava em andamento. */
export interface ResultadoChegadaIhq {
  registrada: boolean;
  exame: ExameIhq;
  ocorrencia: CasoEtapa | null;
  assumidoPor?: Responsavel | null;
  caso: CasoAp;
}

export interface BlocoDisponivelIhq {
  codigo: string;
  casoNumero: string;
  codigoAmostra: string | null;
  tipoItem: 'BLOCO' | 'CELL_BLOCK';
  rotulo: string;
  origem: OrigemItemMaterial;
  status: StatusItemMaterial;
  descricao: string | null;
  criadoEm: string | null;
}

export interface AnticorpoCatalogo {
  id: number;
  nome: string;
  sigla: string | null;
  descricao: string | null;
  disponivelInternamentePadrao: boolean;
  ativo: boolean;
}

/** Dados da tela da bancada da IHQ (`GET /api/ap/ihq/bancada?codigo=`). */
export interface BancadaIhq {
  exame: ExameIhq;
  caso: BancadaMacroscopia['caso'];
  ocorrencia: CasoEtapa | null;
  editavel: boolean;
  blocosDisponiveis: BlocoDisponivelIhq[];
  catalogoAnticorpos: AnticorpoCatalogo[];
  rodadas: RodadaIhqResumo[];
}

export interface CriarRodadaIhqInput {
  codigoInternoIhq: string;
  blocosSelecionados: string[];
  anticorpoIds: number[];
  observacao?: string | null;
}

export interface AnticorpoRodadaEdicaoInput {
  anticorpoId: number;
  status: AnticorpoRodadaResumo['status'];
  observacaoTecnica?: string | null;
}

export interface AtualizarRodadaIhqInput {
  codigoInternoIhq: string;
  rodadaId: number;
  blocosSelecionados?: string[];
  observacao?: string | null;
  anticorpos?: AnticorpoRodadaEdicaoInput[];
  removerAnticorpoIds?: number[];
}

export interface ConcluirRodadaIhqInput {
  codigoInternoIhq: string;
  rodadaId: number;
  observacao?: string | null;
}

export interface ConcluirExameIhqInput {
  codigoInternoIhq: string;
  observacaoTecnica?: string | null;
}

export interface ResultadoRodadaIhq {
  rodada: RodadaIhqResumo;
  bancada: BancadaIhq;
}

export interface ResultadoConclusaoIhq {
  exame: ExameIhq;
  ocorrencia: CasoEtapa | null;
  bancada: BancadaIhq;
}

/** Linha do Painel da Coordenação: andamento de uma etapa, sem dados do paciente. */
export interface EtapaPainel {
  etapa: EtapaCodigo;
  /** `solicitacoes` só na Recepção: solicitações aguardando recebimento, sem urgência, tempo nem prazo. */
  contagem: 'casos' | 'solicitacoes';
  ativos: number;
  urgentes: number | null;
  /** Casos na etapa há mais tempo que o prazo padrão. */
  acimaDoPrazo: number;
  prazoHoras: number | null;
  /** Tempo na etapa atual, em minutos; `null` quando a etapa não tem casos. */
  tempoMedioMinutos: number | null;
  tempoMaximoMinutos: number | null;
}

/** Resumo do Painel da Coordenação (`GET /api/ap/painel/resumo`). */
export interface ResumoPainel {
  geradoEm: string;
  totais: {
    ativos: number;
    urgentes: number;
    acimaDoPrazo: number;
    concluidosHoje: number;
    concluidos7Dias: number;
    cancelados: number;
    devolvidos: number;
  };
  etapas: EtapaPainel[];
}

/** Status de uma versão do parecer preliminar (D-001/D-003). `DEVOLVIDO` é do parecer, não do caso. */
export type StatusParecer = 'RASCUNHO' | 'EM_REVISAO' | 'DEVOLVIDO' | 'APROVADO' | 'SUBSTITUIDO';

/** Uma versão do parecer preliminar (`registro_diagnostico` tipo PARECER_PRELIMINAR). */
export interface VersaoParecer {
  id: number;
  versao: number;
  versaoAnteriorId: number | null;
  status: StatusParecer;
  texto: string;
  /** Autor do rascunho ou, depois do envio, quem enviou. */
  autor: Responsavel | null;
  registradoEm: string | null;
  /** Patologista que aprovou ou devolveu. */
  revisadoPor: Responsavel | null;
  revisadoEm: string | null;
  motivoDevolucao: string | null;
}

/** Parecer de um caso (`GET /api/ap/microscopia/parecer`), com o mínimo do caso para validar a tela. */
export interface ParecerCaso {
  caso: Pick<CasoAp, 'numeroInterno' | 'tipoExame' | 'status' | 'etapaAtual'> & { etapaAtualDesde: string | null };
  /** Maior versão; `null` quando o residente ainda não escreveu nada. */
  atual: VersaoParecer | null;
  versoes: VersaoParecer[];
}
