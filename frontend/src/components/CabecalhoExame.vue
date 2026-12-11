<template>
  <div class="space-y-2">
    <router-link
      v-if="voltarPara"
      :to="voltarPara"
      class="inline-block text-sm font-bold text-paper-primary-hover hover:underline"
    >
      ← {{ voltarTexto || 'Voltar para a fila' }}
    </router-link>

    <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-3" :data-testid="headerTestId">
      <!-- Linha 1: Nº interno + resumo inline à esquerda | Badge de responsável/plantão + ações à direita -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="min-w-0 flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
          <h2 class="text-xl sm:text-2xl font-extrabold text-gray-900 tracking-tight">
            {{ numeroInterno }}
          </h2>
          <span v-if="resumoInline" class="text-sm text-gray-600">
            {{ resumoInline }}
          </span>
          <div v-if="$slots.metadados" class="text-sm text-gray-600 flex flex-wrap items-center gap-x-2">
            <slot name="metadados" />
          </div>
          <span
            v-if="urgente"
            class="px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white"
          >
            Urgente
          </span>
          <span
            v-if="externo"
            class="px-2 py-0.5 rounded-full bg-gray-100 border border-gray-200 text-xs font-semibold text-gray-700"
          >
            Externo{{ rotuloCaminhoExterno }}
          </span>
          <span
            v-if="situacaoBadge"
            class="px-2.5 py-0.5 rounded-full text-xs font-bold"
            :class="classeBadge(situacaoBadge.cor)"
          >
            {{ situacaoBadge.texto }}
          </span>
        </div>

        <div class="flex flex-wrap items-center gap-2 shrink-0">
          <span
            v-if="statusPillTexto"
            class="inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-semibold"
            :class="
              bloqueadoPorOutro
                ? 'bg-amber-50 border border-amber-200 text-amber-900'
                : 'bg-green-50 border border-green-200 text-green-800'
            "
          >
            <LockClosedIcon v-if="bloqueadoPorOutro" class="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <LockOpenIcon v-else class="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {{ statusPillTexto }}
          </span>
          <span
            v-else-if="responsavelEdicao"
            class="inline-flex items-center gap-1.5 px-3 py-1 rounded-md text-xs font-semibold"
            :class="
              bloqueadoPorOutro
                ? 'bg-amber-50 border border-amber-200 text-amber-900'
                : 'bg-green-50 border border-green-200 text-green-800'
            "
          >
            <LockClosedIcon v-if="bloqueadoPorOutro" class="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <LockOpenIcon v-else class="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Em edição por {{ responsavelEdicao }}
          </span>
          <slot name="acoes" />
        </div>
      </div>

      <!-- Linha 2: Pílulas horizontais das etapas (sem setas) -->
      <ol
        class="flex flex-wrap items-center gap-2 text-xs"
        :aria-label="etapasAriaLabel || 'Etapas do exame'"
        :data-testid="etapasTestId"
      >
        <li v-for="etapa in etapasNormalizadas" :key="etapa.etapa">
          <span
            class="inline-block px-3 py-1 rounded-full font-semibold whitespace-nowrap"
            :class="
              etapa.feita
                ? 'bg-green-100 text-green-800'
                : etapa.atual
                  ? 'bg-paper-primary text-white font-bold'
                  : 'bg-gray-100 text-gray-500'
            "
            :aria-current="etapa.atual ? 'step' : undefined"
          >
            {{ etapa.rotulo }}{{ etapa.feita ? ' ✓' : '' }}
          </span>
        </li>
      </ol>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { LockClosedIcon, LockOpenIcon } from '@heroicons/vue/24/outline';

export interface EtapaDoCabecalho {
  etapa: string;
  rotulo: string;
  feita?: boolean;
  atual?: boolean;
}

const props = withDefaults(
  defineProps<{
    numeroInterno: string;
    tipo?: string;
    subtituloTipo?: string;
    resumoInline?: string;
    statusPillTexto?: string;
    urgente?: boolean;
    externo?: boolean;
    caminhoExterno?: string | null;
    etapas: EtapaDoCabecalho[];
    voltarPara?: string;
    voltarTexto?: string;
    situacaoBadge?: { texto: string; cor?: 'green' | 'amber' | 'red' | 'blue' | 'gray' } | null;
    responsavelEdicao?: string | null;
    bloqueadoPorOutro?: boolean;
    etapasAriaLabel?: string;
    headerTestId?: string;
    etapasTestId?: string;
  }>(),
  {
    tipo: '',
    subtituloTipo: '',
    resumoInline: '',
    statusPillTexto: '',
    urgente: false,
    externo: false,
    caminhoExterno: null,
    voltarPara: '',
    voltarTexto: '',
    situacaoBadge: null,
    responsavelEdicao: null,
    bloqueadoPorOutro: false,
    etapasAriaLabel: 'Etapas do exame',
    headerTestId: 'cabecalho-exame',
    etapasTestId: 'etapas-exame',
  },
);

const etapasNormalizadas = computed(() => {
  const jaTemAtual = props.etapas.some((e) => e.atual);
  const indiceProxima = props.etapas.findIndex((e) => !e.feita);
  return props.etapas.map((etapa, idx) => ({
    ...etapa,
    atual: jaTemAtual ? Boolean(etapa.atual) : !etapa.feita && idx === indiceProxima,
  }));
});

const rotuloCaminhoExterno = computed(() => {
  if (props.caminhoExterno === 'REVISAO') return ' · Revisão';
  if (props.caminhoExterno === 'IHQ_EXTERNA') return ' · IHQ externa';
  return '';
});

function classeBadge(cor?: string) {
  switch (cor) {
    case 'green':
      return 'bg-green-100 text-green-800';
    case 'amber':
      return 'bg-amber-100 text-amber-900';
    case 'red':
      return 'bg-red-100 text-red-800';
    case 'blue':
      return 'bg-blue-100 text-blue-800';
    default:
      return 'bg-gray-100 text-gray-700';
  }
}
</script>
