import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import api from '../services/api';

// ---------------------------------------------------------------------------
// Tipos da API do recebimento (ver docs/especificacao/05-interfaces.md)
// ---------------------------------------------------------------------------

export type TipoExame = 'HP' | 'CO' | 'IHQ' | 'CG' | 'CCV';
/** Como o material do Paciente Externo chegou (RF022). */
export type CaminhoExterno = 'FRASCO' | 'REVISAO' | 'IHQ_EXTERNA';
export type EtapaFeitaFora = 'MACROSCOPIA' | 'PROCESSAMENTO';

export interface ConferenciaGravada {
  conferido_por: string;
  conferido_em: string;
}

export interface AmostraGravada {
  id: number;
  numero_amostra: number;
  sigla_exame: string;
  nome_exame: string;
  descricao_material: string | null;
  descricao_informada: string | null;
  conferencia: ConferenciaGravada | null;
}

/** Exame já recebido: só existe depois do recebimento, com o nº interno. */
export interface ExameGravado {
  id: number;
  numero_interno: string;
  tipo: TipoExame;
  urgente: boolean;
  etapa_atual: string;
  quantidade_pecas: number | null;
  referencia_hp: string | null;
  externo?: boolean;
  caminho_externo?: CaminhoExterno | null;
  etapa_inicial?: string | null;
  etapas_realizadas_fora?: EtapaFeitaFora[];
  referencia_externa?: string | null;
  numero_cmce?: string | null;
  recebido_por: string;
  recebido_em: string;
  procedimento?: string | null;
  numero_exame_origem?: string | null;
  amostras?: AmostraGravada[];
}

export interface AmostraDoExame {
  numero_amostra: number;
  sigla_exame: string;
  nome_exame: string;
  descricao_material: string | null;
  exige_descricao: boolean;
  material_informado: string | null;
  cod_status_item: string;
  status_item_exame: string;
  motivo_bloqueio: string | null;
}

/** Bloco de um tipo de exame na tela de conferência. */
export interface ExameDaSolicitacao {
  tipo: TipoExame;
  prefixo: string;
  codigo_lab: string;
  nome_exame: string;
  siglas: string[];
  recebivel: boolean;
  motivo_bloqueio: string | null;
  recebido: ExameGravado | null;
  procedimento_sugerido_id: number | null;
  amostras: AmostraDoExame[];
  /** Prévia do nº interno (o estornado mantém o seu); null se o exame não for recebível. */
  numero_interno_previsto?: string | null;
}

export type SituacaoNaoConformidade = 'AGUARDANDO_NOVA_AMOSTRA' | 'RECEBIDA_DEPOIS' | 'NOVA_SOLICITACAO';

export interface NaoConformidadeGravada {
  id: number;
  codigo_solicitacao: string | null;
  identificacao_material: string | null;
  tipo_exame: TipoExame | null;
  momento: string;
  acao: string;
  motivo: string;
  detalhamento: string | null;
  numero_cmce: string | null;
  medico_solicitante: string | null;
  situacao: SituacaoNaoConformidade;
  resolvida_por: string | null;
  resolvida_em: string | null;
  registrado_por: string;
  registrado_em: string;
}

export interface Paciente {
  nome: string | null;
  prontuario: string | null;
  data_nascimento: string | null;
  idade: number | null;
}

export interface Solicitacao {
  codigo: string;
  situacao: SituacaoSolicitacao;
  urgente: boolean;
  numero_amostra_lida: number | null;
  data_solicitacao: string | null;
  paciente: Paciente;
  origem: string;
  especialidade: string | null;
  convenio: string | null;
  unidade: string | null;
  informacoes_clinica: string | null;
  exames: ExameDaSolicitacao[];
  nao_conformidades: NaoConformidadeGravada[];
}

/**
 * Situação na lista da Recepção. A lista só traz solicitações com amostra ainda recebível, então
 * não mostra "Recebida" nem "Sem exame recebível": essas são achadas pela Consulta.
 */
export type SituacaoNaLista = 'AGUARDANDO' | 'PARCIAL' | 'DEVOLVIDA';

/** Situação no detalhe (conferência), que também abre solicitações já recebidas ou bloqueadas. */
export type SituacaoSolicitacao = SituacaoNaLista | 'RECEBIDA' | 'BLOQUEADA';

