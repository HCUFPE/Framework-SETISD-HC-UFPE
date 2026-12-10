<template>
  <div class="space-y-6">
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
      <div>
        <div class="flex items-center gap-2.5 flex-wrap">
          <router-link to="/filas/citopatologia" class="text-sm text-gray-500 hover:text-gray-800">← Voltar para Fila</router-link>
          <span class="text-gray-300">|</span>
          <h2 class="text-xl font-bold text-gray-900">{{ caso.numeroInterno }}</h2>
          <span class="px-2.5 py-0.5 text-xs font-semibold rounded bg-slate-100 text-slate-700">CV</span>
        </div>
        <p class="text-sm text-gray-600 mt-1">Paciente: <strong>{{ caso.paciente }}</strong> · Prontuário: <strong>{{ caso.prontuario }}</strong></p>
      </div>
      <span class="px-3 py-1 text-sm font-semibold rounded bg-emerald-50 text-emerald-800">{{ caso.status }}</span>
    </div>

    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm">
      <h3 class="text-base font-semibold text-gray-900 mb-1">Triagem</h3>
      <p class="text-sm text-gray-600">{{ caso.detalhe }}</p>
      <div class="mt-4 flex gap-2">
        <button @click="triagemFeita = true" type="button" class="px-4 py-2 text-sm font-semibold rounded-md bg-emerald-600 text-white hover:bg-emerald-700">Triagem feita</button>
        <button @click="router.push('/filas/citopatologia')" type="button" class="px-4 py-2 text-sm rounded border border-gray-300 bg-white">Voltar</button>
      </div>
      <p v-if="triagemFeita" class="mt-3 text-sm text-emerald-700 font-medium">✓ Triagem registrada para {{ caso.numeroInterno }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
const route = useRoute();
const router = useRouter();
const casoId = String(route.params.id);
const triagemFeita = ref(false);

const mocks: Record<string, any> = {
  '1': { id: '1', numeroInterno: 'CV-0512/26', paciente: 'Joana P. Leite', prontuario: 'P-88501', detalhe: 'Lâmina citológica - coloração e triagem', status: 'Em triagem' },
  '2': { id: '2', numeroInterno: 'CV-0508/26', paciente: 'Maria A. Souza', prontuario: 'P-88490', detalhe: 'Papanicolaou - triagem', status: 'Em triagem' },
  '3': { id: '3', numeroInterno: 'CV-0501/26', paciente: 'Fernanda L. Costa', prontuario: 'P-88410', detalhe: 'Punção - coloração', status: 'Em triagem' },
};
const caso = ref({ id: casoId, numeroInterno: '...', paciente: '', prontuario: '', detalhe: '', status: '' });
onMounted(() => { caso.value = mocks[casoId] || mocks['1']; });
</script>