<template>
  <div class="space-y-4">
    <p class="text-sm text-gray-600">Pareceres preliminares enviados pelos residentes, aguardando a revisão do patologista.</p>

    <Alert v-if="store.erroAprovacao" :variant="store.erroAprovacao.tipo === 'negado' ? 'warning' : 'danger'" :title="tituloErro">
      <p>{{ store.erroAprovacao.mensagem }}</p>
      <Button v-if="store.erroAprovacao.tipo !== 'negado'" class="mt-3" variant="secondary" size="sm" @click="store.carregarAprovacao()">
        Tentar novamente
      </Button>
    </Alert>

    <Card v-else>
      <!-- Filtros -->
      <div class="flex flex-wrap items-end gap-3">
        <div class="min-w-64 flex-1">
          <label for="aprovacao-busca" class="form-label">Buscar</label>
          <div class="relative">
            <MagnifyingGlassIcon class="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-gray-400" aria-hidden="true" />
            <input
              id="aprovacao-busca"
              v-model="filtros.busca"
              type="search"
              autocomplete="off"
              class="form-control pl-10"
              placeholder="Nº interno, nº AGHU, prontuário ou nome"
            />
          </div>
        </div>
        <button
          type="button"
          :aria-pressed="filtros.somenteUrgentes"
          :class="
            filtros.somenteUrgentes
              ? 'border-paper-danger bg-paper-danger-soft text-paper-danger-strong'
              : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'
          "
          class="focus-ring inline-flex h-[38px] items-center gap-2 rounded-md border px-3 text-sm font-semibold transition active:scale-95"
          @click="filtros.somenteUrgentes = !filtros.somenteUrgentes"
        >
          <ExclamationTriangleIcon class="h-4 w-4" aria-hidden="true" />
          Somente urgentes
        </button>
      </div>

      <div class="mt-4 flex flex-wrap items-center justify-between gap-3">
        <FilterChips :chips="chips" @remove="removerFiltro" @clear="limparFiltros" />
        <p class="ml-auto text-sm text-gray-500" aria-live="polite">{{ resultado.length }} caso(s)</p>
      </div>

      <div class="mt-4">
        <DataTable
          :key="assinaturaFiltros"
          :headers="colunas"
          :items="linhas"
          :page-size="10"
          :loading="store.carregandoAprovacao"
          clickable
          :highlight="(item) => item.urgente"
          :empty-text="textoVazio"
          @row-click="abrir"
        >
          <template #cell-numeroInterno="{ item }">
            <span class="font-bold text-gray-900 tabular-nums">{{ item.numeroInterno }}</span>
            <Badge v-if="item.urgente" variant="danger" size="md" class="ml-2">URGENTE</Badge>
          </template>
          <template #cell-paciente="{ item }">
            <span class="block font-semibold text-gray-800">{{ item.paciente }}</span>
            <span class="text-xs text-gray-500">Pront. {{ item.prontuario }}</span>
          </template>
          <template #cell-desde="{ item }">
            <span class="block text-gray-800">{{ item.desde }}</span>
            <span class="text-xs text-gray-500">{{ item.decorrido }}</span>
          </template>
        </DataTable>
      </div>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue';
import { storeToRefs } from 'pinia';
import { useRouter } from 'vue-router';
import { ExclamationTriangleIcon, MagnifyingGlassIcon } from '@heroicons/vue/24/outline';
import Alert from '../../components/Alert.vue';
import Badge from '../../components/Badge.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import DataTable from '../../components/DataTable.vue';
import FilterChips, { type FilterChip } from '../../components/FilterChips.vue';
import { formatarDataHora, tempoDecorrido } from '../../helpers/formato';
import { filtrosFilaVazios, useMicroscopiaStore, type FiltrosFila } from '../../stores/microscopia';

const router = useRouter();
const store = useMicroscopiaStore();
const { filtrosAprovacao: filtros } = storeToRefs(store);

const colunas = [
  { text: 'Nº interno', value: 'numeroInterno' },
  { text: 'Paciente', value: 'paciente' },
  { text: 'Nº AGHU', value: 'aghu' },
  { text: 'Material', value: 'material' },
  { text: 'Aguardando desde', value: 'desde' },
];

const tituloErro = computed(() => {
  switch (store.erroAprovacao?.tipo) {
    case 'negado':
      return 'Acesso negado';
    case 'indisponivel':
      return 'Fila de aprovação indisponível';
    default:
      return 'Não foi possível carregar a fila de aprovação';
  }
});

/** Itens que atendem à busca e aos filtros. A ordem (urgentes e mais antigos primeiro) vem da API. */
const resultado = computed(() => {
  const f = filtros.value;
  const termo = f.busca.trim().toUpperCase();
  return store.itensAprovacao.filter((item) => {
    if (termo) {
      const alvo = [item.numeroInterno, item.codigoSolicitacao, item.prontuario, item.nomePaciente];
      if (!alvo.some((valor) => valor.toUpperCase().includes(termo))) return false;
    }
    if (f.somenteUrgentes && !item.urgente) return false;
    return true;
  });
});

const linhas = computed(() =>
  resultado.value.map((item) => ({
    id: item.numeroInterno,
    numeroInterno: item.numeroInterno,
    urgente: item.urgente,
    paciente: item.nomePaciente,
    prontuario: item.prontuario,
    aghu: item.codigoSolicitacao,
    material: item.material,
    desde: formatarDataHora(item.etapaAtualDesde),
    decorrido: tempoDecorrido(item.etapaAtualDesde),
  })),
);

const filtrosAtivos = computed(() => filtros.value.busca.trim() !== '' || filtros.value.somenteUrgentes);

/** Mensagem do vazio: distingue "não há casos na fila" de "nenhum caso atende aos filtros". */
const textoVazio = computed(() =>
  store.itensAprovacao.length === 0 && !filtrosAtivos.value
    ? 'Nenhum parecer aguardando aprovação.'
    : 'Nenhum caso encontrado. Revise a busca ou limpe os filtros.',
);

/** Muda a cada alteração de filtro e recria a tabela, voltando à primeira página. */
const assinaturaFiltros = computed(() => JSON.stringify(filtros.value));

const chips = computed<FilterChip[]>(() => {
  const f = filtros.value;
  const lista: FilterChip[] = [];
  if (f.busca.trim()) lista.push({ key: 'busca', label: `Busca: "${f.busca.trim()}"` });
  if (f.somenteUrgentes) lista.push({ key: 'somenteUrgentes', label: 'Somente urgentes' });
  return lista;
});

/** Remove apenas o filtro da etiqueta clicada. */
const removerFiltro = (chave: string) => {
  const padrao = filtrosFilaVazios();
  const k = chave as keyof FiltrosFila;
  filtros.value = { ...filtros.value, [k]: padrao[k] };
};

const limparFiltros = () => {
  filtros.value = filtrosFilaVazios();
};

const abrir = (item: { numeroInterno: string }) => {
  router.push(`/aprovacao/${item.numeroInterno}`);
};

onMounted(() => {
  store.carregarAprovacao();
});
</script>
