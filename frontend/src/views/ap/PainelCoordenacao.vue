<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <p class="text-sm text-gray-600">
        Andamento dos casos por etapa. Sem dados identificáveis de pacientes.
      </p>
      <div class="flex items-center gap-3">
        <span v-if="store.resumo" class="text-xs text-gray-500" aria-live="polite">
          Atualizado em {{ formatarDataHora(store.resumo.geradoEm) }}
        </span>
        <Button variant="secondary" size="sm" :disabled="store.carregando" @click="store.carregar()">
          <template #icon><ArrowPathIcon class="h-4 w-4" aria-hidden="true" /></template>
          Atualizar
        </Button>
      </div>
    </div>

    <Alert v-if="store.erro" :variant="store.erro.tipo === 'negado' ? 'warning' : 'danger'" :title="tituloErro">
      <p>{{ store.erro.mensagem }}</p>
      <Button v-if="store.erro.tipo !== 'negado'" class="mt-3" variant="secondary" size="sm" @click="store.carregar()">
        Tentar novamente
      </Button>
    </Alert>

    <template v-else>
      <!-- Totais -->
      <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6" aria-label="Totais do setor">
        <Card v-for="card in cards" :key="card.rotulo">
          <p class="text-xs font-semibold uppercase tracking-wide text-gray-500">{{ card.rotulo }}</p>
          <p
            :class="card.destaque ? 'text-paper-danger-strong' : 'text-gray-900'"
            class="mt-1 text-3xl font-bold tabular-nums"
          >
            {{ store.carregando && !store.resumo ? '…' : card.valor }}
          </p>
          <p v-if="card.detalhe" class="mt-1 text-xs text-gray-500">{{ card.detalhe }}</p>
        </Card>
      </div>

      <!-- Andamento por etapa -->
      <Card>
        <div class="mb-3 flex flex-wrap items-baseline justify-between gap-2">
          <h2 class="text-lg font-semibold text-gray-900">Casos ativos por etapa</h2>
          <p class="text-xs text-gray-500">Tempo contado desde a entrada na etapa atual.</p>
        </div>
        <DataTable
          :headers="colunas"
          :items="linhas"
          :loading="store.carregando"
          :highlight="(item) => item.acimaDoPrazo > 0"
          :empty-text="textoVazio"
        >
          <template #cell-etapa="{ item }">
            <span class="font-semibold text-gray-900">{{ item.etapa }}</span>
          </template>
          <template #cell-ativos="{ item }">
            <span class="tabular-nums" :class="item.ativos ? 'font-bold text-gray-900' : 'text-gray-400'">{{ item.ativos }}</span>
          </template>
          <template #cell-urgentes="{ item }">
            <Badge v-if="item.urgentes" variant="danger">{{ item.urgentes }} URGENTE{{ item.urgentes > 1 ? 'S' : '' }}</Badge>
            <span v-else class="text-gray-400">0</span>
          </template>
          <template #cell-tempoMedio="{ item }">
            <span class="tabular-nums">{{ item.tempoMedio }}</span>
          </template>
          <template #cell-tempoMaximo="{ item }">
            <span class="tabular-nums" :class="item.acimaDoPrazo ? 'font-bold text-paper-danger-strong' : ''">{{ item.tempoMaximo }}</span>
          </template>
          <template #cell-prazo="{ item }">
            <Badge v-if="item.acimaDoPrazo" variant="warning">{{ item.acimaDoPrazo }} acima de {{ item.prazo }}</Badge>
            <span v-else class="text-gray-500">{{ item.prazo }}</span>
          </template>
        </DataTable>
        <p v-if="semCasosAtivos" class="mt-3 text-sm text-gray-500">Nenhum caso em andamento no momento.</p>
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue';
import { ArrowPathIcon } from '@heroicons/vue/24/outline';
import Alert from '../../components/Alert.vue';
import Badge from '../../components/Badge.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import DataTable from '../../components/DataTable.vue';
import { ETAPAS } from '../../constants/ap';
import { formatarDataHora, formatarDuracao } from '../../helpers/formato';
import { usePainelStore } from '../../stores/painel';

const store = usePainelStore();

const colunas = [
  { text: 'Etapa', value: 'etapa' },
  { text: 'Ativos', value: 'ativos' },
  { text: 'Urgentes', value: 'urgentes' },
  { text: 'Tempo médio', value: 'tempoMedio' },
  { text: 'Tempo máximo', value: 'tempoMaximo' },
  { text: 'Prazo da etapa', value: 'prazo' },
];

const tituloErro = computed(() => {
  switch (store.erro?.tipo) {
    case 'negado':
      return 'Acesso negado';
    case 'indisponivel':
      return 'Painel indisponível';
    default:
      return 'Não foi possível carregar o painel';
  }
});

const cards = computed(() => {
  const t = store.resumo?.totais;
  return [
    { rotulo: 'Casos ativos', valor: t?.ativos ?? 0, detalhe: t?.acimaDoPrazo ? `${t.acimaDoPrazo} acima do prazo` : '', destaque: false },
    { rotulo: 'Urgentes', valor: t?.urgentes ?? 0, detalhe: 'em andamento', destaque: (t?.urgentes ?? 0) > 0 },
    { rotulo: 'Concluídos hoje', valor: t?.concluidosHoje ?? 0, detalhe: 'laudos concluídos', destaque: false },
    { rotulo: 'Últimos 7 dias', valor: t?.concluidos7Dias ?? 0, detalhe: 'laudos concluídos', destaque: false },
    { rotulo: 'Cancelados', valor: t?.cancelados ?? 0, detalhe: '', destaque: false },
    { rotulo: 'Devolvidos', valor: t?.devolvidos ?? 0, detalhe: '', destaque: false },
  ];
});

const linhas = computed(() =>
  (store.resumo?.etapas ?? []).map((linha) => ({
    id: linha.etapa,
    etapa: ETAPAS[linha.etapa] ?? linha.etapa,
    ativos: linha.ativos,
    urgentes: linha.urgentes,
    acimaDoPrazo: linha.acimaDoPrazo,
    tempoMedio: formatarDuracao(linha.tempoMedioMinutos),
    tempoMaximo: formatarDuracao(linha.tempoMaximoMinutos),
    prazo: linha.prazoHoras === null ? '—' : formatarDuracao(linha.prazoHoras * 60),
  })),
);

const semCasosAtivos = computed(() => !!store.resumo && store.resumo.totais.ativos === 0);

const textoVazio = 'Nenhuma etapa para exibir.';

onMounted(() => {
  store.carregar();
});
</script>
