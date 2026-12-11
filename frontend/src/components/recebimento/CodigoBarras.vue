<template>
  <svg
    :viewBox="`0 0 ${larguraTotal} ${altura}`"
    :width="larguraTotal * modulo"
    :height="altura * modulo"
    role="img"
    :aria-label="`Código de barras ${valor}`"
    shape-rendering="crispEdges"
  >
    <rect x="0" y="0" :width="larguraTotal" :height="altura" fill="#ffffff" />
    <rect
      v-for="(barra, indice) in codigo.barras"
      :key="indice"
      :x="barra.x + MARGEM"
      y="0"
      :width="barra.largura"
      :height="altura"
      fill="#000000"
    />
  </svg>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { codificarCode128 } from '../../helpers/code128';

/** Zona de silêncio exigida pelo padrão: 10 módulos de cada lado. */
const MARGEM = 10;

const props = withDefaults(defineProps<{ valor: string; altura?: number; modulo?: number }>(), {
  altura: 36,
  modulo: 1.4,
});

const codigo = computed(() => codificarCode128(props.valor));
const larguraTotal = computed(() => codigo.value.largura + MARGEM * 2);
</script>
