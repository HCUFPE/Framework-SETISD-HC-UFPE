<template>
  <AreaDeImpressao v-if="ativo">
    <div class="pagina-impressa p-6 space-y-5 text-sm text-gray-900">
      <header class="border-b-2 border-gray-900 pb-3 flex items-start justify-between gap-4">
        <div>
          <p class="text-xs font-bold uppercase tracking-wider text-gray-600">
            Hospital das Clínicas da UFPE · EBSERH
          </p>
          <h1 class="text-lg font-extrabold">Serviço de Anatomia Patológica (SAP)</h1>
          <p class="text-xs text-gray-700">{{ tituloLaudo }}</p>
        </div>
        <div class="text-right">
          <p class="text-xs text-gray-600">Nº interno</p>
          <p class="text-xl font-extrabold">{{ numeroInterno }}</p>
        </div>
      </header>

      <section class="grid grid-cols-2 gap-x-6 gap-y-2 border-b border-gray-300 pb-3">
        <p><span class="text-gray-600">Paciente:</span> <strong>{{ nomePaciente || '—' }}</strong></p>
        <p><span class="text-gray-600">Prontuário:</span> <strong>{{ prontuario || '—' }}</strong></p>
        <p><span class="text-gray-600">Solicitação AGHU:</span> <strong>{{ codigoSolicitacao }}</strong></p>
        <p><span class="text-gray-600">Origem / Clínica:</span> <strong>{{ origemClinica || '—' }}</strong></p>
        <p v-if="hpOrigem"><span class="text-gray-600">HP de origem:</span> <strong>{{ hpOrigem }}</strong></p>
        <p v-if="tipoExame"><span class="text-gray-600">Tipo:</span> <strong>{{ tipoExame }}</strong></p>
      </section>

      <section v-if="amostras && amostras.length" class="space-y-1">
        <h2 class="text-xs font-bold uppercase tracking-wider text-gray-600">Amostras / Material</h2>
        <ul class="list-disc pl-5 space-y-0.5">
          <li v-for="amostra in amostras" :key="amostra.numero">
            <strong>Amostra {{ amostra.numero }}:</strong> {{ amostra.descricao }}
          </li>
        </ul>
      </section>

      <section v-if="anticorpos && anticorpos.length" class="space-y-1">
        <h2 class="text-xs font-bold uppercase tracking-wider text-gray-600">Painel de Anticorpos (IHQ)</h2>
        <table class="w-full border-collapse border border-gray-300 text-xs">
          <thead>
            <tr class="bg-gray-100">
              <th class="border border-gray-300 px-2 py-1 text-left">Anticorpo</th>
              <th class="border border-gray-300 px-2 py-1 text-left">Resultado</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(ant, i) in anticorpos" :key="i">
              <td class="border border-gray-300 px-2 py-1 font-semibold">{{ ant.nome }}</td>
              <td class="border border-gray-300 px-2 py-1">{{ ant.resultado || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="space-y-2">
        <h2 class="text-xs font-bold uppercase tracking-wider text-gray-600">Laudo</h2>
        <pre class="whitespace-pre-wrap font-sans leading-relaxed text-sm border border-gray-300 rounded p-3">{{ textoLaudo }}</pre>
      </section>

      <footer class="pt-6 border-t border-gray-300 grid grid-cols-2 gap-6 text-xs">
        <div>
          <p class="text-gray-600">Patologista responsável</p>
          <p class="font-bold mt-1">{{ patologista || '—' }}</p>
        </div>
        <div>
          <p class="text-gray-600">Residente</p>
          <p class="font-bold mt-1">{{ residente || '—' }}</p>
        </div>
      </footer>
    </div>
  </AreaDeImpressao>
</template>

<script setup lang="ts">
import AreaDeImpressao from './recebimento/AreaDeImpressao.vue';

defineProps<{
  ativo: boolean;
  tituloLaudo: string;
  numeroInterno: string;
  codigoSolicitacao: string;
  nomePaciente?: string | null;
  prontuario?: string | null;
  origemClinica?: string | null;
  hpOrigem?: string | null;
  tipoExame?: string | null;
  amostras?: Array<{ numero: number; descricao: string }>;
  anticorpos?: Array<{ nome: string; resultado: string | null }>;
  textoLaudo: string;
  patologista?: string | null;
  residente?: string | null;
}>();
</script>
