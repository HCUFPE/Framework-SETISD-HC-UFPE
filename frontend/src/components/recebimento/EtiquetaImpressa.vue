<template>
  <div class="etiqueta flex items-center gap-3 p-2 border border-dashed border-gray-400 rounded bg-white text-black" data-testid="etiqueta">
    <div class="text-xs leading-tight">
      <CodigoBarras :valor="codigoDaEtiqueta(exame.numero_interno, amostra.numero_amostra)" />
      <p class="text-lg font-extrabold">{{ exame.numero_interno }}</p>
      <p>Amostra {{ amostra.numero_amostra }} de {{ exame.amostras.length }} · {{ descricao }}</p>
      <p>{{ exame.paciente.nome || 'Paciente' }} · Pront. {{ exame.paciente.prontuario || 'sem prontuário' }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import CodigoBarras from './CodigoBarras.vue';
import { codigoDaEtiqueta, type AmostraGravada, type ExameParaImpressao } from '../../stores/recebimento';

const props = defineProps<{ exame: ExameParaImpressao; amostra: AmostraGravada }>();

const descricao = computed(
  () => props.amostra.descricao_material || props.amostra.descricao_informada || props.amostra.sigla_exame,
);
</script>