export const SITUACOES: Record<SituacaoSolicitacao, { rotulo: string; classe: string }> = {
  AGUARDANDO: { rotulo: 'Aguardando recebimento', classe: 'bg-amber-100 text-amber-800' },
  PARCIAL: { rotulo: 'Recebida em parte', classe: 'bg-blue-100 text-blue-800' },
  RECEBIDA: { rotulo: 'Recebida', classe: 'bg-green-100 text-green-800' },
  DEVOLVIDA: { rotulo: 'Devolvida à origem', classe: 'bg-orange-100 text-orange-800' },
  BLOQUEADA: { rotulo: 'Sem exame recebível', classe: 'bg-gray-200 text-gray-700' },
};

export const SITUACOES_NA_LISTA: Record<SituacaoNaLista, { rotulo: string; classe: string }> = {
  AGUARDANDO: SITUACOES.AGUARDANDO,
  PARCIAL: SITUACOES.PARCIAL,
  DEVOLVIDA: SITUACOES.DEVOLVIDA,
};

export const SITUACOES_NC: Record<SituacaoNaoConformidade, string> = {
  AGUARDANDO_NOVA_AMOSTRA: 'Aguardando nova amostra',
  RECEBIDA_DEPOIS: 'Recebida depois',
  NOVA_SOLICITACAO: 'Nova solicitação',
};

export interface LinhaDaLista {
  codigo: string;
  data_solicitacao: string | null;
  paciente: { nome: string; prontuario: string | null; idade: number | null };
  urgente: boolean;
  origem: string;
  especialidade: string | null;
  unidade: string | null;
  bancadas: TipoExame[];
  total_amostras: number;
  amostras_recebiveis: number;
  numeros_internos: string[];
  motivo_devolucao: string | null;
  situacao: SituacaoNaLista;
}

/** Colunas da lista que o backend sabe ordenar e filtrar (as que vêm do AGHU). */
export type ColunaDaLista = 'codigo' | 'data' | 'paciente' | 'prontuario' | 'origem' | 'clinica';
export type DirecaoDaOrdenacao = 'asc' | 'desc';

export interface OrdenacaoDaLista {
  coluna: ColunaDaLista;
  direcao: DirecaoDaOrdenacao;
}

export interface FiltrosDaLista {
  codigo: string;
  data: string;
  paciente: string;
  prontuario: string;
  origem: string;
  clinica: string;
  bancada: string;
}

const filtrosVazios = (): FiltrosDaLista => ({
  codigo: '',
  data: '',
  paciente: '',
  prontuario: '',
  origem: '',
  clinica: '',
  bancada: '',
});

export interface PaginaDaLista {
  pagina: number;
  por_pagina: number;
  total: number;
  total_paginas: number;
  solicitacoes: LinhaDaLista[];
}

export interface ItemDeLista {
  id: number;
  descricao: string;
}

export interface Motivo extends ItemDeLista {
  exige_detalhamento: boolean;
}

/** O que a recepção preenche em cada exame da solicitação antes de concluir. */
export interface ConferenciaDoExame {
  tipo: TipoExame;
  receber: boolean;
  siglaConfere: boolean;
  descricaoConfere: boolean;
  recipientesConfere: boolean;
  quantidadePecas: number | null;
  urgente: boolean;
  procedimentoId: number | null;
  referenciaHp: string;
  descricoes: Record<number, string>;
  // Só na origem Paciente Externo (RF006, RF022).
  caminhoExterno: CaminhoExterno;
  etapasFeitasFora: EtapaFeitaFora[];
  referenciaExterna: string;
  numeroCmce: string;
}

export interface DadosNaoConformidade {
  motivo_id: number;
  detalhamento: string | null;
  numero_cmce: string | null;
  medico_solicitante: string | null;
}

export interface DadosNaoConformidadeSemSolicitacao extends DadosNaoConformidade {
  identificacao_material: string;
  tipo_exame: TipoExame | null;
}

export interface NaoConformidadeRegistrada {
  id: number;
  codigo: string | null;
  motivo: string;
  detalhamento: string | null;
  tipos: TipoExame[];
  ids: number[];
}

export interface ExameParaImpressao extends ExameGravado {
  codigo_solicitacao: string;
  origem: string;
  especialidade: string | null;
  unidade: string | null;
  paciente: Paciente;
  informacoes_clinica: string | null;
  ficha_impressa: boolean;
  etiquetas_impressas: number;
  amostras: AmostraGravada[];
}

