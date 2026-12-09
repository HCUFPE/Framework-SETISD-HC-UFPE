<script setup lang="ts">
import { computed, ref } from 'vue';
import { useRouter } from 'vue-router';
import type { FilaCasoItem, ItemAReceber, SetorAba, SetorKey } from '@/types/patlog';

interface Props {
  setorAtual: SetorKey;
  tituloFila: string;
  subtituloFila?: string;
  colunaEspecificaLabel: string;
  abasSetores: SetorAba[];
  itensAReceber: ItemAReceber[];
  textoAReceber: string;
  casos: FilaCasoItem[];
}

const props = withDefaults(defineProps<Props>(), {
  subtituloFila: 'Urgentes no topo; em cada grupo, por ordem de chegada.',
});

const emit = defineEmits<{
  (e: 'abrir-caso', caso: FilaCasoItem): void;
  (e: 'confirmar-chegada', item: ItemAReceber): void;
  (e: 'confirmar-todas-chegadas'): void;
}>();

const router = useRouter();
const filtro = ref('');
const mostrarAReceber = ref(false);
const codigoBipado = ref('');

const casosFiltrados = computed(() => {
  const termo = filtro.value.trim().toLowerCase();
  const lista = termo
    ? props.casos.filter(
        (c) =>
          c.numeroInterno.toLowerCase().includes(termo) ||
          c.paciente.toLowerCase().includes(termo)
      )
    : [...props.casos];

  return lista.sort((a, b) => Number(b.urgente) - Number(a.urgente));
});

function navegarSetor(aba: SetorAba) {
  router.push(aba.route);
}

function biparCodigo() {
  const code = codigoBipado.value.trim().toLowerCase();
  if (!code) return;
  const encontrado = props.itensAReceber.find(
    (i) => i.numeroInterno.toLowerCase() === code
  );
  if (encontrado) {
    emit('confirmar-chegada', encontrado);
    codigoBipado.value = '';
  }
}

