<template>
  <Alert v-if="devolvida" variant="warning" title="Parecer devolvido para ajustes">
    <p class="whitespace-pre-line"><strong>Motivo:</strong> {{ devolvida.motivoDevolucao }}</p>
    <p class="mt-1 text-sm">
      Devolvido por {{ devolvida.revisadoPor?.nome ?? 'patologista' }} em {{ formatarDataHora(devolvida.revisadoEm) }}
      (versão {{ devolvida.versao }}).
    </p>
  </Alert>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import Alert from '../../Alert.vue';
import { formatarDataHora } from '../../../helpers/formato';
import type { VersaoParecer } from '../../../types/ap';

/**
 * Mostra a devolução que o residente ainda precisa atender: a versão atual devolvida ou,
 * com a correção em rascunho, a versão devolvida que ela substitui.
 */
const props = defineProps<{ atual: VersaoParecer | null; versoes: VersaoParecer[] }>();

const devolvida = computed<VersaoParecer | null>(() => {
  const atual = props.atual;
  if (!atual) return null;
  if (atual.status === 'DEVOLVIDO') return atual;
  if (atual.status === 'RASCUNHO' && atual.versaoAnteriorId) {
    return props.versoes.find((versao) => versao.id === atual.versaoAnteriorId && versao.status === 'DEVOLVIDO') ?? null;
  }
  return null;
});
</script>
