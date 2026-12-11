/** Implementações HTTP dos contratos AP existentes; não usa estado mock como fallback. */
import type { AxiosResponse } from 'axios';
import api from '../api';
import type {
  CasoElegivelIhq,
  AuditLog,
  CasoAp,
  ConfirmarEntradaInput,
  DevolucaoDetalhada,
  ExameIhq,
  LeituraSolicitacao,
  RegistrarNaoConformidadeInput,
  ResultadoBuscaCasos,
  Responsavel,
  SituacaoDevolucao,
  SolicitacaoAghu,
  VincularIhqInput,
} from '../../types/ap';
import {
  ServiceError,
  type AghuService,
  type AuditoriaService,
  type CasoService,
  type IhqService,
  type MacroscopiaService,
  type MascaraService,
  type MicroscopiaService,
  type NaoConformidadeService,
  type PainelService,
  type ProcessamentoService,
} from './types';

async function requisicao<T>(operacao: () => Promise<AxiosResponse<T>>): Promise<T> {
  try {
    const resposta = await operacao();
    return resposta.data;
  } catch (erro: unknown) {
    if (erro && typeof erro === 'object' && 'isAxiosError' in erro) {
      const axiosErro = erro as {
        response?: { status?: number; data?: { detail?: unknown } };
        message?: string;
      };
      const status = axiosErro.response?.status ?? 503;
      const detail = axiosErro.response?.data?.detail;
      throw new ServiceError(
        status,
        typeof detail === 'string'
          ? detail
          : status === 503
            ? 'Não foi possível conectar ao servidor. Tente novamente.'
            : axiosErro.message ?? 'Não foi possível concluir a operação.',
      );
    }
    throw new ServiceError(503, 'Não foi possível conectar ao servidor. Tente novamente.');
  }
}

/** Argumentos Responsavel mantidos por compatibilidade; nunca são enviados à API. */
export const aghuServiceHttp: AghuService = {
  listarPendentes: () => requisicao(() => api.get('/api/ap/solicitacoes/pendentes')),
  contarPendentes: () => requisicao(() => api.get('/api/ap/solicitacoes/pendentes/contagem')),
  lerSolicitacao: (codigo) => requisicao(() => api.get(`/api/ap/solicitacoes/${encodeURIComponent(codigo)}`)),
  listarExamesDaSolicitacao: (codigo) =>
    requisicao(() => api.get(`/api/ap/solicitacoes/${encodeURIComponent(codigo)}/exames`)),
  cancelarExame: (solicitacaoId, motivo) =>
    requisicao(() => api.post('/api/ap/solicitacoes/cancelamento', { solicitacaoId, motivo })),
};

export const casoServiceHttp: CasoService = {
  listar: () => requisicao(() => api.get('/api/ap/casos')),
  obter: async (numeroInterno) => {
    try {
      return await requisicao(() => api.get(`/api/ap/casos/${encodeURIComponent(numeroInterno)}`));
    } catch (erro) {
      if (erro instanceof ServiceError && erro.status === 404) return null;
      throw erro;
    }
  },
  buscarElegiveisIhq: (termo) => requisicao(() => api.get('/api/ap/casos/elegiveis-derivacao', { params: { termo } })),
  confirmarEntrada: (input: ConfirmarEntradaInput, _usuario: Responsavel) =>
    requisicao(() => api.post('/api/ap/recebimentos', input)),
  vincularIhq: (input: VincularIhqInput, _usuario: Responsavel) =>
    requisicao(() => api.post('/api/ap/recebimentos/ihq', input)),
  cancelar: (numeroInterno: string, motivo: string, _usuario: Responsavel) =>
    requisicao(() => api.post('/api/ap/casos/cancelamento', { numeroInterno, motivo })),
  cancelarIhq: (codigoInternoIhq: string, motivo: string, _usuario: Responsavel) =>
    requisicao(() => api.post('/api/ap/ihqs/cancelamento', { codigoInternoIhq, motivo })),
  registrarAcionamentoPlantao: (numeroInterno: string, _usuario: Responsavel) =>
    requisicao(() => api.post('/api/ap/casos/acionamentos-plantao', { numeroInterno })),
  buscar: (termo: string, limite: number) =>
    requisicao(() => api.get('/api/ap/casos/busca', { params: { termo, limite } })),
};

export const naoConformidadeServiceHttp: NaoConformidadeService = {
  registrar: (input: RegistrarNaoConformidadeInput, _usuario: Responsavel) =>
    requisicao(() => api.post('/api/ap/nao-conformidades', input)),
  listarDevolucoes: () => requisicao(() => api.get('/api/ap/devolucoes')),
  atualizarSituacao: (devolucaoId: number, situacao: SituacaoDevolucao, _usuario: Responsavel) =>
    requisicao(() => api.patch(`/api/ap/devolucoes/${devolucaoId}/situacao`, { situacao })),
};

export const microscopiaServiceHttp: MicroscopiaService = {
  listarFila: () => requisicao(() => api.get('/api/ap/microscopia/fila')),
  obterParecer: (numeroInterno) => requisicao(() => api.get('/api/ap/microscopia/parecer', { params: { numero: numeroInterno } })),
  salvarRascunho: (numeroInterno, texto) => requisicao(() => api.put('/api/ap/microscopia/parecer', { numeroInterno, texto })),
  enviarParecer: (numeroInterno, texto) => requisicao(() => api.post('/api/ap/microscopia/parecer/envio', { numeroInterno, texto })),
  listarFilaAprovacao: () => requisicao(() => api.get('/api/ap/microscopia/aprovacao/fila')),
  devolverParecer: (numeroInterno, motivo) =>
    requisicao(() => api.post('/api/ap/microscopia/parecer/devolucao', { numeroInterno, motivo })),
  aprovarParecer: (numeroInterno) => requisicao(() => api.post('/api/ap/microscopia/parecer/aprovacao', { numeroInterno })),
};