export interface TermoNaoConformidade extends NaoConformidadeGravada {
  tipos: TipoExame[];
  paciente: Paciente | null;
  origem: string | null;
  especialidade: string | null;
  unidade: string | null;
  termos_impressos: number;
}

export const TIPO_HP: TipoExame = 'HP';
export const TIPO_IHQ: TipoExame = 'IHQ';
export const TIPO_CO: TipoExame = 'CO';
/**
 * Exame de origem de cada tipo (mesma regra do backend): a IHQ usa o material do HP. O HP da sobra
 * da congelação é um HP comum, sem vínculo com a CO (vínculo em aberto com o HC).
 */
export const TIPOS_DE_ORIGEM: Partial<Record<TipoExame, TipoExame[]>> = {
  IHQ: ['HP'],
};
export const TODOS_OS_TIPOS: TipoExame[] = ['CO', 'HP', 'IHQ', 'CG', 'CCV'];
export const ORIGEM_PACIENTE_EXTERNO = 'Paciente Externo';

/** Caminhos do externo (mesma regra do backend): tipo aceito (null = qualquer) e etapa em que começa. */
export const CAMINHOS_EXTERNOS: {
  valor: CaminhoExterno;
  rotulo: string;
  descricao: string;
  tipo: TipoExame | null;
  setor: string | null;
}[] = [
  {
    valor: 'FRASCO',
    rotulo: 'Frasco (peça ou biópsia)',
    descricao: 'Fluxo normal: Macroscopia → Processamento → Microscopia',
    tipo: null,
    setor: null,
  },
  {
    valor: 'REVISAO',
    rotulo: 'Bloco ou lâmina para revisão',
    descricao: 'Pula Macroscopia e Processamento: vai direto à Microscopia',
    tipo: 'HP',
    setor: 'Microscopia',
  },
  {
    valor: 'IHQ_EXTERNA',
    rotulo: 'Bloco ou lâmina para IHQ',
    descricao: 'Vai direto ao laboratório de IHQ',
    tipo: 'IHQ',
    setor: 'Laboratório de IHQ',
  },
];
export const ETAPAS_FEITAS_FORA: { valor: EtapaFeitaFora; rotulo: string }[] = [
  { valor: 'MACROSCOPIA', rotulo: 'Macroscopia' },
  { valor: 'PROCESSAMENTO', rotulo: 'Processamento' },
];
/** Primeiro setor depois da Recepção no caminho normal de cada tipo (04-modelo-dados, "Caminho por tipo"). */
export const PROXIMO_SETOR: Record<TipoExame, string> = {
  HP: 'Macroscopia',
  CO: 'Congelação',
  IHQ: 'Laboratório de IHQ',
  CG: 'Processamento',
  CCV: 'Processamento',
};

/** O caminho do externo vale para o tipo de exame? */
export function caminhoValido(caminho: CaminhoExterno, tipo: TipoExame): boolean {
  const regra = CAMINHOS_EXTERNOS.find((item) => item.valor === caminho);
  return !!regra && (regra.tipo === null || regra.tipo === tipo);
}
export const NOMES_DOS_TIPOS: Record<TipoExame, string> = {
  HP: 'Histopatológico',
  CO: 'Congelação',
  IHQ: 'Imuno-histoquímica',
  CG: 'Citologia geral',
  CCV: 'Citologia cervicovaginal',
};

const POR_PAGINA = 10;
export const TOTAL_ITENS_CHECKLIST = 3;
const PADRAO_REFERENCIA_HP = /^HP-\d{4}\/[1-9]\d*$/;

/** Extrai a mensagem do campo `detail` das respostas de erro da API. */
export function mensagemDeErro(erro: any, padrao: string): string {
  const detalhe = erro?.response?.data?.detail;
  return typeof detalhe === 'string' ? detalhe : padrao;
}

export type TipoErroBusca = 'nao_encontrada' | 'indisponivel' | 'outro';

/**
 * Separa a etiqueta inexistente (404) das falhas técnicas, para a tela não tratar uma queda do
 * AGHU ou da rede como se a etiqueta não existisse.
 */
