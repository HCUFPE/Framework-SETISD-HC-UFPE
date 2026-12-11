<template>
  <div class="space-y-4">
    <p v-if="erro" class="px-4 py-3 rounded-md border border-red-200 bg-red-50 text-sm text-red-800">
      {{ erro }}
    </p>

    <!-- Abas das filas por setor -->
    <nav class="flex flex-wrap items-center gap-2" aria-label="Filas por setor">
      <router-link
        v-for="aba in abas"
        :key="aba.key"
        :to="aba.route"
        class="px-3.5 py-1.5 rounded-full text-xs sm:text-sm font-semibold border transition-colors"
        :class="
          aba.key === 'ihq'
            ? 'bg-paper-primary text-white border-paper-primary'
            : 'bg-white text-gray-700 border-gray-300 hover:bg-gray-50'
        "
      >
        {{ aba.label }} · {{ aba.count }}
      </router-link>
    </nav>

    <!-- Faixa amarela: A receber -->
    <section
      v-if="aReceber.length > 0"
      class="rounded-lg bg-amber-400 text-gray-900 shadow-paper overflow-hidden"
    >
      <button
        type="button"
        class="w-full px-5 py-3 flex items-center justify-between text-left font-bold text-sm"
        @click="mostrarAReceber = !mostrarAReceber"
      >
        <span class="flex items-center gap-2"><BellIcon class="h-4 w-4 shrink-0" aria-hidden="true" /> {{ aReceber.length }} a receber</span>
        <span class="text-xs font-semibold">
          {{ mostrarAReceber ? 'Ocultar lista ▲' : 'Ver lista e confirmar chegada ▾' }}
        </span>
      </button>

      <div v-if="mostrarAReceber" class="bg-white border-t border-amber-300 overflow-x-auto">
        <table class="min-w-full divide-y divide-gray-200 text-sm">
          <thead class="bg-amber-50/70">
            <tr class="text-left text-[11px] font-bold uppercase tracking-wider text-gray-600">
              <th class="px-4 py-2.5">Nº IHQ</th>
              <th class="px-4 py-2.5">Vínculo</th>
              <th class="px-4 py-2.5">Prontuário / Origem</th>
              <th class="px-4 py-2.5">Recebido em</th>
              <th class="px-4 py-2.5 text-right">Ação</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100">
            <tr v-for="item in aReceber" :key="item.exame_id" class="hover:bg-gray-50">
              <td class="px-4 py-2.5 font-bold text-gray-900">
                {{ item.numero_interno }}
                <span
                  v-if="item.urgente"
                  class="ml-1.5 px-2 py-0.5 rounded-full bg-red-600 text-[11px] font-bold text-white"
                >
                  Urgente
                </span>
              </td>
              <td class="px-4 py-2.5 text-gray-700">{{ item.hp_origem }}</td>
              <td class="px-4 py-2.5 text-gray-700">
                {{ item.prontuario ? `Pront. ${item.prontuario}` : item.origem }}
              </td>
              <td class="px-4 py-2.5 text-gray-600">{{ formatarMomento(item.recebido_em) }}</td>
              <td class="px-4 py-2.5 text-right">
                <button
                  type="button"
                  class="px-3 py-1.5 rounded bg-paper-primary text-xs font-bold text-white hover:bg-paper-primary-hover"
                  @click="confirmarChegada(String(item.exame_id))"
                >
                  Confirmar chegada
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Card principal: Fila da IHQ -->
    <section class="bg-white shadow-paper rounded-lg overflow-hidden">
      <div class="px-5 py-4 border-b border-gray-200 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-base font-bold text-gray-900">Fila da IHQ</h2>
          <p class="text-xs text-gray-500">Exames IH em rotina técnica; urgentes no topo</p>
        </div>
        <div class="w-full sm:w-72">
          <input
            v-model="filtro"
            type="search"
            class="form-control text-sm"
            placeholder="Filtrar por nº ou paciente"
            aria-label="Filtrar por nº ou paciente"
            @keyup.enter="handleBipar(filtro)"
          >
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-gray-200 text-sm">
          <thead class="bg-gray-50">
            <tr class="text-left text-[11px] font-bold uppercase tracking-wider text-gray-500">
              <th class="px-4 py-3">Nº IHQ</th>
              <th class="px-4 py-3">Status</th>
              <th class="px-4 py-3">Vínculo</th>
              <th class="px-4 py-3">Painel</th>
              <th class="px-4 py-3">Situação</th>
              <th class="px-4 py-3">Chegou</th>
              <th class="px-4 py-3 text-right">Ação</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100">
            <tr v-if="filaFiltrada.length === 0">
              <td colspan="7" class="px-4 py-8 text-center text-gray-500">
                Nenhum exame IHQ encontrado na fila.
              </td>
            </tr>
            <tr
              v-for="item in filaFiltrada"
              :key="item.exame_id"
              :class="item.urgente ? 'bg-red-50/70 hover:bg-red-50' : 'hover:bg-gray-50'"
            >
              <td class="px-4 py-3 font-bold text-gray-900 whitespace-nowrap">
                {{ item.numero_interno }}
              </td>
              <td class="px-4 py-3 whitespace-nowrap">
                <div class="flex flex-wrap items-center gap-1">
                  <span
                    v-if="item.urgente"
                    class="px-2.5 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white"
                  >
                    Urgente
                  </span>
                  <span
                    v-if="item.externo"
                    class="px-2.5 py-0.5 rounded-full bg-gray-100 text-xs font-semibold text-gray-700"
                  >
                    Externo
                  </span>
                  <span
                    v-if="item.pedido_posterior"
                    class="px-2.5 py-0.5 rounded-full bg-amber-100 text-xs font-semibold text-amber-800"
                  >
                    Pedido posterior
                  </span>
                  <span
                    v-if="!item.urgente && !item.externo && !item.pedido_posterior"
                    class="text-gray-400"
                  >
                    —
                  </span>
                </div>
              </td>
              <td class="px-4 py-3 text-gray-700">
                <div>{{ item.hp_origem }}</div>
                <div v-if="item.envio_rede" class="text-xs text-gray-500">Rede: {{ item.envio_rede }}</div>
              </td>
              <td class="px-4 py-3 text-gray-700 max-w-xs">
                <span v-if="item.anticorpos_nomes?.length">
                  {{ item.anticorpos_nomes.join(', ') }}
                </span>
                <span v-else class="text-gray-500">
                  {{ item.qtde_blocos }} bloco(s) · {{ item.qtde_anticorpos }} anticorpo(s)
                </span>
              </td>
              <td class="px-4 py-3 text-gray-700 whitespace-nowrap">
                <div>{{ ROTULOS_SITUACAO[item.situacao] ?? item.situacao }}</div>
                <div v-if="item.rodada_numero > 1" class="text-xs text-gray-500">
                  {{ item.rodada_numero }}ª rodada
                </div>
              </td>
              <td class="px-4 py-3 text-gray-600 whitespace-nowrap">
                {{ formatarMomento(item.chegou_em) }}
              </td>
              <td class="px-4 py-3 text-right whitespace-nowrap">
                <button
                  type="button"
                  class="px-3.5 py-1.5 rounded bg-paper-primary text-xs font-bold text-white hover:bg-paper-primary-hover"
                  @click="abrirCaso(String(item.exame_id))"
                >
                  Abrir
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { BellIcon } from '@heroicons/vue/24/outline';
import { useToast } from 'vue-toastification';
import {
  ihqService,
  type AbaSetor,
  type IhqAReceber,
  type IhqNaFila,
} from '../services/ihqService';
import { formatarMomento, mensagemDeErro } from '../stores/recebimento';