/** Sem implementação mock: o painel só exibe dados reais da API. */
export const painelServiceHttp: PainelService = {
  obterResumo: () => requisicao(() => api.get('/api/ap/painel/resumo')),
};

export const auditoriaServiceHttp: AuditoriaService = {
  listar: () => requisicao(() => api.get('/api/ap/auditoria')),
};

export type {
  AuditLog,
  CasoAp,
  CasoElegivelIhq,
  DevolucaoDetalhada,
  ExameIhq,
  LeituraSolicitacao,
  ResultadoBuscaCasos,
  SolicitacaoAghu,
};

/** Bancada de Macroscopia; o responsável vem do token no backend e nunca é enviado. */
export const macroscopiaServiceHttp: MacroscopiaService = {
  listarFila: (situacao = 'TODAS') => requisicao(() => api.get('/api/ap/macroscopia/fila', { params: { situacao } })),
  registrarChegada: (codigo) => requisicao(() => api.post('/api/ap/macroscopia/chegadas', { codigo })),
  obterBancada: (numeroInterno) =>
    requisicao(() => api.get('/api/ap/macroscopia/registro', { params: { numero: numeroInterno } })),
  salvarRascunho: (input) => requisicao(() => api.put('/api/ap/macroscopia/registro', input)),
  concluir: (input) => requisicao(() => api.post('/api/ap/macroscopia/conclusao', input)),
  criarCassete: (input) => requisicao(() => api.post('/api/ap/macroscopia/cassetes', input)),
  alterarCassete: (input) => requisicao(() => api.put('/api/ap/macroscopia/cassetes', input)),
  removerCassete: (numeroInterno, codigo) =>
    requisicao(() => api.delete('/api/ap/macroscopia/cassetes', { params: { numero: numeroInterno, codigo } })),
  umCassetePorAmostra: (numeroInterno) =>
    requisicao(() => api.post('/api/ap/macroscopia/cassetes/por-amostra', { numeroInterno })),
  registrarNaoConformidade: (input) => requisicao(() => api.post('/api/ap/macroscopia/nao-conformidades', input)),
  corrigirLaudo: (input) => requisicao(() => api.post('/api/ap/macroscopia/laudo/versoes', input)),
};

/** O número interno tem barra: vai no corpo ou na query, nunca no caminho. */
export const processamentoServiceHttp: ProcessamentoService = {
  listarFila: (situacao = 'TODAS') => requisicao(() => api.get('/api/ap/processamento/fila', { params: { situacao } })),
  registrarChegada: (codigo) => requisicao(() => api.post('/api/ap/processamento/chegadas', { codigo })),
  obterBancada: (numeroInterno) =>
    requisicao(() => api.get('/api/ap/processamento/bancada', { params: { numero: numeroInterno } })),
  gerarLaminasSugeridas: (numeroInterno) =>
    requisicao(() => api.post('/api/ap/processamento/laminas/sugeridas', { numeroInterno })),
  criarLamina: (input) => requisicao(() => api.post('/api/ap/processamento/laminas', input)),
  removerLamina: (numeroInterno, codigo) =>
    requisicao(() => api.delete('/api/ap/processamento/laminas', { params: { numero: numeroInterno, codigo } })),
  concluir: (numeroInterno) => requisicao(() => api.post('/api/ap/processamento/conclusao', { numeroInterno })),
};

/** Cadastro de máscaras (`mascaras:gerenciar`) e máscaras ativas da bancada (`macroscopia:registrar`). */
export const mascaraServiceHttp: MascaraService = {
  listar: () => requisicao(() => api.get('/api/ap/mascaras')),
  listarAtivas: () => requisicao(() => api.get('/api/ap/macroscopia/mascaras')),
  criar: (input) => requisicao(() => api.post('/api/ap/mascaras', input)),
  atualizar: (id, input) => requisicao(() => api.put(`/api/ap/mascaras/${id}`, input)),
  alterarSituacao: (id, ativo) => requisicao(() => api.patch(`/api/ap/mascaras/${id}/situacao`, { ativo })),
};

/** Fila, chegada e bancada da IHQ: códigos com barra sempre em query ou corpo, nunca no path. */
export const ihqServiceHttp: IhqService = {
  listarFila: (filtros = {}) => {
    const params: Record<string, string | boolean> = {};
    if (filtros.situacao && filtros.situacao !== 'TODAS') params.situacao = filtros.situacao;
    if (filtros.somenteUrgentes) params.somenteUrgentes = true;
    if (filtros.busca?.trim()) params.busca = filtros.busca.trim();
    return requisicao(() => api.get('/api/ap/ihq/fila', { params }));
  },
  registrarChegada: (codigo) => requisicao(() => api.post('/api/ap/ihq/chegadas', { codigo })),
  obterBancada: (codigoInternoIhq) =>
    requisicao(() => api.get('/api/ap/ihq/bancada', { params: { codigo: codigoInternoIhq } })),
  criarRodada: (input) => requisicao(() => api.post('/api/ap/ihq/rodadas', input)),
  atualizarRodada: (input) => requisicao(() => api.put('/api/ap/ihq/rodadas', input)),
  concluirRodada: (input) => requisicao(() => api.post('/api/ap/ihq/rodadas/conclusao', input)),
  concluirExame: (input) => requisicao(() => api.post('/api/ap/ihq/conclusao', input)),
};