export function classificarErroDaBusca(erro: any): { tipo: TipoErroBusca; mensagem: string } {
  const status: number | undefined = erro?.response?.status;
  if (status === 404) {
    const detalhe = mensagemDeErro(erro, 'Etiqueta não encontrada.');
    return {
      tipo: 'nao_encontrada',
      mensagem: `${detalhe} Confira se a etiqueta foi lida corretamente.`,
    };
  }
  if (!erro?.response) {
    return {
      tipo: 'indisponivel',
      mensagem: 'Sem comunicação com o servidor. Verifique a conexão e tente novamente.',
    };
  }
  if (status !== undefined && status >= 500) {
    const detalhe = mensagemDeErro(erro, 'Não foi possível consultar o AGHU agora.');
    return {
      tipo: 'indisponivel',
      mensagem: `${detalhe} Isso não significa que a etiqueta não existe. Tente novamente.`,
    };
  }
  return { tipo: 'outro', mensagem: mensagemDeErro(erro, 'Não foi possível buscar a solicitação.') };
}

/** Estado inicial da conferência de um exame: tudo desmarcado, para exigir a conferência. */
function criarConferencia(exame: ExameDaSolicitacao): ConferenciaDoExame {
  return {
    tipo: exame.tipo,
    receber: exame.recebivel,
    siglaConfere: false,
    descricaoConfere: false,
    recipientesConfere: false,
    quantidadePecas: null,
    // Urgência começa em "Não"; a CO é sempre urgente e o backend garante isso.
    urgente: exame.tipo === TIPO_CO,
    procedimentoId: exame.procedimento_sugerido_id,
    referenciaHp: '',
    descricoes: {},
    caminhoExterno: 'FRASCO',
    etapasFeitasFora: [],
    referenciaExterna: '',
    numeroCmce: '',
  };
}

