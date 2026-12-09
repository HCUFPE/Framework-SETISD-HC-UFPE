<template>
  <teleport to="body">
    <div class="area-impressao" data-testid="area-impressao">
      <slot></slot>
    </div>
  </teleport>
</template>

<script setup lang="ts">
/**
 * Conteúdo que só aparece no papel: na impressão, o resto da página é escondido (ver index.css).
 * Fica direto no <body> para a regra de impressão alcançá-lo.
 */
</script>