const ROTULOS_SITUACAO: Record<string, string> = {
  A_FAZER: 'A fazer',
  EM_ANDAMENTO: 'Em andamento',
  LAMINAS_PRONTAS: 'Lâminas prontas',
};

const router = useRouter();
const toast = useToast();

const abas = ref<AbaSetor[]>([]);
const aReceber = ref<IhqAReceber[]>([]);
const fila = ref<IhqNaFila[]>([]);
const filtro = ref('');
const mostrarAReceber = ref(false);
const erro = ref<string | null>(null);

const filaFiltrada = computed(() => {
  const termo = filtro.value.trim().toLowerCase();
  if (!termo) return fila.value;
  return fila.value.filter(
    (item) =>
      item.numero_interno.toLowerCase().includes(termo) ||
      item.hp_origem.toLowerCase().includes(termo) ||
      (item.prontuario ?? '').toLowerCase().includes(termo) ||
      (item.anticorpos_nomes ?? []).some((a) => a.toLowerCase().includes(termo)),
  );
});

async function carregar() {
  erro.value = null;
  try {
    const dados = await ihqService.listarFila();
    abas.value = dados.abas;
    aReceber.value = dados.a_receber;
    fila.value = dados.fila;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar a fila da IHQ.');
  }
}

async function confirmarChegada(id: string) {
  try {
    await ihqService.confirmarChegada(id);
    toast.success('Chegada confirmada na fila da IHQ.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível confirmar chegada na IHQ.'));
  }
}

async function handleBipar(codigo: string) {
  const termo = codigo.trim().toLowerCase();
  if (!termo) return;
  const itemReceber = aReceber.value.find(
    (i) => i.numero_interno.toLowerCase() === termo || i.codigo_solicitacao.toLowerCase() === termo,
  );
  if (itemReceber) {
    await confirmarChegada(String(itemReceber.exame_id));
    return;
  }
  const itemFila = fila.value.find(
    (i) => i.numero_interno.toLowerCase() === termo || i.codigo_solicitacao.toLowerCase() === termo,
  );
  if (itemFila) {
    abrirCaso(String(itemFila.exame_id));
    return;
  }
  toast.warning(`Código "${codigo}" não encontrado na fila da IHQ.`);
}

function abrirCaso(id: string) {
  router.push(`/filas/ihq/${id}`);
}

onMounted(carregar);
</script>
