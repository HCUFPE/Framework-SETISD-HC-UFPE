import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { useToast } from 'vue-toastification';
import api from '../services/api';
import { mensagemErro } from '../services/requisicao';
import type {
  IFiltrosFila,
  IFiltrosKpi,
  IKpiDashboard,
  IKpiDashboardView,
  PeriodoDashboard,
  RegiaoGeografica,
} from '../types/exames';
import { consultarFila, useExamesStore } from './exames';
import { useImportacoesStore } from './importacoes';

const MS_DIA = 24 * 60 * 60 * 1000;

const LABELS_REGIAO: Record<RegiaoGeografica, string> = {
  CAPITAL: 'Capital (Recife)',
  RMR: 'Região Metropolitana (RMR)',
  INTERIOR: 'Interior de PE',
  NAO_INFORMADO: 'Não Informado',
};

const ORDEM_REGIOES: RegiaoGeografica[] = ['CAPITAL', 'RMR', 'INTERIOR', 'NAO_INFORMADO'];

function dataUtc(valor: string): number {
  return Date.parse(/(Z|[+-]\d{2}:?\d{2})$/i.test(valor) ? valor : `${valor}Z`);
}

const RECORTES_FILA: IFiltrosFila[] = [
  {},
  { status_operacional: 'CONFIRMADO_AGENDADO_AGHU' },
  { status_operacional: 'SEM_RESPOSTA_24H' },
  { status_operacional: 'CANCELADO' },
  { status_higienizacao: 'DUPLICADA' },
  { status_higienizacao: 'DIVERGENCIA_EXAME' },
  { status_higienizacao: 'NAO_ENCONTRADA' },
];

