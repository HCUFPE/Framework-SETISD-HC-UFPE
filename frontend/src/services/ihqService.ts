import api from './api';

export interface AnticorpoItem {
  id: number;
  nome: string;
}

export interface AbaSetor {
  key: string;
  label: string;
  count: number;
  route: string;
}

export interface IhqAReceber {
  exame_id: number;
  numero_interno: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  urgente: boolean;
  hp_origem: string;
  recebido_em: string;
  recebido_por: string;
}

export interface IhqNaFila {
  exame_id: number;
  numero_interno: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  urgente: boolean;
  externo: boolean;
  pedido_posterior?: boolean;
  hp_origem: string;
  hp_origem_id: number | null;
  rodada_numero: number;
  situacao: 'A_FAZER' | 'EM_ANDAMENTO' | 'LAMINAS_PRONTAS';
  tecnico_id: string | null;
  qtde_laminas: number | null;
  qtde_blocos: number;
  qtde_anticorpos: number;
  anticorpos_nomes?: string[];
  envio_rede: string | null;
  chegou_em: string;
  responsavel_usuario: string | null;
}

export interface FilaIhqResposta {
  abas: AbaSetor[];
  a_receber: IhqAReceber[];
  fila: IhqNaFila[];
}

export interface RodadaIhqBloco {
  id: number;
  cassete_id: number | null;
  codigo: string | null;
  topografia?: string | null;
  identificacao: string | null;
}

export interface RodadaIhqAnticorpo {
  id: number;
  anticorpo_id: number;
  nome: string;
  resultado: string | null;
  percentual_celulas?: string | null;
  intensidade?: string | null;
  padrao?: string | null;
}

export interface RodadaIhq {
  id: number;
  numero: number;
  situacao: 'A_FAZER' | 'EM_ANDAMENTO' | 'LAMINAS_PRONTAS';
  tecnico_id: string | null;
  qtde_laminas: number | null;
  concluida_em: string | null;
  registrado_por?: string;
  registrado_em?: string;
  blocos: RodadaIhqBloco[];
  anticorpos: RodadaIhqAnticorpo[];
}

export interface IhqDetalhe {
  exame_id: number;
  numero_interno: string;
  tipo: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  especialidade: string | null;
  unidade: string | null;
  urgente: boolean;
  externo: boolean;
  caminho_externo: string | null;
  etapa_atual: string;
  recebido_sem_material: boolean;
  recebido_por: string;
  recebido_em: string;
  referencia_hp: string | null;
  referencia_externa: string | null;
  exame_origem: {
    exame_id: number;
    numero_interno: string;
    etapa_atual: string;
  } | null;
  cassetes_hp: Array<{
    id: number;
    codigo: string;
    amostra_numero: number;
    topografia: string;
    fragmentos: string;
  }>;
  rede_terceirizada: {
    id: number;
    instituicao_externa: string | null;
    descricao: string | null;
    situacao: string;
    registrado_por: string;
    registrado_em: string;
  } | null;
  rodadas: RodadaIhq[];
  catalogo_anticorpos: AnticorpoItem[];
  etapas: Array<{ etapa: string; rotulo: string; feita: boolean; atual: boolean }>;
  aghu: {
    nome_paciente: string | null;
    prontuario: string | null;
    sexo: string | null;
    data_nascimento: string | null;
    data_solicitacao: string | null;
    informacoes_clinica: string | null;
  } | null;
  aviso_aghu: string | null;
}

export interface SalvarRodadaPayload {
  blocos: Array<{ cassete_id?: number | null; identificacao?: string | null }>;
  anticorpo_ids: number[];
  tecnico_id: string | null;
  qtde_laminas: number | null;
}

const BASE = '/api/ihq';

export const ihqService = {
  async listarFila(): Promise<FilaIhqResposta> {
    const { data } = await api.get<FilaIhqResposta>(`${BASE}/fila`);
    return data;
  },

  async confirmarChegada(exameId: number | string) {
    const { data } = await api.post(`${BASE}/fila/confirmar-chegada/${exameId}`);
    return data;
  },

  async obterDetalhe(exameId: number | string): Promise<IhqDetalhe> {
    const { data } = await api.get<IhqDetalhe>(`${BASE}/exames/${exameId}`);
    return data;
  },

  async salvarRodada(exameId: number | string, payload: SalvarRodadaPayload): Promise<IhqDetalhe> {
    const { data } = await api.put<IhqDetalhe>(`${BASE}/exames/${exameId}/rodada`, payload);
    return data;
  },

  async concluirRodada(exameId: number | string): Promise<IhqDetalhe> {
    const { data } = await api.post<IhqDetalhe>(`${BASE}/exames/${exameId}/concluir`);
    return data;
  },
};
