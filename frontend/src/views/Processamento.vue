<script setup lang="ts">
import { computed, ref } from 'vue';
import { useRouter } from 'vue-router';

interface Aba { key: string; label: string; count: number; route: string }
interface ItemReceber { id: string | number; numeroInterno: string; paciente?: string; descricaoItens?: string; descricao?: string; oQueChega?: string; deOnde?: string; enviado?: string; status?: string }
interface ItemFila {
  id: string | number; numeroInterno: string; paciente?: string; urgente?: boolean;
  statusBadge?: { texto: string; cor?: string }; substatus?: string;
  chegouEm?: string; tempoEspera?: string; responsavelStatus?: string; responsavelNome?: string;
  detalhe?: string; processamentoInfo?: string; descricao?: string; proximaEtapa?: string;
  [key: string]: any;
}
interface Props {
  setorAtual?: string; tituloFila: string; subtituloFila?: string;
  placeholderBipagem?: string; colunaDetalheHeader?: string;
  abas?: Aba[]; aReceber?: ItemReceber[]; fila?: ItemFila[];
  colunaEspecificaLabel?: string; abasSetores?: Aba[]; itensAReceber?: ItemReceber[]; textoAReceber?: string; casos?: ItemFila[];
}
const props = withDefaults(defineProps<Props>(), {
  setorAtual: '', subtituloFila: '', placeholderBipagem: 'Leitor de código',
  colunaDetalheHeader: 'Detalhe', abas: () => [], aReceber: () => [], fila: () => [],
  colunaEspecificaLabel: '', abasSetores: () => [], itensAReceber: () => [], textoAReceber: '', casos: () => [],
});
const emit = defineEmits<{
  (e: 'abrir-caso', id: string): void;
  (e: 'confirmar-chegada', id: string): void;
  (e: 'confirmar-todas-chegadas'): void;
  (e: 'bipar', codigo: string): void;
}>();

const abasNorm = computed(() => (props.abas?.length ? props.abas : props.abasSetores ?? []));
const aReceberNorm = computed(() => (props.aReceber?.length ? props.aReceber : props.itensAReceber ?? []));
const filaNorm = computed(() => (props.fila?.length ? props.fila : props.casos ?? []));
const colunaHeader = computed(() => props.colunaDetalheHeader || props.colunaEspecificaLabel || 'Detalhe');
const textoReceber = computed(() => props.textoAReceber || `${aReceberNorm.value.length} a receber`);

const router = useRouter();
const filtro = ref('');
const mostrarAReceber = ref(true);
const codigoBipado = ref('');

const casosFiltrados = computed(() => {
  const termo = filtro.value.trim().toLowerCase();
  const base = filaNorm.value ?? [];
  const lista = termo ? base.filter((c) => c.numeroInterno?.toLowerCase().includes(termo) || (c.paciente ?? '').toLowerCase().includes(termo)) : [...base];
  return lista.sort((a, b) => Number(b.urgente) - Number(a.urgente));
});
function navegarSetor(aba: Aba) { router.push(aba.route); }
function biparCodigo() { const code = codigoBipado.value.trim(); if (!code) return; emit('bipar', code); codigoBipado.value = ''; }
function detalheDo(caso: ItemFila) { return caso.detalhe ?? caso.processamentoInfo ?? caso.proximaEtapa ?? caso.descricao ?? '—'; }
function oQueChegaDo(item: ItemReceber) { return item.oQueChega ?? item.descricaoItens ?? item.descricao ?? '—'; }
function badgeClass(cor?: string) {
  switch (cor) {
    case 'red': return 'bg-red-600 text-white';
    case 'blue': return 'bg-blue-100 text-blue-800 border border-blue-200';
    case 'green': return 'bg-emerald-100 text-emerald-800 border border-emerald-200';
    default: return 'bg-slate-100 text-slate-700';
  }
}
</script>

