/**
 * Contratos dos serviços do Sistema AP.
 *
 * As views e stores dependem só destas interfaces. Hoje as implementações são mock
 * (`./mock`); a integração com o backend troca apenas as implementações exportadas em `./index.ts`.
 */
import type {
  AlterarCasseteInput,
  AtualizarRodadaIhqInput,
  AuditLog,
  BancadaIhq,
  BancadaMacroscopia,
  BancadaProcessamento,
  CasoAp,
  CasoElegivelIhq,
  ClivagemMacroscopia,
  ConcluirExameIhqInput,
  ConcluirMacroscopiaInput,
  ConcluirRodadaIhqInput,
  ConfirmarEntradaInput,
  CriarRodadaIhqInput,
  DevolucaoDetalhada,
  ExameIhq,
  FiltrosFilaIhq,
  CorrecaoLaudoInput,
  ItemFilaIhq,
  ItemFilaMacroscopia,
  MascaraInput,
  MascaraTexto,
  LaudoMacroscopicoVersoes,
  NaoConformidadeMacroscopiaInput,
  LaminasProcessamento,
  ItemFilaMicroscopia,
  ParecerCaso,
  ResumoPainel,
  LeituraSolicitacao,
  NovaLaminaInput,
  NovoCasseteInput,
  RegistrarNaoConformidadeInput,
  RegistroMacroscopia,
  RegistroMacroscopiaInput,
  Responsavel,
  ResultadoBuscaCasos,
  ResultadoChegadaIhq,
  ResultadoChegadaMacroscopia,
  ResultadoConclusaoIhq,
  ResultadoNaoConformidadeMacroscopia,
  ResultadoRodadaIhq,
  SituacaoDevolucao,
  SituacaoFilaMacroscopia,
  SolicitacaoAghu,
  VincularIhqInput,
} from '../../types/ap';

/**
 * Erro de serviço no mesmo formato das respostas de erro do backend (`{"detail": "..."}`).
 */
export class ServiceError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ServiceError';
    this.status = status;
    this.detail = detail;
  }
}

/** Mensagem amigável a partir de qualquer erro capturado. */
export function mensagemDeErro(erro: unknown, padrao = 'Não foi possível concluir a operação.'): string {
  if (erro instanceof ServiceError) return erro.detail;
  return padrao;
}

/** Consulta de solicitações do AGHU (somente leitura). */
export interface AghuService {
  /** Solicitações aguardando recebimento. Lança 503 se o AGHU estiver indisponível. */
  listarPendentes(): Promise<SolicitacaoAghu[]>;
  /** Quantidade de solicitações do AGHU com tipos de exame aguardando recebimento (menu e fila). */
  contarPendentes(): Promise<number>;
  /**
   * Lê o código da solicitação (ou `<código>-<amostra>`) para a recepção.
   * Lança 503 se o AGHU estiver indisponível.
   */
  lerSolicitacao(codigo: string): Promise<LeituraSolicitacao>;
  /** Todos os grupos de tipo de exame (qualquer situação) de uma solicitação do AGHU. */
  listarExamesDaSolicitacao(codigoSolicitacao: string): Promise<SolicitacaoAghu[]>;
  /** Cancela um grupo pendente com motivo obrigatório. */
  cancelarExame(solicitacaoId: string, motivo: string): Promise<SolicitacaoAghu>;
}

/** Casos de anatomia patológica e ações da recepção sobre eles. */
export interface CasoService {
  listar(): Promise<CasoAp[]>;
  obter(numeroInterno: string): Promise<CasoAp | null>;
  buscarElegiveisIhq(termo: string): Promise<CasoElegivelIhq[]>;
  /** Confirma a entrada de um caso principal (HP, CG, CCV, CO). */
  confirmarEntrada(input: ConfirmarEntradaInput, usuario: Responsavel): Promise<CasoAp>;
  vincularIhq(input: VincularIhqInput, usuario: Responsavel): Promise<{ caso: CasoAp; ihq: ExameIhq; solicitacao: SolicitacaoAghu }>;
  cancelar(numeroInterno: string, motivo: string, usuario: Responsavel): Promise<CasoAp>;
  cancelarIhq(codigoInternoIhq: string, motivo: string, usuario: Responsavel): Promise<CasoAp>;
  registrarAcionamentoPlantao(numeroInterno: string, usuario: Responsavel): Promise<CasoAp>;
  /**
   * Busca casos cadastrados por número interno, código da solicitação AGHU, prontuário ou nome do paciente
   * (por trecho, sem diferenciar maiúsculas/minúsculas e acentos).
   */
  buscar(termo: string, limite: number): Promise<ResultadoBuscaCasos>;
}

