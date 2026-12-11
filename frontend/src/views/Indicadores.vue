<template>
  <div class="space-y-4">
    <p v-if="erro" class="px-4 py-3 rounded-md border border-red-200 bg-red-50 text-sm text-red-800" data-testid="erro-indicadores">{{ erro }}</p>

    <!-- Alertas de nova congelação (RF020): no máximo dois por vez -->
    <div v-if="alertas.length" class="space-y-2" data-testid="alertas-congelacao">
      <div class="flex items-center justify-between gap-3">
        <h2 class="flex items-center gap-2 text-sm font-bold text-red-900">
          Novas congelações
          <span
            class="min-w-6 px-2 py-0.5 rounded-full bg-red-700 text-center text-xs font-bold text-white"
            :aria-label="`${alertas.length} congelações aguardando`"
            data-testid="total-alertas-congelacao"
          >
            {{ alertas.length }}
          </span>
        </h2>
        <div v-if="totalDePaginasDeAlertas > 1" class="flex items-center gap-2 text-xs text-gray-600">
          <span>{{ primeiroAlertaVisivel }}–{{ ultimoAlertaVisivel }} de {{ alertas.length }}</span>
          <button
            type="button"
            class="p-1 rounded border border-gray-300 bg-white hover:bg-gray-50 disabled:opacity-40"
            :disabled="paginaDeAlertas === 0"
            aria-label="Congelações anteriores"
            @click="paginaDeAlertas--"
          >
            <ChevronLeftIcon class="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            class="p-1 rounded border border-gray-300 bg-white hover:bg-gray-50 disabled:opacity-40"
            :disabled="paginaDeAlertas >= totalDePaginasDeAlertas - 1"
            aria-label="Próximas congelações"
            @click="paginaDeAlertas++"
          >
            <ChevronRightIcon class="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>
      <section
        v-for="alerta in alertasVisiveis"
        :key="alerta.codigo_solicitacao"
        class="flex flex-wrap items-center justify-between gap-3 px-4 py-3 rounded-lg border border-red-200 bg-red-50"
        data-testid="alerta-congelacao"
      >
        <p class="text-sm text-red-900">
          <strong>Nova congelação:</strong>
          solicitação {{ alerta.codigo_solicitacao }}<template v-if="alerta.origem"> · {{ alerta.origem }}</template>
          · residente de plantão: {{ alerta.residente_plantao ?? 'não escalado' }}
        </p>
        <router-link
          :to="{ path: '/recebimento', query: { codigo: alerta.codigo_solicitacao } }"
          class="px-4 py-2 rounded bg-red-700 text-sm font-bold text-white hover:bg-red-800"
        >
          Ver solicitação
        </router-link>
      </section>
    </div>

    <p v-if="painel?.aviso_aghu" class="px-4 py-2 rounded-md border border-amber-200 bg-amber-50 text-sm text-amber-800">
      {{ painel.aviso_aghu }}
    </p>

    <!-- Cards (RF019) -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4" data-testid="cards-indicadores">
      <section v-for="card in cards" :key="card.titulo" class="px-4 py-3 bg-white shadow-paper rounded-lg">
        <p class="text-xs text-gray-600">{{ card.titulo }}</p>
        <p class="mt-0.5 text-3xl font-extrabold text-gray-900">{{ card.valor }}</p>
        <p class="text-xs text-gray-600">{{ card.detalhe }}</p>
      </section>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
      <!-- Painel de urgências (RF030) -->
      <section class="lg:col-span-7 px-4 py-4 bg-white shadow-paper rounded-lg overflow-x-auto" data-testid="painel-urgencias">
        <h2 class="text-base font-bold text-gray-900">Painel de urgências</h2>
        <p v-if="painel && !painel.urgencias.length" class="mt-3 text-sm text-gray-500">Nenhuma urgência em aberto.</p>
        <table v-else-if="painel" class="mt-2 w-full text-sm">
          <thead>
            <tr class="text-xs font-semibold tracking-wider text-left text-gray-500 uppercase bg-gray-50">
              <th class="px-3 py-2 whitespace-nowrap">Nº interno</th>
              <th class="px-3 py-2">Tipo</th>
              <th class="px-3 py-2">Etapa atual</th>
              <th class="px-3 py-2 whitespace-nowrap">Tempo decorrido</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100">
            <tr
              v-for="item in painel.urgencias"
              :key="item.numero"
              class="cursor-pointer hover:bg-cyan-50"
              tabindex="0"
              data-testid="linha-urgencia"
              @click="abrir(item)"
              @keydown.enter="abrir(item)"
            >
              <td class="px-3 py-3 font-bold text-gray-900 whitespace-nowrap">{{ item.numero }}</td>
              <td class="px-3 py-3 text-gray-700 whitespace-nowrap">{{ item.tipo }}</td>
              <td class="px-3 py-3 text-gray-700">{{ item.etapa }}</td>
              <td class="px-3 py-3 whitespace-nowrap" :class="item.critico ? 'font-bold text-red-700' : 'text-gray-700'">
                {{ item.tempo_decorrido }}
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <!-- Exames por etapa -->
      <section class="lg:col-span-5 px-4 py-4 bg-white shadow-paper rounded-lg" data-testid="exames-por-etapa">
        <h2 class="text-base font-bold text-gray-900">Exames por etapa</h2>
        <ul v-if="painel" class="mt-3 space-y-2.5">
          <li v-for="item in painel.exames_por_etapa" :key="item.etapa" class="flex items-center gap-3 text-xs">
            <span class="w-44 shrink-0 text-gray-700 whitespace-nowrap">{{ item.rotulo }}</span>
            <span class="flex-1 h-2.5 rounded-sm bg-gray-100 overflow-hidden">
              <span class="block h-full rounded-sm bg-paper-primary" :style="{ width: larguraDaBarra(item.quantidade) }" />
            </span>
            <span class="w-6 shrink-0 text-right font-bold text-gray-900">{{ item.quantidade }}</span>
          </li>
        </ul>
      </section>
    </div>

    <p v-if="carregando && !painel" class="px-4 py-6 text-center text-gray-500">Carregando os indicadores...</p>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { ChevronLeftIcon, ChevronRightIcon } from '@heroicons/vue/24/outline';
