import api from './api';

// ---------------------------------------------------------------------------
// API da Consulta e histórico (RF018, UC012). Só leitura.
// ---------------------------------------------------------------------------

export type EstagioLaudo = 'SEM_LAUDO' | 'PRE_LAUDO' | 'APROVADO_AGUARDANDO_AGHU' | 'LIBERADO';

/** Exame encontrado na busca. */
export interface ExameEncontrado {
  exame_id: number;
  numero_interno: string;
  tipo: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  nome_paciente: string | null;
  origem: string;
  unidade: string | null;
  urgente: boolean;
  etapa_atual: string;
  etapa_rotulo: string;
  recebido_em: string | null;
}

export interface ResultadoDaBusca {
  termo: string;
  total: number;
  exames: ExameEncontrado[];
}

export interface LaminaDaConsulta {
  codigo: string;
  coloracao: string;
  situacao: string;
}

export interface BlocoDaConsulta {
  codigo: string;
  fragmentos: string;
  laminas: LaminaDaConsulta[];
}

export interface FrascoDaConsulta {
  numero_amostra: number;
  sigla_exame: string;
  descricao: string | null;
  cassetes: BlocoDaConsulta[];
}

export interface VinculoDoExame {
  exame_id: number | null;
  numero_interno: string;
  tipo: string | null;
  relacao: 'origem' | 'pedido' | 'referencia' | 'externa';
}

export interface MovimentacaoDoExame {
  momento: string | null;
  evento: string;
  responsavel: string | null;
  setor: string | null;
  tipo: 'MOVIMENTACAO' | 'NAO_CONFORMIDADE';
}

/** Detalhe da consulta. Nunca traz o texto do laudo, só o estágio. */
export interface ExameConsultado extends ExameEncontrado {
  recebido_por: string;
  externo: boolean;
  situacao: string;
  estagio_laudo: EstagioLaudo;
  estagio_laudo_rotulo: string;
  tempo_total: string | null;
  tempo_na_etapa: string | null;
  responsavel_etapa: string | null;
  patologista: string | null;
  vinculos: VinculoDoExame[];
  amostras: FrascoDaConsulta[];
  historico: MovimentacaoDoExame[];
}

export const consultaService = {
  /** Busca pelo nº interno, etiqueta, nº da solicitação, código de barras, prontuário ou nome. */
  /** Sem termo, devolve a lista inicial com os exames recebidos mais recentes. */
  async buscar(termo = ''): Promise<ResultadoDaBusca> {
    const { data } = await api.get<ResultadoDaBusca>('/api/consulta/exames', { params: termo ? { termo } : {} });
    return data;
  },

  async obterExame(exameId: number): Promise<ExameConsultado> {
    const { data } = await api.get<ExameConsultado>(`/api/consulta/exames/${exameId}`);
    return data;
  },
};

/** Data e hora curtas (DD/MM HH:MM) no fuso do hospital. */
export function formatarDiaHora(valor: string | null): string {
  if (!valor) return '';
  const partes = new Intl.DateTimeFormat('pt-BR', {
    timeZone: 'America/Recife',
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).formatToParts(new Date(valor));
  const parte = (tipo: string) => partes.find((item) => item.type === tipo)?.value ?? '';
  return `${parte('day')}/${parte('month')} ${parte('hour')}:${parte('minute')}`;
}
