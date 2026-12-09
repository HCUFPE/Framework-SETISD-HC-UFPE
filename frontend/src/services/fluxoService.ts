import api from './api';

export interface CassetePayload {
  codigo: string;
  amostra_numero: number;
  amostra_topografia: string;
  fragmentos: string;
  processamento: string;
  coloracao: string;
}

export interface MacroscopiaPayload {
  mascara_utilizada?: string;
  descricao_final: string;
  cassetes: CassetePayload[];
}

export interface LaminaExtraPayload {
  cassete_codigo: string;
  coloracao: string;
  quantidade: number;
  pedido_por: string;
}

export const fluxoService = {
  async listarFilaSetor(setor: string) {
    const { data } = await api.get(`/api/fluxo/filas/${setor}`);
    return data;
  },

  async confirmarChegadaSetor(setor: string, casoId: string) {
    const { data } = await api.post(`/api/fluxo/filas/${setor}/confirmar-chegada/${casoId}`);
    return data;
  },

  async obterDetalheMacroscopia(casoId: string) {
    const { data } = await api.get(`/api/fluxo/macroscopia/${casoId}`);
    return data;
  },

  async salvarRascunhoMacroscopia(casoId: string, payload: MacroscopiaPayload) {
    const { data } = await api.put(`/api/fluxo/macroscopia/${casoId}/rascunho`, payload);
    return data;
  },

  async concluirMacroscopia(casoId: string, payload: MacroscopiaPayload) {
    const { data } = await api.post(`/api/fluxo/macroscopia/${casoId}/concluir`, payload);
    return data;
  },

  async obterDetalheProcessamento(casoId: string) {
    const { data } = await api.get(`/api/fluxo/processamento/${casoId}`);
    return data;
  },

  async registrarEtapaCassete(casoId: string, casseteCodigo: string, etapa: string) {
    const { data } = await api.patch(
      `/api/fluxo/processamento/${casoId}/cassetes/${casseteCodigo}/etapas`,
      { etapa, concluida: true }
    );
    return data;
  },

  async cadastrarLaminaExtra(casoId: string, payload: LaminaExtraPayload) {
    const { data } = await api.post(`/api/fluxo/processamento/${casoId}/laminas`, payload);
    return data;
  },

  async encaminharParaMicroscopia(casoId: string) {
    const { data } = await api.post(`/api/fluxo/processamento/${casoId}/encaminhar-microscopia`);
    return data;
  },
};