export const useRecebimentoStore = defineStore('recebimento', () => {
  const solicitacao = ref<Solicitacao | null>(null);
  const conferencias = ref<ConferenciaDoExame[]>([]);
  const motivos = ref<Motivo[]>([]);
  const procedimentosHp = ref<ItemDeLista[]>([]);
  const carregando = ref(false);
  const gravando = ref(false);

  const lista = ref<PaginaDaLista | null>(null);
  const carregandoLista = ref(false);
  const filtrosDaLista = ref<FiltrosDaLista>(filtrosVazios());
  const ordenacaoDaLista = ref<OrdenacaoDaLista | null>(null);
  const filtrosAtivos = computed(() =>
    Object.values(filtrosDaLista.value).some((valor) => valor.trim() !== ''),
  );
  let ultimaConsultaDaLista = 0;

  const exames = computed(() => solicitacao.value?.exames ?? []);
  const exameDoTipo = (tipo: TipoExame) => exames.value.find((exame) => exame.tipo === tipo) ?? null;
  const conferenciaDoTipo = (tipo: TipoExame) =>
    conferencias.value.find((conferencia) => conferencia.tipo === tipo) ?? null;

  const marcadas = computed(() => conferencias.value.filter((conferencia) => conferencia.receber));
  /** Solicitação de Paciente Externo: a Recepção escolhe como o material chegou (RF022). */
  const ehExterno = computed(() => solicitacao.value?.origem === ORIGEM_PACIENTE_EXTERNO);

  /** Primeiro setor depois da Recepção: o caminho do tipo ou, no externo, o caminho escolhido. */
  function proximoSetor(conferencia: ConferenciaDoExame): string {
    if (ehExterno.value) {
      const caminho = CAMINHOS_EXTERNOS.find((item) => item.valor === conferencia.caminhoExterno);
      if (caminho?.setor) return caminho.setor;
    }
    return PROXIMO_SETOR[conferencia.tipo];
  }
  const tiposMarcados = computed(() => marcadas.value.map((conferencia) => conferencia.tipo));

  /**
   * Exame de origem ao qual o tipo será vinculado: o recebido junto agora ou o já recebido na
   * solicitação (mesma regra do backend).
   */
  function origemDoExame(tipo: TipoExame): { tipo: TipoExame; numero: string | null } | null {
    // A IHQ externa chega com bloco e lâmina de outra instituição: não se vincula a HP do serviço.
    if (ehExterno.value && conferenciaDoTipo(tipo)?.caminhoExterno === 'IHQ_EXTERNA') return null;
    for (const candidato of TIPOS_DE_ORIGEM[tipo] ?? []) {
      if (tiposMarcados.value.includes(candidato)) return { tipo: candidato, numero: null };
      const recebido = exameDoTipo(candidato)?.recebido;
      if (recebido) return { tipo: candidato, numero: recebido.numero_interno };
    }
    return null;
  }

  /** A IHQ recebida junto com o exame de origem usa o material dele e não tem conferência física. */
  function semFrascoProprio(tipo: TipoExame): boolean {
    const origem = origemDoExame(tipo);
    return tipo === TIPO_IHQ && origem !== null && origem.numero === null;
  }

  function itensConferidos(conferencia: ConferenciaDoExame): number {
    return [conferencia.siglaConfere, conferencia.descricaoConfere, conferencia.recipientesConfere].filter(
      Boolean,
    ).length;
  }

  function checklistCompleto(conferencia: ConferenciaDoExame): boolean {
    return semFrascoProprio(conferencia.tipo) || itensConferidos(conferencia) === TOTAL_ITENS_CHECKLIST;
  }

  function marcarTodos(conferencia: ConferenciaDoExame) {
    const valor = itensConferidos(conferencia) !== TOTAL_ITENS_CHECKLIST;
    conferencia.siglaConfere = valor;
    conferencia.descricaoConfere = valor;
    conferencia.recipientesConfere = valor;
  }

  function referenciaHpValida(conferencia: ConferenciaDoExame): boolean {
    const valor = conferencia.referenciaHp.trim();
    return conferencia.tipo !== TIPO_IHQ || !valor || PADRAO_REFERENCIA_HP.test(valor);
  }

  /** O que ainda falta para receber o exame, ou null se ele já pode ser recebido. */
  function pendenciaDoExame(conferencia: ConferenciaDoExame): string | null {
    const exame = exameDoTipo(conferencia.tipo);
    if (!exame) return null;
    if (!checklistCompleto(conferencia)) return `Conclua o checklist do ${conferencia.tipo}.`;
    const semMaterial = exame.amostras.some(
      (amostra) => amostra.exige_descricao && !(conferencia.descricoes[amostra.numero_amostra] ?? '').trim(),
    );
    if (semMaterial) return `Informe o material das amostras sem descrição do ${conferencia.tipo}.`;
    if (conferencia.tipo === TIPO_HP) {
      const pecas = conferencia.quantidadePecas;
      if (!Number.isInteger(pecas) || (pecas as number) < 1 || conferencia.procedimentoId === null) {
        return 'Informe a quantidade de peças e o procedimento do HP.';
      }
    }
    if (!referenciaHpValida(conferencia)) return 'Use o formato HP-AAAA/N na referência do HP.';
    if (ehExterno.value && !caminhoValido(conferencia.caminhoExterno, conferencia.tipo)) {
      return `Escolha como o material do ${conferencia.tipo} chegou.`;
    }
    return null;
  }

  const pendencias = computed(() =>
    marcadas.value.map(pendenciaDoExame).filter((pendencia): pendencia is string => pendencia !== null),
  );
  const podeConcluir = computed(() => marcadas.value.length > 0 && pendencias.value.length === 0);

  /** Há exame ainda não recebido para devolver (NC antes do recebimento). */
  const podeDevolver = computed(() => exames.value.some((exame) => !exame.recebido));

  /** Limpa a conferência em andamento. */
  function limparConferencia() {
    solicitacao.value = null;
    conferencias.value = [];
  }

  /**
   * Busca a solicitação pelo código lido ou digitado: etiqueta do AGHU ou etiqueta interna
   * (HP-0001/26-2). Ler outro frasco da solicitação aberta só destaca a amostra e mantém o que
   * já foi preenchido.
   */
  async function buscar(codigo: string) {
    carregando.value = true;
    try {
      const { data } = await api.get<Solicitacao>('/api/recebimento/busca', { params: { codigo } });
      const mesmaSolicitacao = solicitacao.value?.codigo === data.codigo;
      solicitacao.value = data;
      if (!mesmaSolicitacao) {
        conferencias.value = data.exames.map(criarConferencia);
      } else {
        // Mantém o preenchido e só ajusta o que mudou no servidor (ex.: exame recebido em outra estação).
        conferencias.value = data.exames.map((exame) => {
          const atual = conferenciaDoTipo(exame.tipo);
          return atual && exame.recebivel ? atual : criarConferencia(exame);
        });
      }
    } finally {
      carregando.value = false;
    }
  }

  /**
   * Carrega uma página da lista inicial, com os filtros e a ordenação atuais, que o backend
   * aplica antes de paginar. Se o usuário trocar de página, vale a última consulta.
   */
  async function carregarLista(pagina: number = lista.value?.pagina ?? 1) {
    const consulta = ++ultimaConsultaDaLista;
    carregandoLista.value = true;
    try {
      const params: Record<string, string | number | boolean> = {
        pagina,
        por_pagina: POR_PAGINA,
        // Só as solicitações com amostra ainda recebível; as demais ficam na Consulta.
        somente_recebiveis: true,
      };
      for (const [coluna, valor] of Object.entries(filtrosDaLista.value)) {
        const texto = valor.trim();
        if (texto) params[`filtro_${coluna}`] = texto;
      }
      if (ordenacaoDaLista.value) {
        params.ordenar_por = ordenacaoDaLista.value.coluna;
        params.direcao = ordenacaoDaLista.value.direcao;
      }
      const { data } = await api.get<PaginaDaLista>('/api/recebimento/solicitacoes', { params });
      if (consulta === ultimaConsultaDaLista) lista.value = data;
    } finally {
      if (consulta === ultimaConsultaDaLista) carregandoLista.value = false;
    }
  }

  /**
   * Alterna a ordenação da coluna: crescente, decrescente e, no terceiro clique, volta à ordem
   * padrão (CO primeiro e depois da mais antiga). Recarrega a partir da página 1.
   */
  async function alternarOrdenacao(coluna: ColunaDaLista) {
    const atual = ordenacaoDaLista.value;
    if (!atual || atual.coluna !== coluna) {
      ordenacaoDaLista.value = { coluna, direcao: 'asc' };
    } else if (atual.direcao === 'asc') {
      ordenacaoDaLista.value = { coluna, direcao: 'desc' };
    } else {
      ordenacaoDaLista.value = null;
    }
    await carregarLista(1);
  }

  /** Remove todos os filtros e a ordenação e volta à lista padrão. */
  async function limparFiltrosDaLista() {
    filtrosDaLista.value = filtrosVazios();
    ordenacaoDaLista.value = null;
    await carregarLista(1);
  }

  /** Carrega as listas controladas de motivos e de procedimentos de HP. */
  async function carregarListas() {
    const [respostaMotivos, respostaProcedimentos] = await Promise.all([
      api.get<Motivo[]>('/api/recebimento/motivos-nao-conformidade'),
      api.get<ItemDeLista[]>('/api/recebimento/procedimentos-hp'),
    ]);
    motivos.value = respostaMotivos.data;
    procedimentosHp.value = respostaProcedimentos.data;
  }

  /** Monta o pedido de um exame marcado, só com o que vale para o tipo. */
  function pedidoDoExame(conferencia: ConferenciaDoExame) {
    const exame = exameDoTipo(conferencia.tipo)!;
    const pedido: Record<string, unknown> = {
      tipo: conferencia.tipo,
      urgente: conferencia.urgente,
      checklist: semFrascoProprio(conferencia.tipo)
        ? null
        : {
            sigla_confere: conferencia.siglaConfere,
            descricao_confere: conferencia.descricaoConfere,
            recipientes_confere: conferencia.recipientesConfere,
          },
      descricoes: exame.amostras
        .filter((amostra) => amostra.exige_descricao)
        .map((amostra) => ({
          numero_amostra: amostra.numero_amostra,
          descricao: (conferencia.descricoes[amostra.numero_amostra] ?? '').trim(),
        })),
    };
    if (conferencia.tipo === TIPO_HP) {
      pedido.quantidade_pecas = conferencia.quantidadePecas;
      pedido.procedimento_id = conferencia.procedimentoId;
    }
    if (conferencia.tipo === TIPO_IHQ && !origemDoExame(TIPO_IHQ)) {
      pedido.referencia_hp = conferencia.referenciaHp.trim() || null;
    }
    if (ehExterno.value) {
      pedido.caminho_externo = conferencia.caminhoExterno;
      pedido.etapas_realizadas_fora = conferencia.etapasFeitasFora;
      pedido.referencia_externa = conferencia.referenciaExterna.trim() || null;
      pedido.numero_cmce = conferencia.numeroCmce.trim() || null;
    }
    return pedido;
  }

  /** Recebe os exames marcados, todos na mesma transação, e devolve os gravados. */
  async function concluirRecebimento(): Promise<ExameGravado[]> {
    if (!solicitacao.value) return [];
    gravando.value = true;
    try {
      const { data } = await api.post<{ codigo: string; exames: ExameGravado[] }>(
        `/api/recebimento/solicitacoes/${encodeURIComponent(solicitacao.value.codigo)}/recebimentos`,
        { exames: marcadas.value.map(pedidoDoExame) },
      );
      limparConferencia();
      return data.exames;
    } finally {
      gravando.value = false;
    }
  }

  /** Registra a não conformidade da solicitação aberta: devolve os exames ainda não recebidos. */
  async function registrarNaoConformidade(dados: DadosNaoConformidade): Promise<NaoConformidadeRegistrada> {
    if (!solicitacao.value) throw new Error('Nenhuma solicitação aberta.');
    gravando.value = true;
    try {
      const { data } = await api.post<NaoConformidadeRegistrada>(
        `/api/recebimento/solicitacoes/${encodeURIComponent(solicitacao.value.codigo)}/nao-conformidades`,
        dados,
      );
      limparConferencia();
      return data;
    } finally {
      gravando.value = false;
    }
  }

  /** Registra a ocorrência de material sem solicitação ou sem etiqueta do AGHU. */
  async function registrarNaoConformidadeSemSolicitacao(
    dados: DadosNaoConformidadeSemSolicitacao,
  ): Promise<NaoConformidadeRegistrada> {
    gravando.value = true;
    try {
      const { data } = await api.post<NaoConformidadeRegistrada>('/api/recebimento/nao-conformidades', dados);
      return data;
    } finally {
      gravando.value = false;
    }
  }

  return {
    solicitacao,
    conferencias,
    motivos,
    procedimentosHp,
    carregando,
    gravando,
    lista,
    carregandoLista,
    filtrosDaLista,
    ordenacaoDaLista,
    filtrosAtivos,
    carregarLista,
    alternarOrdenacao,
    limparFiltrosDaLista,
    exameDoTipo,
    marcadas,
    ehExterno,
    proximoSetor,
    origemDoExame,
    semFrascoProprio,
    itensConferidos,
    marcarTodos,
    referenciaHpValida,
    pendencias,
    podeConcluir,
    podeDevolver,
    limparConferencia,
    buscar,
    carregarListas,
    concluirRecebimento,
    registrarNaoConformidade,
    registrarNaoConformidadeSemSolicitacao,
  };
});