/** Não conformidades com devolução e o acompanhamento das devoluções. */
export interface NaoConformidadeService {
  registrar(input: RegistrarNaoConformidadeInput, usuario: Responsavel): Promise<DevolucaoDetalhada>;
  listarDevolucoes(): Promise<DevolucaoDetalhada[]>;
  atualizarSituacao(devolucaoId: number, situacao: SituacaoDevolucao, usuario: Responsavel): Promise<DevolucaoDetalhada>;
}

/** Consulta da trilha de auditoria (somente leitura). */
export interface AuditoriaService {
  listar(): Promise<AuditLog[]>;
}

/** Bancada de Macroscopia: fila de trabalho e chegada do material. */
export interface MacroscopiaService {
  /** Casos com a etapa Macroscopia ativa, urgentes no topo e depois a solicitação mais antiga. */
  listarFila(situacao?: SituacaoFilaMacroscopia): Promise<ItemFilaMacroscopia[]>;
  /** Assume o caso pelo número interno, pelo código do item ou pela etiqueta AGHU (autor vem do token). */
  registrarChegada(codigo: string, usuario: Responsavel): Promise<ResultadoChegadaMacroscopia>;
  /** Caso, amostras e registro (rascunho em andamento ou último concluído). */
  obterBancada(numeroInterno: string): Promise<BancadaMacroscopia>;
  /** Grava o rascunho; lança 409 se a versão estiver desatualizada. */
  salvarRascunho(input: RegistroMacroscopiaInput, usuario: Responsavel): Promise<RegistroMacroscopia>;
  /** Valida, grava o laudo e encaminha à próxima etapa; lança 422 com as pendências. */
  concluir(input: ConcluirMacroscopiaInput, usuario: Responsavel): Promise<BancadaMacroscopia>;
  /** Cria um cassete sob a amostra (letra seguinte do caso quando o rótulo não vem). */
  criarCassete(input: NovoCasseteInput, usuario: Responsavel): Promise<ClivagemMacroscopia>;
  /** Altera rótulo, fragmentos, descrição e colorações; 409 depois da conclusão. */
  alterarCassete(input: AlterarCasseteInput, usuario: Responsavel): Promise<ClivagemMacroscopia>;
  /** Remoção lógica do cassete antes da conclusão. */
  removerCassete(numeroInterno: string, codigo: string, usuario: Responsavel): Promise<ClivagemMacroscopia>;
  /** Atalho: um cassete para cada amostra que ainda não tem. */
  umCassetePorAmostra(numeroInterno: string, usuario: Responsavel): Promise<ClivagemMacroscopia>;
  /** Não conformidade na bancada: devolve à Recepção ou cancela o exame, conforme o AGHU. */
  registrarNaoConformidade(input: NaoConformidadeMacroscopiaInput, usuario: Responsavel): Promise<ResultadoNaoConformidadeMacroscopia>;
  /** Correção do laudo macroscópico: nova versão com motivo. */
  corrigirLaudo(input: CorrecaoLaudoInput, usuario: Responsavel): Promise<LaudoMacroscopicoVersoes>;
}

/** Bancada do Processamento técnico: fila, chegada, lâminas por cassete e conclusão. */
export interface ProcessamentoService {
  /** Casos HP com o Processamento ativo, urgentes no topo e depois a solicitação mais antiga. */
  listarFila(situacao?: SituacaoFilaMacroscopia): Promise<ItemFilaMacroscopia[]>;
  /** Assume o caso pelo número interno, pelo código do cassete ou pela etiqueta AGHU. */
  registrarChegada(codigo: string, usuario: Responsavel): Promise<ResultadoChegadaMacroscopia>;
  /** Caso, dados da macro, cassetes e lâminas. */
  obterBancada(numeroInterno: string): Promise<BancadaProcessamento>;
  /** Uma H&E e uma lâmina por coloração especial para cada cassete ainda sem lâmina. */
  gerarLaminasSugeridas(numeroInterno: string, usuario: Responsavel): Promise<LaminasProcessamento>;
  /** Lâmina avulsa sob o cassete (nova lâmina ou coloração a mais). */
  criarLamina(input: NovaLaminaInput, usuario: Responsavel): Promise<LaminasProcessamento>;
  /** Remoção lógica antes da conclusão. */
  removerLamina(numeroInterno: string, codigo: string, usuario: Responsavel): Promise<LaminasProcessamento>;
  /** Exige lâmina em todo cassete e encaminha à Microscopia; lança 422 com as pendências. */
  concluir(numeroInterno: string, usuario: Responsavel): Promise<BancadaProcessamento>;
}

