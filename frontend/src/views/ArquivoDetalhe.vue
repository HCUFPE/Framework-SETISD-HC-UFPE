<template>
  <div class="space-y-6">
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
      <div>
        <div class="flex items-center gap-2.5 flex-wrap">
          <router-link to="/filas/arquivo" class="text-sm text-gray-500 hover:text-gray-800">
            ← Voltar para Fila
          </router-link>
          <span class="text-gray-300">|</span>
          <h2 class="text-xl font-bold text-gray-900">{{ caso.numeroInterno }}</h2>
          <span class="px-2.5 py-0.5 text-xs font-semibold rounded bg-slate-100 text-slate-700">{{ caso.tipo }}</span>
        </div>
        <p class="text-sm text-gray-600 mt-1">Paciente: <strong>{{ caso.paciente }}</strong> · Prontuário: <strong>{{ caso.prontuario }}</strong></p>
      </div>
      <span class="px-3 py-1 text-sm font-semibold rounded bg-emerald-50 text-emerald-800">Arquivado</span>
    </div>

    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
      <div><p class="text-xs text-gray-500">Material</p><p class="font-semibold mt-1">{{ caso.detalhe }}</p></div>
      <div><p class="text-xs text-gray-500">Localização</p><p class="font-semibold mt-1">{{ caso.localizacao }}</p></div>
      <div><p class="text-xs text-gray-500">Arquivado em</p><p class="font-semibold mt-1">{{ caso.arquivadoEm }}</p></div>
    </div>

    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm">
      <h3 class="text-base font-semibold text-gray-900 mb-3">Blocos e Lâminas arquivados</h3>
      <p class="text-sm text-gray-600">{{ caso.detalhe }} - conferido e arquivado na localização {{ caso.localizacao }}.</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRoute } from 'vue-router';

const route = useRoute();
const casoId = String(route.params.id);

const mocks: Record<string, any> = {
  '1': { id: '1', numeroInterno: 'HP-0375/26', tipo: 'HP', paciente: 'Paulo R. Mendes', prontuario: 'P-87510', detalhe: 'Blocos + lâminas', localizacao: 'Armário A - Gaveta 12', arquivadoEm: 'Hoje 09:30' },
  '2': { id: '2', numeroInterno: 'HP-0370/26', tipo: 'HP', paciente: 'Ana C. Ferreira', prontuario: 'P-87402', detalhe: 'Blocos', localizacao: 'Armário A - Gaveta 11', arquivadoEm: 'Hoje 10:45' },
  '3': { id: '3', numeroInterno: 'CV-0485/26', tipo: 'CV', paciente: 'Lúcia H. Prado', prontuario: 'P-87311', detalhe: 'Lâminas', localizacao: 'Armário B - Gaveta 03', arquivadoEm: '07/12 16:20' },
  '4': { id: '4', numeroInterno: 'HP-0365/26', tipo: 'HP', paciente: 'Carlos E. Silva', prontuario: 'P-87200', detalhe: 'Blocos + lâminas', localizacao: 'Armário A - Gaveta 10', arquivadoEm: '07/12 11:40' },
};

const caso = ref({ id: casoId, numeroInterno: '...', tipo: 'HP', paciente: '', prontuario: '', detalhe: '', localizacao: '', arquivadoEm: '' });
onMounted(() => {
  caso.value = mocks[casoId] || mocks['1'];
});
</script>