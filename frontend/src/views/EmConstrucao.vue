<template>
  <Card>
    <div class="flex flex-col items-center gap-3 py-10 text-center">
      <WrenchScrewdriverIcon class="h-10 w-10 text-paper-primary" aria-hidden="true" />
      <h2 class="text-xl font-bold text-gray-800">{{ titulo }}</h2>
      <p class="max-w-md text-sm text-gray-600">
        Esta tela ainda está em desenvolvimento. O item já está no menu para que o fluxo do PATLOG
        possa ser navegado de ponta a ponta.
      </p>
      <router-link
        to="/recebimento"
        class="mt-2 px-4 py-2 rounded bg-paper-primary hover:bg-paper-primary-hover text-sm font-bold text-white"
      >
        Ir para o Recebimento
      </router-link>
    </div>
  </Card>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useRoute } from 'vue-router';
import { WrenchScrewdriverIcon } from '@heroicons/vue/24/outline';
import Card from '../components/Card.vue';

const route = useRoute();
const titulo = computed(() => String(route.meta.titulo ?? route.name ?? 'Em construção'));
</script>
