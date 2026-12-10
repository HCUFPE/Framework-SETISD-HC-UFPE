<template>
  <!--
    As etapas dividem a largura disponível numa única linha. Quando não cabem, quebram em linhas
    equilibradas (sem barra de rolagem), e o conector some na última etapa de cada linha.
  -->
  <nav ref="contenedor" aria-label="Etapas do fluxo do caso">
    <ol class="grid items-start gap-y-4" :style="{ gridTemplateColumns: `repeat(${colunas}, minmax(0, 1fr))` }">
      <li
        v-for="(etapa, i) in etapas"
        :key="etapa.codigo"
        :aria-current="etapa.estado === 'atual' || etapa.estado === 'interrompida' ? 'step' : undefined"
        class="relative flex min-w-0 flex-col items-center px-1 text-center"
      >
        <!-- Conector até o centro da etapa seguinte, entre os dois círculos. -->
        <span
          v-if="i < etapas.length - 1 && (i + 1) % colunas !== 0"
          :class="etapa.estado === 'concluida' ? 'bg-paper-success' : 'bg-gray-300'"
          class="absolute left-[calc(50%+1.75rem)] right-[calc(-50%+1.75rem)] top-4 h-0.5 rounded"
          aria-hidden="true"
        ></span>
        <span
          :class="classesCirculo[etapa.estado]"
          class="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 text-sm font-bold"
        >
          <CheckIcon v-if="etapa.estado === 'concluida'" class="h-4 w-4" aria-hidden="true" />
          <XMarkIcon v-else-if="etapa.estado === 'interrompida'" class="h-4 w-4" aria-hidden="true" />
          <span v-else aria-hidden="true">{{ i + 1 }}</span>
        </span>
        <span :class="classesRotulo[etapa.estado]" class="mt-1.5 text-xs leading-tight">{{ ETAPAS[etapa.codigo] }}</span>
        <span v-if="etapa.detalhe" class="mt-0.5 text-[11px] font-semibold leading-tight" :class="classesDetalhe[etapa.estado]">
          {{ etapa.detalhe }}
        </span>
        <span class="sr-only">({{ textoEstado[etapa.estado] }})</span>
      </li>
    </ol>
  </nav>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { CheckIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import { ETAPAS, STATUS_CASO, fluxoDoCaso } from '../../../constants/ap';
import type { CasoAp, EtapaCodigo } from '../../../types/ap';

type Estado = 'concluida' | 'atual' | 'futura' | 'interrompida';

const props = defineProps<{ caso: CasoAp }>();

const classesCirculo: Record<Estado, string> = {
  concluida: 'border-paper-success bg-paper-success text-white',
  atual: 'border-paper-primary bg-paper-primary text-white ring-4 ring-paper-primary-soft',
  futura: 'border-gray-300 bg-white text-gray-400',
  interrompida: 'border-paper-danger bg-paper-danger-soft text-paper-danger-strong',
};
const classesRotulo: Record<Estado, string> = {
  concluida: 'font-semibold text-paper-success-strong',
  atual: 'font-bold text-gray-900',
  futura: 'text-gray-400',
  interrompida: 'font-bold text-paper-danger-strong',
};
const classesDetalhe: Record<Estado, string> = {
  concluida: 'text-paper-success-strong',
  atual: 'text-paper-primary-strong',
  futura: 'text-gray-400',
  interrompida: 'text-paper-danger-strong',
};
const textoEstado: Record<Estado, string> = {
  concluida: 'concluída',
  atual: 'etapa atual',
  futura: 'futura',
  interrompida: 'interrompida',
};

/** Etapas do fluxo do tipo com o estado de cada uma conforme a etapa atual e o status do caso. */
const etapas = computed(() => {
  const caso = props.caso;
  const fluxo = fluxoDoCaso(caso.tipoExame, caso.ihqs.length > 0);
  const atual = caso.etapaAtual === null ? fluxo.length : fluxo.indexOf(caso.etapaAtual);
  const interrompido = caso.status === 'DEVOLVIDO' || caso.status === 'CANCELADO';
  // A ocorrência ativa da etapa (`caso_etapa`) diz se o material já chegou; sem ela, vale o status do caso.
  const ocorrencia = [...(caso.etapas ?? [])].reverse().find((etapa) => etapa.etapa === caso.etapaAtual);
  const aguardando = ocorrencia
    ? ocorrencia.status === 'PENDENTE'
    : caso.status === 'RECEBIDO' || caso.status === 'LAUDO_CONCLUIDO';

  return fluxo.map((codigo: EtapaCodigo, i): { codigo: EtapaCodigo; estado: Estado; detalhe?: string } => {
    if (i < atual) return { codigo, estado: 'concluida' };
    if (i > atual) return { codigo, estado: 'futura' };
    if (interrompido) return { codigo, estado: 'interrompida', detalhe: STATUS_CASO[caso.status].rotulo };
    return { codigo, estado: 'atual', detalhe: aguardando ? 'Aguardando chegada' : 'Em andamento' };
  });
});

/** Largura mínima de cada etapa: cabe “Processamento técnico” em duas linhas e o conector. */
const LARGURA_MINIMA_ETAPA = 96;
const contenedor = ref<HTMLElement | null>(null);
const largura = ref(0);

/** Colunas por linha: todas as etapas se couberem; senão, linhas equilibradas (ex.: 7 → 4 + 3). */
const colunas = computed(() => {
  const total = etapas.value.length;
  if (!largura.value) return total;
  const cabem = Math.max(1, Math.floor(largura.value / LARGURA_MINIMA_ETAPA));
  if (cabem >= total) return total;
  return Math.ceil(total / Math.ceil(total / cabem));
});

let observador: ResizeObserver | null = null;
onMounted(() => {
  const el = contenedor.value;
  if (!el) return;
  largura.value = el.clientWidth;
  if (typeof ResizeObserver !== 'undefined') {
    observador = new ResizeObserver(([entrada]) => {
      largura.value = entrada.contentRect.width;
    });
    observador.observe(el);
  }
});
onBeforeUnmount(() => observador?.disconnect());
</script>
