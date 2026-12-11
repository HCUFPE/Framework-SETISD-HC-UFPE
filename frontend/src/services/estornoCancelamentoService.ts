import api from './api';

// ---------------------------------------------------------------------------
// API do estorno do recebimento e do cancelamento do exame (UC004, UC010).
// ---------------------------------------------------------------------------

export interface MotivoDaAcao {
  id: number;
  descricao: string;
  exige_detalhamento: boolean;
}

export interface EtapaDaTrilha {
  etapa: string;
  rotulo: string;
  atual: boolean;
  concluida: boolean;
}

export interface TelaEstornoCancelamento {
  exame_id: number;
  numero_interno: string;
  tipo: string;
  paciente: string | null;
  codigo_solicitacao: string;
  recebido_em: string;
  recebido_por: string;
  recebido_por_nome: string;
  situacao: 'ATIVO' | 'ESTORNADO' | 'CANCELADO';
  trilha: EtapaDaTrilha[];
  pode_estornar: boolean;
  aviso: string;
  ultimo_registro: {
    acao: 'ESTORNO' | 'CANCELAMENTO';
    motivo: string;
    observacao: string | null;
    registrado_por: string;
    registrado_em: string;
  } | null;
  motivos_estorno: MotivoDaAcao[];
  motivos_cancelamento: MotivoDaAcao[];
}

export const estornoCancelamentoService = {
  async obterTela(exameId: number): Promise<TelaEstornoCancelamento> {
    const { data } = await api.get<TelaEstornoCancelamento>(`/api/recebimento/exames/${exameId}/estorno-cancelamento`);
    return data;
  },

  async estornar(exameId: number, motivoId: number, observacao: string): Promise<void> {
    await api.post(`/api/recebimento/exames/${exameId}/estorno`, { motivo_id: motivoId, observacao: observacao || null });
  },

  async cancelar(exameId: number, motivoId: number, observacao: string): Promise<void> {
    await api.post(`/api/recebimento/exames/${exameId}/cancelamento`, { motivo_id: motivoId, observacao });
  },
};

/** "hoje 14:32" ou "08/12 14:32", no fuso do hospital. */
export function quandoNoHospital(iso: string): string {
  const fuso = { timeZone: 'America/Recife' } as const;
  const data = new Date(iso);
  const dia = data.toLocaleDateString('pt-BR', { ...fuso, day: '2-digit', month: '2-digit' });
  const hoje = new Date().toLocaleDateString('pt-BR', { ...fuso, day: '2-digit', month: '2-digit' });
  const hora = data.toLocaleTimeString('pt-BR', { ...fuso, hour: '2-digit', minute: '2-digit' });
  return `${dia === hoje ? 'hoje' : dia} ${hora}`;
}
