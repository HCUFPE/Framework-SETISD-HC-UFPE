<template>
  <div class="space-y-4">
    <div v-if="abas.length" class="flex flex-wrap items-center gap-2">
      <button
        v-for="aba in abas"
        :key="aba.key"
        type="button"
        :class="[
          'px-3.5 py-1.5 rounded-full text-[13px] font-medium transition border shadow-sm',
          aba.key === 'congelacao'
            ? 'bg-[#0b5c6b] text-white border-[#0b5c6b]'
            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50',
        ]"
        @click="router.push(aba.route)"
      >
        {{ aba.label }} · {{ aba.count }}
      </button>
    </div>

    <section class="flex flex-wrap items-center justify-between gap-3 px-5 py-4 bg-white shadow-paper rounded-lg">
      <div>
        <h2 class="text-lg font-bold text-gray-800">CO aguardando a congelação</h2>
        <p class="text-sm text-gray-600">
          Fila própria, separada da Microscopia. Todo CO é urgente; o recebido há mais tempo vem primeiro.
        </p>
      </div>
      <button
        type="button"
        class="px-4 py-2 rounded border border-paper-primary bg-white text-sm font-bold text-paper-primary-hover hover:bg-cyan-50"
        :disabled="carregando"
        @click="carregar"
      >
        Atualizar
      </button>
    </section>

    <section class="bg-white shadow-paper rounded-lg overflow-x-auto" data-testid="fila-congelacao">
      <p v-if="carregando && !fila.length" class="px-4 py-6 text-center text-gray-500">Carregando a fila...</p>
      <p v-else-if="erro" class="px-4 py-6 text-center text-red-700">{{ erro }}</p>
      <p v-else-if="!fila.length" class="px-4 py-6 text-center text-gray-600">Nenhuma congelação na fila.</p>
      <table v-else class="w-full text-sm">
        <thead>
          <tr class="text-xs font-bold tracking-wider text-left text-gray-500 uppercase border-b border-gray-200 bg-gray-50">
            <th class="px-4 py-2">Nº interno</th>
            <th class="px-4 py-2">Solicitação AGHU</th>
            <th class="px-4 py-2">Registro</th>
            <th class="px-4 py-2">Recebido</th>
            <th class="px-4 py-2">Residente</th>
            <th class="px-4 py-2">Patologista</th>
            <th class="px-4 py-2">Etapa</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          <tr
            v-for="item in fila"
            :key="item.exame_id"
            class="cursor-pointer hover:bg-cyan-50"
            tabindex="0"
            data-testid="linha-congelacao"
            @click="abrir(item.exame_id)"
            @keydown.enter="abrir(item.exame_id)"
          >
            <td class="px-4 py-2 whitespace-nowrap">
              <span class="font-bold text-gray-900">{{ item.numero_interno }}</span>
              <span class="ml-2 px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white whitespace-nowrap">Urgente</span>
            </td>
            <td class="px-4 py-2">{{ item.codigo_solicitacao }}</td>
            <td class="px-4 py-2">{{ item.prontuario ?? '—' }}</td>
            <td class="px-4 py-2 whitespace-nowrap">{{ formatarMomento(item.recebido_em) }} · {{ item.recebido_por }}</td>
            <td class="px-4 py-2">{{ item.residente_id ?? '—' }}</td>
            <td class="px-4 py-2">{{ item.patologista_id ?? '—' }}</td>
            <td class="px-4 py-2 whitespace-nowrap">{{ etapaAtual(item) }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { listarFilaDaCongelacao, type Congelacao } from '../stores/congelacao';
import { microscopiaService } from '../services/microscopiaService';
import type { AbaSetor } from '../services/ihqService';
import { formatarMomento, mensagemDeErro } from '../stores/recebimento';

const router = useRouter();
const abas = ref<AbaSetor[]>([]);
const fila = ref<Congelacao[]>([]);
const carregando = ref(false);
const erro = ref<string | null>(null);

/** Primeira etapa ainda não feita (Recepção → Congelação → Laudo → Copiado para o AGHU). */
const etapaAtual = (item: Congelacao) => item.etapas.find((etapa) => !etapa.feita)?.rotulo ?? 'Pronta para concluir';

async function carregar() {
  carregando.value = true;
  erro.value = null;
  try {
    const [lista, filaMicro] = await Promise.all([
      listarFilaDaCongelacao(),
      microscopiaService.listarFila().catch(() => null),
    ]);
    fila.value = lista;
    if (filaMicro?.abas) abas.value = filaMicro.abas;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar a fila da Congelação.');
  } finally {
    carregando.value = false;
  }
}

const abrir = (exameId: number) => router.push(`/filas/congelacao/${exameId}`);

onMounted(carregar);
</script>
