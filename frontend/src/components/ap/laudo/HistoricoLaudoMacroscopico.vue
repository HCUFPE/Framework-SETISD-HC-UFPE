<template>
  <section aria-label="Versões do laudo macroscópico">
    <h4 class="text-sm font-bold text-gray-700">Versões do laudo ({{ versoes.length }})</h4>
    <ol class="mt-2 space-y-2">
      <li v-for="item in ordenadas" :key="item.id" class="rounded-md border border-gray-200 p-3">
        <div class="flex flex-wrap items-center gap-2 text-sm">
          <span class="font-bold text-gray-800">Versão {{ item.versao }}</span>
          <Badge :variant="item.status === 'CONCLUIDO' ? 'success' : 'default'" size="sm">
            {{ item.status === 'CONCLUIDO' ? 'Vigente' : 'Substituída' }}
          </Badge>
          <span class="text-gray-500">{{ item.autor.nome }} · {{ formatarDataHora(item.registradoEm) }}</span>
          <button v-if="anterior(item)" type="button" class="focus-ring ml-auto text-sm font-bold text-paper-primary-strong underline"
                  :aria-expanded="aberta === item.id" @click="aberta = aberta === item.id ? null : item.id">
            {{ aberta === item.id ? 'Ocultar diferenças' : 'Ver diferenças' }}
          </button>
        </div>
        <p v-if="item.motivoCorrecao" class="mt-1 text-sm text-gray-700"><strong>Motivo:</strong> {{ item.motivoCorrecao }}</p>
        <div v-if="aberta === item.id && anterior(item)" class="mt-2 rounded-md border border-gray-200 bg-gray-50 p-2 font-mono text-xs">
          <p class="mb-1 font-sans text-gray-500">Em relação à versão {{ anterior(item)!.versao }}:</p>
          <p v-for="(linha, indice) in diffLinhas(anterior(item)!.texto, item.texto)" :key="indice"
             :class="CLASSES[linha.tipo]" class="whitespace-pre-wrap px-1">
            <span aria-hidden="true">{{ SINAIS[linha.tipo] }}</span>
            <span class="sr-only">{{ ROTULOS[linha.tipo] }}</span>{{ linha.texto || ' ' }}
          </p>
        </div>
      </li>
    </ol>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import Badge from '../../Badge.vue';
import { diffLinhas, type LinhaDiff } from '../../../helpers/diffLinhas';
import { formatarDataHora } from '../../../helpers/formato';
import type { LaudoMacroscopicoVersao } from '../../../types/ap';

/** Histórico imutável das versões, da vigente para a 1, com a diferença em relação à anterior. */
const props = defineProps<{ versoes: LaudoMacroscopicoVersao[] }>();

const aberta = ref<number | null>(null);
const ordenadas = computed(() => [...props.versoes].sort((a, b) => b.versao - a.versao));
const anterior = (item: LaudoMacroscopicoVersao) => props.versoes.find((v) => v.id === item.versaoAnteriorId);

const CLASSES: Record<LinhaDiff['tipo'], string> = {
  igual: 'text-gray-700',
  removida: 'bg-paper-danger-soft text-paper-danger-strong line-through',
  adicionada: 'bg-paper-success-soft text-paper-success-strong',
};
const SINAIS: Record<LinhaDiff['tipo'], string> = { igual: '  ', removida: '− ', adicionada: '+ ' };
const ROTULOS: Record<LinhaDiff['tipo'], string> = { igual: '', removida: 'Removido: ', adicionada: 'Incluído: ' };
</script>
