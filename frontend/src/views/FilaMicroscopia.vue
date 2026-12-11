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
          aba.key === 'microscopia'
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
              <th class="px-4 py-2.5">Nº Interno</th>
              <th class="px-4 py-2.5">O que chega</th>
              <th class="px-4 py-2.5">De onde</th>
              <th class="px-4 py-2.5">Enviado</th>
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
              <td class="px-4 py-2.5 text-gray-700">{{ item.tipo }} · {{ item.descricao_itens }}</td>
              <td class="px-4 py-2.5 text-gray-600">{{ item.de_onde }}</td>
              <td class="px-4 py-2.5 text-gray-600">{{ formatarMomento(item.enviado_em) }}</td>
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

    <!-- Card principal: Fila da Microscopia -->
    <section class="bg-white shadow-paper rounded-lg overflow-hidden">
      <div class="px-5 py-4 border-b border-gray-200 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-base font-bold text-gray-900">Fila da Microscopia</h2>
          <p class="text-xs text-gray-500">HP, HD, CG, CCV e IHQ prontos para análise e laudo</p>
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
              <th class="px-4 py-3">Nº Interno</th>
              <th class="px-4 py-3">Status</th>
              <th class="px-4 py-3">Paciente</th>
              <th class="px-4 py-3">Situação</th>
              <th class="px-4 py-3">Chegou</th>
              <th class="px-4 py-3">Responsável</th>
              <th class="px-4 py-3 text-right">Ação</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100">
            <tr v-if="filaFiltrada.length === 0">
              <td colspan="7" class="px-4 py-8 text-center text-gray-500">
                Nenhum exame encontrado na fila da Microscopia.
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
              <td class="px-4 py-3">
                <span
                  v-if="statusPill(item)"
                  class="inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold whitespace-nowrap"
                  :class="statusPill(item)!.classe"
                >
                  {{ statusPill(item)!.texto }}
                </span>
                <span v-else class="text-gray-400">—</span>
                <span
                  v-if="item.caminho_externo === 'REVISAO' && item.hp_origem"
                  class="block mt-0.5 text-[11px] text-gray-500"
                >
                  Caso revisado: {{ item.hp_origem }}
                </span>
              </td>
              <td class="px-4 py-3 text-gray-700 whitespace-nowrap">
                {{ item.prontuario ? `Pront. ${item.prontuario}` : item.origem }}
              </td>
              <td class="px-4 py-3 text-gray-700 max-w-xs">
                {{ situacaoDoCaso(item) }}
              </td>
              <td class="px-4 py-3 text-gray-600 whitespace-nowrap">
                {{ formatarMomento(item.chegou_em) }}
              </td>
              <td class="px-4 py-3 text-gray-700 whitespace-nowrap">
                {{ rotuloResponsavel(item) }}
              </td>
              <td class="px-4 py-3 text-right whitespace-nowrap">
                <button
                  v-if="!item.responsavel_usuario && !item.complementos_abertos.length"
                  type="button"
                  class="px-3.5 py-1.5 rounded bg-paper-primary text-xs font-bold text-white hover:bg-paper-primary-hover"
                  @click="assumirEAbrir(item)"
                >
                  Assumir
                </button>
                <button
                  v-else-if="item.responsavel_usuario === usuarioAtual"
                  type="button"
                  class="px-3.5 py-1.5 rounded bg-paper-primary text-xs font-bold text-white hover:bg-paper-primary-hover"
                  @click="abrirCaso(String(item.exame_id))"
                >
                  Abrir
                </button>
                <button
                  v-else
                  type="button"
                  class="px-3.5 py-1.5 rounded border border-gray-300 bg-white text-xs font-semibold text-gray-700 hover:bg-gray-50"
                  @click="abrirCaso(String(item.exame_id))"
                >
                  Ver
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
import type { AbaSetor } from '../services/ihqService';
import {
  microscopiaService,
  type MicroscopiaAReceber,
  type MicroscopiaNaFila,
} from '../services/microscopiaService';
import { useAuthStore } from '../stores/auth';
import { formatarMomento, mensagemDeErro } from '../stores/recebimento';

const ROTULO_LAUDO: Record<string, string> = {
  EM_ELABORACAO: 'Em elaboração',
  PRE_LAUDO: 'Preliminar · aguardando aprovação',
  EM_DISCUSSAO: 'Em discussão',
  APROVADO: 'Laudo aprovado',
};

const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();