// ---------------------------------------------------------------------------
// Impressões (fora da store: cada tela carrega o que imprime)
// ---------------------------------------------------------------------------

/** Dados do exame para as etiquetas e a ficha de trabalho; o nome do paciente vem do AGHU. */
export async function obterExameParaImpressao(id: number): Promise<ExameParaImpressao> {
  const { data } = await api.get<ExameParaImpressao>(`/api/recebimento/exames/${id}`);
  return data;
}

/** Registra a impressão das etiquetas (todas ou a de uma amostra) ou da ficha de trabalho. */
export async function registrarImpressaoDoExame(
  id: number,
  tipo: 'ETIQUETA' | 'FICHA',
  numeroAmostra: number | null = null,
): Promise<{ reimpressao: boolean }> {
  const { data } = await api.post(`/api/recebimento/exames/${id}/impressoes`, {
    tipo,
    numero_amostra: numeroAmostra,
  });
  return data;
}

/** Dados do termo de não conformidade. */
export async function obterTermoNaoConformidade(id: number): Promise<TermoNaoConformidade> {
  const { data } = await api.get<TermoNaoConformidade>(`/api/recebimento/nao-conformidades/${id}`);
  return data;
}

/** Registra a impressão do termo de não conformidade. */
export async function registrarImpressaoDoTermo(id: number): Promise<void> {
  await api.post(`/api/recebimento/nao-conformidades/${id}/impressoes`);
}

/** Texto do código de barras da etiqueta interna: `HP-0001/26` ou `HP-0001/26-2`. */
export function codigoDaEtiqueta(numeroInterno: string, numeroAmostra: number | null = null): string {
  return numeroAmostra === null ? numeroInterno : `${numeroInterno}-${numeroAmostra}`;
}

/** Mostra data e hora no fuso do hospital. */
export const formatarMomento = (valor: string | null) =>
  valor ? new Date(valor).toLocaleString('pt-BR', { timeZone: 'America/Recife' }) : '';

/** Mostra uma data AAAA-MM-DD do AGHU como DD/MM/AAAA, sem conversão de fuso. */
export const formatarDia = (valor: string | null) =>
  valor ? valor.split('-').reverse().join('/') : 'Não informada';
