import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import api from '../services/api';
import { executar, mensagemErro } from '../services/requisicao';
import { useImportacoesStore } from './importacoes';
import type {
  IAtualizarStatusRequest,
  IBuscaAghuParams,
  IFiltrosFila,
  IItemFila,
  IItemFilaDetalhe,
  ISolicitacaoAghu,
  IVincularSolicitacaoRequest,
} from '../types/exames';

/** Remove valores vazios (e flags false) para não enviar query params sem efeito. */
function semVazios(params: object): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(params)
      .map(([chave, valor]) => [chave, typeof valor === 'string' ? valor.trim() : valor])
      .filter(([, valor]) => valor !== undefined && valor !== null && valor !== '' && valor !== false),
  );
}

export async function consultarFila(filtros: IFiltrosFila, limit?: number, offset?: number) {
  return api.get<IItemFila[]>('/api/exames/fila', {
    params: semVazios({ ...filtros, limit, offset }),
  });
}

/** Fila de exames (/api/exames): listagem paginada, detalhe, status, busca ativa e vínculo. */
export const useExamesStore = defineStore('exames', () => {
  const itens = ref<IItemFila[]>([]);
  const itensEnriquecidos = ref<IItemFila[]>([]);
  const importacoesStore = useImportacoesStore();
  const historicoImportacoes = computed(() => importacoesStore.historico);
  const unidadesDisponiveis = computed(() => [...new Set(
    itensEnriquecidos.value.flatMap(({ unidadeSolicitante }) =>
      unidadeSolicitante ? [unidadeSolicitante] : [],
    ),
  )].sort((a, b) => a.localeCompare(b, 'pt-BR')));

  let filtrosPendentes: IFiltrosFila = {};

  function definirFiltros(filtros: {
    codigoExame?: string;
    regiao?: IFiltrosFila['regiao'];
    statusHigienizacao?: IFiltrosFila['status_higienizacao'];
    apenas24hVencidos?: boolean;
    apenasTfd?: boolean;
  }) {
    filtrosPendentes = {
      ...filtrosPendentes,
      ...Object.fromEntries(Object.entries({
        codigo_exame: filtros.codigoExame,
        regiao: filtros.regiao,
        status_higienizacao: filtros.statusHigienizacao,
        apenas_24h_vencidos: filtros.apenas24hVencidos,
        apenas_tfd: filtros.apenasTfd,
      }).filter(([, valor]) => valor !== undefined)),
    };
  }

  function limparFiltros() {
    filtrosPendentes = {};
  }

  function consumirFiltros() {
    const filtros = filtrosPendentes;
    limparFiltros();
    return filtros;
  }
  const total = ref(0);
  const carregando = ref(false);
  const erro = ref<string | null>(null);

  const detalhe = ref<IItemFilaDetalhe | null>(null);
  const carregandoDetalhe = ref(false);
  const erroDetalhe = ref<string | null>(null);

  const salvando = ref(false);
  const erroAcao = ref<string | null>(null);

  const resultadosAghu = ref<ISolicitacaoAghu[]>([]);
  const buscandoAghu = ref(false);
  const erroAghu = ref<string | null>(null);

  const vencidos24h = ref<number | null>(null);
  let consultaVencidos = 0;

  function limparVencidos24h() {
    consultaVencidos += 1;
    vencidos24h.value = null;
  }

  async function atualizarVencidos24h() {
    const consulta = ++consultaVencidos;
    try {
      const resposta = await consultarFila({ apenas_24h_vencidos: true }, 1);
      if (consulta === consultaVencidos) {
        vencidos24h.value = Number(resposta.headers['x-total-count'] ?? resposta.data.length);
      }
    } catch {
      if (consulta === consultaVencidos) vencidos24h.value = null;
    }
  }

  let consultaFila = 0;
  let consultaDetalhe = 0;

  /**
   * Carrega uma página da fila na ordem da API; o total vem do header X-Total-Count.
   * Só a requisição mais recente escreve no estado: uma resposta lenta e antiga
   * (ex.: dois cliques em "Próxima") não sobrescreve a página atual.
   */
  async function carregarFila(filtros: IFiltrosFila, limit: number, offset: number) {
    const consulta = ++consultaFila;
    carregando.value = true;
    erro.value = null;
    try {
      const resposta = await consultarFila(filtros, limit, offset);
      if (consulta !== consultaFila) return null;
      itens.value = resposta.data;
      total.value = Number(resposta.headers['x-total-count'] ?? resposta.data.length);
      return resposta.data;
    } catch (e) {
      if (consulta !== consultaFila) return null;
      erro.value = mensagemErro(e);
      itens.value = [];
      total.value = 0;
      return null;
    } finally {
      if (consulta === consultaFila) carregando.value = false;
    }
  }

  /**
   * Detalhe com outros exames do prontuário, todos os alertas e orientações de preparo.
   * Respostas de um item aberto antes são descartadas, para o modal nunca mostrar outro paciente.
   */
  async function carregarDetalhe(id: number) {
    const consulta = ++consultaDetalhe;
    detalhe.value = null;
    carregandoDetalhe.value = true;
    erroDetalhe.value = null;
    try {
      const dados = (await api.get<IItemFilaDetalhe>(`/api/exames/fila/${id}`)).data;
      if (consulta !== consultaDetalhe) return null;
      detalhe.value = dados;
      return dados;
    } catch (e) {
      if (consulta === consultaDetalhe) erroDetalhe.value = mensagemErro(e);
      return null;
    } finally {
      if (consulta === consultaDetalhe) carregandoDetalhe.value = false;
    }
  }

  /** Invalida o detalhe em andamento (ex.: ao fechar o modal). */
  function descartarDetalhe() {
    consultaDetalhe += 1;
    detalhe.value = null;
    carregandoDetalhe.value = false;
  }

  /** Transição de status operacional (auditada no backend). */
  async function atualizarStatus(id: number, corpo: IAtualizarStatusRequest) {
    return executar(salvando, erroAcao, async () =>
      (await api.patch<IItemFilaDetalhe>(`/api/exames/fila/${id}/status`, corpo)).data,
    );
  }

  /** Busca ativa somente-leitura no AGHU (prontuário, solicitação ou nome). */
  async function buscarAghu(params: IBuscaAghuParams) {
    resultadosAghu.value = [];
    return executar(buscandoAghu, erroAghu, async () => {
      resultadosAghu.value = (
        await api.get<ISolicitacaoAghu[]>('/api/exames/aghu/buscar', { params: semVazios(params) })
      ).data;
      return resultadosAghu.value;
    });
  }

  /** Vincula ao item a solicitação correta encontrada no AGHU. */
  async function vincularSolicitacao(id: number, corpo: IVincularSolicitacaoRequest) {
    return executar(salvando, erroAcao, async () =>
      (await api.patch<IItemFilaDetalhe>(`/api/exames/fila/${id}/vincular-solicitacao`, corpo)).data,
    );
  }

  return {
    itens,
    itensEnriquecidos,
    historicoImportacoes,
    unidadesDisponiveis,
    definirFiltros,
    limparFiltros,
    consumirFiltros,
    total,
    carregando,
    erro,
    detalhe,
    carregandoDetalhe,
    erroDetalhe,
    salvando,
    erroAcao,
    resultadosAghu,
    buscandoAghu,
    erroAghu,
    vencidos24h,
    atualizarVencidos24h,
    limparVencidos24h,
    carregarFila,
    carregarDetalhe,
    descartarDetalhe,
    atualizarStatus,
    buscarAghu,
    vincularSolicitacao,
  };
});