const abas = ref<AbaSetor[]>([]);
const aReceber = ref<MicroscopiaAReceber[]>([]);
const fila = ref<MicroscopiaNaFila[]>([]);
const filtro = ref('');
const mostrarAReceber = ref(false);
const erro = ref<string | null>(null);

const usuarioAtual = computed(() => authStore.user?.username ?? null);

const filaFiltrada = computed(() => {
  const termo = filtro.value.trim().toLowerCase();
  if (!termo) return fila.value;
  return fila.value.filter(
    (item) =>
      item.numero_interno.toLowerCase().includes(termo) ||
      (item.prontuario ?? '').toLowerCase().includes(termo) ||
      item.material.toLowerCase().includes(termo) ||
      (item.hp_origem ?? '').toLowerCase().includes(termo),
  );
});

function statusPill(item: MicroscopiaNaFila): { texto: string; classe: string } | null {
  if (item.urgente) {
    return { texto: 'Urgente', classe: 'bg-red-600 text-white font-bold' };
  }
  if (item.complementos_abertos.length) {
    return { texto: 'Aguardando complemento', classe: 'bg-gray-100 text-gray-700' };
  }
  if (item.badge_texto) {
    const mapaCor: Record<string, string> = {
      green: 'bg-green-100 text-green-800',
      blue: 'bg-blue-100 text-blue-800',
      amber: 'bg-amber-100 text-amber-800',
      red: 'bg-red-100 text-red-800',
      gray: 'bg-gray-100 text-gray-700',
    };
    return {
      texto: item.badge_texto,
      classe: mapaCor[item.badge_cor || 'green'] || 'bg-green-100 text-green-800',
    };
  }
  if (item.externo && item.caminho_externo === 'REVISAO') {
    return { texto: 'Revisão externa', classe: 'bg-gray-100 text-gray-700' };
  }
  if (item.tipo === 'IHQ') {
    return { texto: 'IHQ', classe: 'bg-green-100 text-green-800' };
  }
  if (item.tipo === 'CG' || item.tipo === 'CCV') {
    return { texto: 'Citologia', classe: 'bg-gray-100 text-gray-700' };
  }
  return null;
}

function situacaoDoCaso(item: MicroscopiaNaFila): string {
  if (item.substatus) return item.substatus;
  if (item.complementos_abertos.length) {
    return `Complemento em andamento (${item.complementos_abertos.join(', ')})`;
  }
  if (item.laudo_situacao) {
    return ROTULO_LAUDO[item.laudo_situacao] ?? item.laudo_situacao;
  }
  if (item.tipo === 'IHQ') {
    return item.hp_origem ? `IHQ a laudar · vinculada a ${item.hp_origem}` : 'IHQ a laudar';
  }
  if (item.externo && item.caminho_externo === 'REVISAO') {
    return 'Lâminas e blocos de fora · sem macro';
  }
  return item.qtde_laminas
    ? `A laudar · ${item.qtde_laminas} lâmina(s)`
    : `${item.material} · a laudar`;
}

function rotuloResponsavel(item: MicroscopiaNaFila): string {
  if (!item.responsavel_usuario) return 'Sem responsável';
  if (item.responsavel_usuario === usuarioAtual.value) return 'Você';
  return item.responsavel_usuario;
}

async function carregar() {
  erro.value = null;
  try {
    const dados = await microscopiaService.listarFila();
    abas.value = dados.abas;
    aReceber.value = dados.a_receber;
    fila.value = dados.fila;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar a fila da Microscopia.');
  }
}

async function confirmarChegada(id: string) {
  try {
    await microscopiaService.confirmarChegada(id);
    toast.success('Chegada confirmada na Microscopia.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível confirmar chegada na Microscopia.'));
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
  toast.warning(`Código "${codigo}" não encontrado na fila da Microscopia.`);
}

async function assumirEAbrir(item: MicroscopiaNaFila) {
  try {
    await microscopiaService.alterarReservaEdicao(item.exame_id, true);
  } catch {
    // Mesmo se outro assumiu simultaneamente, abre em modo leitura
  }
  abrirCaso(String(item.exame_id));
}

function abrirCaso(id: string) {
  const item = fila.value.find((f) => String(f.exame_id) === id);
  if (item?.tipo === 'IHQ') {
    router.push(`/filas/microscopia/ihq/${id}`);
  } else {
    router.push(`/filas/microscopia/${id}`);
  }
}

onMounted(carregar);
</script>