function badgeClass(cor?: 'red' | 'blue' | 'green' | 'gray') {
  switch (cor) {
    case 'red':
      return 'bg-red-600 text-white';
    case 'blue':
      return 'bg-blue-100 text-blue-800 border border-blue-200';
    case 'green':
      return 'bg-emerald-100 text-emerald-800 border border-emerald-200';
    default:
      return 'bg-slate-100 text-slate-700';
  }
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center gap-2">
      <button
        v-for="aba in abasSetores"
        :key="aba.key"
        type="button"
        @click="navegarSetor(aba)"
        :class="[
          'px-4 py-1.5 rounded-full text-xs font-medium transition border',
          aba.key === setorAtual
            ? 'bg-[#0b5c6b] text-white border-[#0b5c6b] shadow-sm'
            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50',
        ]"
      >
        {{ aba.label }} · {{ aba.count }}
      </button>
    </div>

    <div
      v-if="itensAReceber.length > 0"
      class="rounded-lg bg-[#f9b612] text-slate-900 shadow-sm overflow-hidden"
    >
      <div
        class="flex items-center justify-between px-4 py-2.5 cursor-pointer"
        @click="mostrarAReceber = !mostrarAReceber"
      >
        <div class="flex items-center gap-2 text-sm font-semibold">
          <span>🔔</span>
          <span>{{ textoAReceber }}</span>
        </div>
        <button type="button" class="text-xs font-semibold hover:underline">
          Ver lista e confirmar chegada {{ mostrarAReceber ? '▴' : '▾' }}
        </button>
      </div>

      <div
        v-if="mostrarAReceber"
        class="bg-amber-50 border-t border-amber-300 px-4 py-3 space-y-3"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <input
              v-model="codigoBipado"
              @keyup.enter="biparCodigo"
              type="text"
              placeholder="Bipar ou digitar nº interno (ex: HP-0412/26)"
              class="px-3 py-1.5 text-xs bg-white border border-amber-300 rounded-md w-72 focus:outline-none focus:ring-2 focus:ring-[#0b5c6b]"
            />
            <button
              type="button"
              @click="biparCodigo"
              class="px-3 py-1.5 text-xs font-medium bg-[#0b5c6b] text-white rounded-md hover:bg-[#094a56]"
            >
              Confirmar bipagem
            </button>
          </div>
          <button
            type="button"
            @click="emit('confirmar-todas-chegadas')"
            class="text-xs font-semibold text-[#0b5c6b] hover:underline"
          >
            Confirmar chegada de todos ({{ itensAReceber.length }})
          </button>
        </div>

        <div class="divide-y divide-amber-200 bg-white rounded border border-amber-200">
          <div
            v-for="item in itensAReceber"
            :key="item.id"
            class="flex items-center justify-between px-3 py-2 text-xs"
          >
            <div>
              <span class="font-bold text-slate-800">{{ item.numeroInterno }}</span>
              <span class="mx-2 text-slate-400">·</span>
              <span class="text-slate-700">{{ item.paciente }}</span>
              <span class="ml-2 text-slate-500">({{ item.descricaoItens }})</span>
            </div>
            <button
              type="button"
              @click="emit('confirmar-chegada', item)"
              class="px-2.5 py-1 bg-emerald-600 text-white rounded text-xs font-medium hover:bg-emerald-700"
            >
              Confirmar chegada
            </button>
          </div>
        </div>
      </div>
    </div>

    <div class="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-4 p-5 border-b border-slate-100">
        <div>
          <h2 class="text-base font-bold text-slate-800">{{ tituloFila }}</h2>
          <p class="text-xs text-slate-500 mt-0.5">{{ subtituloFila }}</p>
        </div>

        <input
          v-model="filtro"
          type="text"
          placeholder="Filtrar por nº ou paciente"
          class="px-3 py-1.5 text-xs border border-slate-200 rounded-lg w-64 focus:outline-none focus:border-[#0b5c6b]"
        />
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              <th class="py-3 px-4">Nº Interno</th>
              <th class="py-3 px-4">Status</th>
              <th class="py-3 px-4">Paciente</th>
              <th class="py-3 px-4">{{ colunaEspecificaLabel }}</th>
              <th class="py-3 px-4">Chegou</th>
              <th class="py-3 px-4">Responsável</th>
              <th class="py-3 px-4 text-right">Ação</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 text-xs">
            <tr
              v-for="caso in casosFiltrados"
              :key="caso.id"
              :class="[
                'transition',
                caso.urgente ? 'bg-red-50/70 hover:bg-red-50' : 'hover:bg-slate-50/80',
              ]"
            >
              <td class="py-3.5 px-4 font-bold text-slate-800 whitespace-nowrap">
                {{ caso.numeroInterno }}
              </td>

              <td class="py-3.5 px-4">
                <div class="flex flex-col items-start gap-1">
                  <span
                    v-if="caso.urgente"
                    class="px-2 py-0.5 rounded text-[11px] font-semibold bg-red-600 text-white"
                  >
                    Urgente
                  </span>
                  <span
                    v-else-if="caso.statusBadge"
                    :class="['px-2 py-0.5 rounded text-[11px] font-semibold', badgeClass(caso.statusBadge.cor)]"
                  >
                    {{ caso.statusBadge.texto }}
                  </span>
                  <span v-else class="text-slate-400">—</span>

                  <span v-if="caso.substatus" class="text-[11px] text-slate-500">
                    {{ caso.substatus }}
                  </span>
                </div>
              </td>

              <td class="py-3.5 px-4 text-slate-700 font-medium">
                {{ caso.paciente }}
              </td>

              <td class="py-3.5 px-4 text-slate-700">
                <slot name="coluna-especifica" :caso="caso" />
              </td>

              <td class="py-3.5 px-4 whitespace-nowrap">
                <div class="text-slate-700">{{ caso.chegouEm }}</div>
                <div v-if="caso.tempoEspera" class="text-[11px] text-slate-400">
                  {{ caso.tempoEspera }}
                </div>
              </td>

              <td class="py-3.5 px-4">
                <span
                  v-if="caso.responsavelStatus === 'bloqueado'"
                  class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-amber-50 border border-amber-200 text-amber-900 text-[11px] font-medium"
                >
                  🔒 Em edição por {{ caso.responsavelNome }}
                </span>
                <span
                  v-else-if="caso.responsavelStatus === 'voce'"
                  class="font-semibold text-[#0b5c6b]"
                >
                  Você
                </span>
                <span v-else class="text-slate-500">Livre</span>
              </td>

              <td class="py-3.5 px-4 text-right whitespace-nowrap">
                <button
                  v-if="caso.responsavelStatus === 'bloqueado'"
                  type="button"
                  @click="emit('abrir-caso', caso)"
                  class="px-3.5 py-1.5 rounded-md border border-slate-300 bg-white text-slate-700 font-medium hover:bg-slate-50"
                >
                  Ver
                </button>
                <button
                  v-else
                  type="button"
                  @click="emit('abrir-caso', caso)"
                  class="px-3.5 py-1.5 rounded-md bg-[#0b5c6b] text-white font-medium hover:bg-[#094a56]"
                >
                  Abrir
                </button>
              </td>
            </tr>

            <tr v-if="casosFiltrados.length === 0">
              <td colspan="7" class="py-8 text-center text-slate-400 text-xs">
                Nenhum exame encontrado nesta fila.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>