export const useDashboardStore = defineStore('dashboard', () => {
  const periodoDias = ref<PeriodoDashboard>('TODOS');
  const unidadeFiltro = ref<string>('');
  const atualizando = ref<boolean>(false);
  const ultimaAtualizacao = ref<string>('');

  const examesStore = useExamesStore();
  const importacoesStore = useImportacoesStore();
  const toast = useToast();
  const kpisApi = ref<IKpiDashboard | null>(null);
  const periodoCarregado = ref<PeriodoDashboard>('TODOS');
  let consultaAtual = 0;

  const itensRecorte = computed(() => {
    const limiteMs = periodoDias.value === 'TODOS' ? null : Date.now() - periodoDias.value * MS_DIA;
    return examesStore.itensEnriquecidos.filter((item) =>
      (!unidadeFiltro.value || item.unidadeSolicitante === unidadeFiltro.value) &&
      (limiteMs === null || (item.dataSolicitacao !== null && dataUtc(item.dataSolicitacao) >= limiteMs)),
    );
  });

  const kpis = computed<IKpiDashboardView>(() => {
    const agoraMs = Date.now();
    const itensValidos = itensRecorte.value.filter((item) => item.statusHigienizacao === 'VALIDA');
    const ativosNaFila = itensValidos.filter(
      (item) =>
        item.statusOperacional === 'NA_FILA' ||
        item.statusOperacional === 'AGUARDANDO_CONFIRMACAO_24H',
    );

    const totalNaFila = itensValidos.filter(
      (item) => item.statusOperacional === 'NA_FILA',
    ).length;

    const aguardando24h = itensValidos.filter(
      (item) => item.statusOperacional === 'AGUARDANDO_CONFIRMACAO_24H',
    ).length;

    const prazo24hVencidos = ativosNaFila.filter((item) =>
      item.statusOperacional === 'AGUARDANDO_CONFIRMACAO_24H' &&
      item.prazoConfirmacaoEm !== null && dataUtc(item.prazoConfirmacaoEm) <= agoraMs,
    ).length;

    const confirmadosAgendados = itensValidos.filter(
      (item) => item.statusOperacional === 'CONFIRMADO_AGENDADO_AGHU',
    ).length;

    const semResposta24h = itensValidos.filter(
      (item) => item.statusOperacional === 'SEM_RESPOSTA_24H',
    ).length;

    const totalDecididos24h = confirmadosAgendados + semResposta24h;
    const taxaConfirmacao24h =
      totalDecididos24h > 0
        ? Math.round((confirmadosAgendados / totalDecididos24h) * 100)
        : 0;

    const duplicidadesBarradas = itensRecorte.value.filter((i) => i.statusHigienizacao === 'DUPLICADA').length;
    const divergenciasDetectadas = itensRecorte.value.filter((i) => i.statusHigienizacao === 'DIVERGENCIA_EXAME').length;
    const naoEncontradasAghu = itensRecorte.value.filter((i) => i.statusHigienizacao === 'NAO_ENCONTRADA').length;

    // Tempo médio de espera (dias) dos itens ativos na fila
    const esperasDias = ativosNaFila
      .map((item) => {
        if (!item.dataSolicitacao) {
          return null;
        }
        const ts = dataUtc(item.dataSolicitacao);
        if (Number.isNaN(ts)) {
          return null;
        }
        return Math.max(0, (agoraMs - ts) / MS_DIA);
      })
      .filter((v): v is number => v !== null);

    const tempoMedioEsperaDias =
      esperasDias.length > 0
        ? Number((esperasDias.reduce((acc, v) => acc + v, 0) / esperasDias.length).toFixed(1))
        : 0;

    const totalTfdFila = ativosNaFila.filter((item) => item.utilizaTfd).length;

    // Volume na fila ativa por exame
    const mapaExames = new Map<string, { codigoExame: string; exame: string; quantidade: number }>();
    for (const item of ativosNaFila) {
      const codigo = item.codigoExame ?? 'PENDENTE';
      const nome = item.nomeExame ?? 'Aguardando Vínculo AGHU';
      const atual = mapaExames.get(codigo);
      if (atual) {
        atual.quantidade += 1;
      } else {
        mapaExames.set(codigo, { codigoExame: codigo, exame: nome, quantidade: 1 });
      }
    }
    const filaPorExame = Array.from(mapaExames.values()).sort(
      (a, b) => b.quantidade - a.quantidade || a.codigoExame.localeCompare(b.codigoExame),
    );

    // Volume na fila ativa por unidade solicitante
    const mapaUnidades = new Map<string, number>();
    for (const item of ativosNaFila) {
      const unidade = item.unidadeSolicitante ?? 'Sem Unidade Vinculada';
      mapaUnidades.set(unidade, (mapaUnidades.get(unidade) ?? 0) + 1);
    }
    const filaPorUnidade = Array.from(mapaUnidades.entries())
      .map(([unidade, quantidade]) => ({ unidade, quantidade }))
      .sort((a, b) => b.quantidade - a.quantidade || a.unidade.localeCompare(b.unidade));

    // Distribuição geográfica da fila ativa
    const mapaRegiao = new Map<RegiaoGeografica, number>();
    for (const reg of ORDEM_REGIOES) {
      mapaRegiao.set(reg, 0);
    }
    for (const item of ativosNaFila) {
      mapaRegiao.set(item.regiaoGeografica, (mapaRegiao.get(item.regiaoGeografica) ?? 0) + 1);
    }
    const totalAtivos = ativosNaFila.length;
    const filaPorRegiao = ORDEM_REGIOES.map((regiao) => {
      const quantidade = mapaRegiao.get(regiao) ?? 0;
      const percentual = totalAtivos > 0 ? Math.round((quantidade / totalAtivos) * 100) : 0;
      return {
        regiao,
        label: LABELS_REGIAO[regiao],
        quantidade,
        percentual,
      };
    });

    const agregado = !unidadeFiltro.value && periodoCarregado.value === periodoDias.value
      ? kpisApi.value
      : null;
    const examesPorCodigo = new Map(filaPorExame.map((item) => [item.codigoExame, item.exame]));
    const regioesApi = new Map(agregado?.filaPorRegiao.map(({ regiao, quantidade }) => [regiao, quantidade]));

    return {
      totalNaFila: agregado?.totalNaFila ?? totalNaFila,
      aguardando24h: agregado?.aguardando24h ?? aguardando24h,
      prazo24hVencidos: agregado?.prazo24hVencidos ?? prazo24hVencidos,
      confirmadosAgendados: agregado?.confirmadosAgendados ?? confirmadosAgendados,
      semResposta24h,
      taxaConfirmacao24h,
      duplicidadesBarradas: agregado?.duplicidadesBarradas ?? duplicidadesBarradas,
      divergenciasDetectadas: agregado?.divergenciasDetectadas ?? divergenciasDetectadas,
      naoEncontradasAghu,
      tempoMedioEsperaDias: agregado?.tempoMedioEsperaDias ?? tempoMedioEsperaDias,
      totalTfdFila,
      filaPorExame: agregado?.filaPorExame.map(({ exame, quantidade }) => ({
        codigoExame: exame,
        exame: examesPorCodigo.get(exame) ?? exame,
        quantidade,
      })) ?? filaPorExame,
      filaPorUnidade,
      filaPorRegiao: agregado ? ORDEM_REGIOES.map((regiao) => {
        const quantidade = regioesApi.get(regiao) ?? 0;
        return {
          regiao,
          label: LABELS_REGIAO[regiao],
          quantidade,
          percentual: agregado.totalNaFila ? Math.round(quantidade / agregado.totalNaFila * 100) : 0,
        };
      }) : filaPorRegiao,
    };
  });

  async function definirPeriodo(dias: PeriodoDashboard): Promise<void> {
    periodoDias.value = dias;
    await atualizarIndicadores();
  }

  function definirUnidade(unidade: string): void {
    unidadeFiltro.value = unidade;
  }

  async function atualizarIndicadores(): Promise<void> {
    const consulta = ++consultaAtual;
    const periodo = periodoDias.value;
    const params: IFiltrosKpi | undefined = periodo === 'TODOS'
      ? undefined
      : { data_inicio: new Date(Date.now() - periodo * MS_DIA).toISOString() };
    atualizando.value = true;
    try {
      const [agregado, recortes] = await Promise.all([
        api.get<IKpiDashboard>('/api/dashboard/kpis', { params }),
        Promise.all(RECORTES_FILA.map((filtros) => consultarFila(filtros))),
        importacoesStore.carregarHistorico(),
      ]);
      if (consulta !== consultaAtual) return;
      kpisApi.value = agregado.data;
      examesStore.itensEnriquecidos = recortes.flatMap(({ data }) => data);
      periodoCarregado.value = periodo;
      ultimaAtualizacao.value = new Date().toISOString();
    } catch (e) {
      if (consulta === consultaAtual) {
        toast.error(mensagemErro(e, 'Não foi possível atualizar os indicadores.'));
      }
    } finally {
      if (consulta === consultaAtual) atualizando.value = false;
    }
  }

  return {
    periodoDias,
    unidadeFiltro,
    atualizando,
    ultimaAtualizacao,
    kpis,
    definirPeriodo,
    definirUnidade,
    atualizarIndicadores,
  };
});