/** Cadastro de máscaras de texto (coordenação) e consulta das ativas pela bancada. */
export interface MascaraService {
  listar(): Promise<MascaraTexto[]>;
  listarAtivas(): Promise<MascaraTexto[]>;
  criar(input: MascaraInput, usuario: Responsavel): Promise<MascaraTexto>;
  atualizar(id: number, input: MascaraInput, usuario: Responsavel): Promise<MascaraTexto>;
  alterarSituacao(id: number, ativo: boolean, usuario: Responsavel): Promise<MascaraTexto>;
}

/** Fila de trabalho da Microscopia (somente leitura). */
export interface MicroscopiaService {
  /** Casos HP em microscopia: urgentes primeiro e, em cada grupo, os mais antigos na etapa. */
  listarFila(): Promise<ItemFilaMicroscopia[]>;
  /** Parecer atual e versões do caso (`microscopia:consultar`). */
  obterParecer(numeroInterno: string): Promise<ParecerCaso>;
  /** Rascunho, mesmo vazio (`microscopia:registrar_parecer`). */
  salvarRascunho(numeroInterno: string, texto: string): Promise<ParecerCaso>;
  /** Envia à revisão; 422 com texto vazio, 409 fora da Microscopia. */
  enviarParecer(numeroInterno: string, texto: string): Promise<ParecerCaso>;
  /** Casos aguardando aprovação (`microscopia:revisar_parecer`), na ordem da fila da Microscopia. */
  listarFilaAprovacao(): Promise<ItemFilaMicroscopia[]>;
  /** Devolve ao residente; 422 sem motivo. */
  devolverParecer(numeroInterno: string, motivo: string): Promise<ParecerCaso>;
  /** Aprova e conclui o caso (LAUDO_CONCLUIDO); não libera no AGHU. */
  aprovarParecer(numeroInterno: string): Promise<ParecerCaso>;
}

/** Bancada de Imuno-histoquímica: fila por exame (`IH-XXXX/26`), chegada, rodadas e conclusão. */
export interface IhqService {
  /** Exames IHQ ativos ordenados por urgência e data de recebimento mais antiga. */
  listarFila(filtros?: FiltrosFilaIhq): Promise<ItemFilaIhq[]>;
  /** Assume o exame pelo código IH, caso de origem, item material ou etiqueta AGHU. */
  registrarChegada(codigo: string, usuario: Responsavel): Promise<ResultadoChegadaIhq>;
  /** Exame, resumo do caso de origem, blocos disponíveis, catálogo de anticorpos e rodadas. */
  obterBancada(codigoInternoIhq: string): Promise<BancadaIhq>;
  /** Cria rodada interna `EM_EXECUCAO` sob o mesmo código `IH-XXXX/AA`. */
  criarRodada(input: CriarRodadaIhqInput, usuario: Responsavel): Promise<ResultadoRodadaIhq>;
  /** Edita rodada interna `EM_EXECUCAO`, com remoção lógica de anticorpos. */
  atualizarRodada(input: AtualizarRodadaIhqInput, usuario: Responsavel): Promise<ResultadoRodadaIhq>;
  /** Fecha rodada interna exigindo >= 1 anticorpo EXECUTADO e nenhum pendente. */
  concluirRodada(input: ConcluirRodadaIhqInput, usuario: Responsavel): Promise<ResultadoRodadaIhq>;
  /** Conclui tecnicamente a IHQ -> RETORNADA_MICROSCOPIA sem alterar o HP. */
  concluirExame(input: ConcluirExameIhqInput, usuario: Responsavel): Promise<ResultadoConclusaoIhq>;
}

/** Painel da Coordenação (somente leitura, sem dados identificáveis do paciente). */
export interface PainelService {
  obterResumo(): Promise<ResumoPainel>;
}