<template>
  <div class="min-h-screen bg-[#f2f5f7] p-6">
    <div class="max-w-[1080px] mx-auto space-y-5">
      <!-- Abas -->
      <div class="flex flex-wrap items-center gap-2">
        <button v-for="aba in abasNorm" :key="aba.key" type="button" @click="navegarSetor(aba)"
          :class="['px-4 py-1.5 rounded-full text-xs font-medium transition border shadow-sm', aba.key === setorAtual ? 'bg-[#0b5c6b] text-white border-[#0b5c6b]' : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50']">
          {{ aba.label }} · {{ aba.count }}
        </button>
      </div>

      <!-- A receber - igual Figma -->
      <div v-if="aReceberNorm.length > 0" class="rounded-lg bg-[#f9b612] text-slate-900 shadow-sm overflow-hidden">
        <div class="flex items-center justify-between px-4 py-2.5 cursor-pointer" @click="mostrarAReceber = !mostrarAReceber">
          <div class="flex items-center gap-2 text-sm font-semibold"><span>🔔</span><span>{{ textoReceber }}</span></div>
          <button type="button" class="text-xs font-semibold hover:underline">Ver lista e confirmar chegada {{ mostrarAReceber ? '▾' : '▴' }}</button>
        </div>
        <div v-if="mostrarAReceber" class="bg-white border-t border-amber-300 px-4 py-3 space-y-3">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-xs text-slate-500">Bipar etiqueta</span>
            <input v-model="codigoBipado" @keyup.enter="biparCodigo" type="text" :placeholder="placeholderBipagem" class="px-3 py-1.5 text-xs bg-white border border-slate-300 rounded-md w-64 focus:outline-none focus:ring-2 focus:ring-[#0b5c6b]" />
            <button type="button" @click="biparCodigo" class="px-3 py-1.5 text-xs font-medium bg-[#0b5c6b] text-white rounded-md hover:bg-[#094a56]">Confirmar chegada</button>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
              <thead><tr class="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th class="py-2.5 px-3">Nº</th><th class="py-2.5 px-3">Status</th><th class="py-2.5 px-3">O que chega</th><th class="py-2.5 px-3">De onde</th><th class="py-2.5 px-3">Enviado</th><th class="py-2.5 px-3 text-right">Ação</th>
              </tr></thead>
              <tbody class="divide-y divide-slate-100 text-xs">
                <tr v-for="item in aReceberNorm" :key="item.id">
                  <td class="py-3 px-3 font-bold text-slate-800 whitespace-nowrap">{{ item.numeroInterno }}</td>
                  <td class="py-3 px-3 text-slate-400">{{ item.status ?? '—' }}</td>
                  <td class="py-3 px-3 text-slate-700">{{ oQueChegaDo(item) }}</td>
                  <td class="py-3 px-3 text-slate-700">{{ item.deOnde ?? '—' }}</td>
                  <td class="py-3 px-3 text-slate-700 whitespace-nowrap">{{ item.enviado ?? '—' }}</td>
                  <td class="py-3 px-3 text-right"><button type="button" @click="emit('confirmar-chegada', String(item.id))" class="px-3 py-1.5 bg-[#0b5c6b] text-white rounded text-xs font-medium hover:bg-[#094a56]">Confirmar chegada</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Fila principal -->
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div class="flex flex-wrap items-center justify-between gap-4 p-5 border-b border-slate-100">
          <div><h2 class="text-base font-bold text-slate-800">{{ tituloFila }}</h2><p class="text-xs text-slate-500 mt-0.5">{{ subtituloFila }}</p></div>
          <input v-model="filtro" type="text" placeholder="Filtrar por nº ou paciente" class="px-3 py-1.5 text-xs border border-slate-200 rounded-lg w-64 focus:outline-none focus:border-[#0b5c6b]" />
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead><tr class="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <th class="py-3 px-4">Nº Interno</th><th class="py-3 px-4">Status</th><th class="py-3 px-4">Paciente</th><th class="py-3 px-4">{{ colunaHeader }}</th><th class="py-3 px-4">Chegou</th><th class="py-3 px-4">Responsável</th><th class="py-3 px-4 text-right">Ação</th>
            </tr></thead>
            <tbody class="divide-y divide-slate-100 text-xs">
              <tr v-for="caso in casosFiltrados" :key="caso.id" :class="['transition', caso.urgente ? 'bg-red-50/70 hover:bg-red-50' : 'hover:bg-slate-50/80']">
                <td class="py-3.5 px-4 font-bold text-slate-800 whitespace-nowrap">{{ caso.numeroInterno }}</td>
                <td class="py-3.5 px-4"><div class="flex flex-col items-start gap-1">
                  <span v-if="caso.urgente" class="px-2 py-0.5 rounded text-[11px] font-semibold bg-red-600 text-white">Urgente</span>
                  <span v-else-if="caso.statusBadge" :class="['px-2 py-0.5 rounded text-[11px] font-semibold', badgeClass(caso.statusBadge.cor)]">{{ caso.statusBadge.texto }}</span>
                  <span v-else class="text-slate-400">—</span>
                  <span v-if="caso.substatus" class="text-[11px] text-slate-500">{{ caso.substatus }}</span>
                </div></td>
                <td class="py-3.5 px-4 text-slate-700 font-medium">{{ caso.paciente }}</td>
                <td class="py-3.5 px-4 text-slate-700"><slot name="coluna-especifica" :caso="caso">{{ detalheDo(caso) }}</slot></td>
                <td class="py-3.5 px-4 whitespace-nowrap"><div class="text-slate-700">{{ caso.chegouEm }}</div><div v-if="caso.tempoEspera" class="text-[11px] text-slate-400">{{ caso.tempoEspera }}</div></td>
                <td class="py-3.5 px-4">
                  <span v-if="caso.responsavelStatus === 'bloqueado'" class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-amber-50 border border-amber-200 text-amber-900 text-[11px] font-medium">🔒 Em edição por {{ caso.responsavelNome }}</span>
                  <span v-else-if="caso.responsavelStatus === 'voce'" class="font-semibold text-[#0b5c6b]">Você</span>
                  <span v-else class="text-slate-500">Livre</span>
                </td>
                <td class="py-3.5 px-4 text-right whitespace-nowrap">
                  <button v-if="caso.responsavelStatus === 'bloqueado'" type="button" @click="emit('abrir-caso', String(caso.id))" class="px-3.5 py-1.5 rounded-md border border-slate-300 bg-white text-slate-700 font-medium hover:bg-slate-50">Ver</button>
                  <button v-else type="button" @click="emit('abrir-caso', String(caso.id))" class="px-3.5 py-1.5 rounded-md bg-[#0b5c6b] text-white font-medium hover:bg-[#094a56]">Abrir</button>
                </td>
              </tr>
              <tr v-if="casosFiltrados.length === 0"><td colspan="7" class="py-8 text-center text-slate-400 text-xs">Nenhum exame encontrado nesta fila.</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>