import { indicadoresService, type PainelDeIndicadores, type UrgenciaDoPainel } from '../services/indicadoresService';
import { mensagemDeErro } from '../stores/recebimento';

const ATUALIZAR_A_CADA_MS = 60_000;
const ALERTAS_POR_VEZ = 2;

const router = useRouter();
const painel = ref<PainelDeIndicadores | null>(null);
const carregando = ref(false);
const erro = ref<string | null>(null);
let temporizador: ReturnType<typeof setInterval> | undefined;

const paginaDeAlertas = ref(0);
const alertas = computed(() => painel.value?.alertas ?? []);
const totalDePaginasDeAlertas = computed(() => Math.ceil(alertas.value.length / ALERTAS_POR_VEZ));
const alertasVisiveis = computed(() =>
  alertas.value.slice(paginaDeAlertas.value * ALERTAS_POR_VEZ, (paginaDeAlertas.value + 1) * ALERTAS_POR_VEZ),
);
const primeiroAlertaVisivel = computed(() => paginaDeAlertas.value * ALERTAS_POR_VEZ + 1);
const ultimoAlertaVisivel = computed(() => Math.min(alertas.value.length, (paginaDeAlertas.value + 1) * ALERTAS_POR_VEZ));

// A cada atualização a lista pode encolher: não deixa a página passar do fim.
watch(totalDePaginasDeAlertas, (total) => {
  if (paginaDeAlertas.value > Math.max(0, total - 1)) paginaDeAlertas.value = Math.max(0, total - 1);
});

const cards = computed(() => {
  const dados = painel.value?.cards;
  const valor = (numero: number | null | undefined, sufixo = '') => (numero === null || numero === undefined ? '—' : `${numero}${sufixo}`);
  return [
    { titulo: 'Amostras em análise', valor: valor(dados?.amostras_em_analise.valor), detalhe: dados?.amostras_em_analise.detalhe ?? '' },
    { titulo: 'Liberados no prazo', valor: valor(dados?.liberados_no_prazo.valor, '%'), detalhe: dados?.liberados_no_prazo.detalhe ?? '' },
    { titulo: 'Fora do prazo', valor: valor(dados?.fora_do_prazo.valor), detalhe: dados?.fora_do_prazo.detalhe ?? '' },
    { titulo: 'Rejeitadas ou canceladas', valor: valor(dados?.rejeitadas_ou_canceladas.valor), detalhe: dados?.rejeitadas_ou_canceladas.detalhe ?? '' },
  ];
});

const maiorQuantidade = computed(() => Math.max(1, ...(painel.value?.exames_por_etapa ?? []).map((item) => item.quantidade)));

/** Largura da barra proporcional à etapa com mais exames. */
const larguraDaBarra = (quantidade: number) => `${Math.round((100 * quantidade) / maiorQuantidade.value)}%`;

/** Exame recebido abre na Consulta; a Congelação ainda não recebida abre no Recebimento. */
function abrir(item: UrgenciaDoPainel) {
  if (item.exame_id) {
    router.push({ path: '/consulta', query: { termo: item.numero, exame: String(item.exame_id) } });
  } else {
    router.push({ path: '/recebimento', query: { codigo: item.numero } });
  }
}

async function carregar() {
  carregando.value = true;
  try {
    painel.value = await indicadoresService.obterPainel();
    erro.value = null;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar os indicadores.');
  } finally {
    carregando.value = false;
  }
}

onMounted(() => {
  carregar();
  temporizador = setInterval(carregar, ATUALIZAR_A_CADA_MS);
});

onUnmounted(() => clearInterval(temporizador));
</script>
