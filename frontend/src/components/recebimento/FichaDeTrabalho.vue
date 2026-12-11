<template>
  <article class="pagina-impressa p-6 text-sm text-black" data-testid="ficha-impressa">
    <header class="flex items-start justify-between border-b-2 border-black pb-2">
      <div>
        <p class="text-xs font-bold tracking-wider uppercase">HC-UFPE · Anatomia Patológica · PATLOG</p>
        <h1 class="text-xl font-extrabold">Ficha de trabalho · {{ exame.tipo }}</h1>
      </div>
      <div class="text-right">
        <p class="text-2xl font-extrabold">{{ exame.numero_interno }}</p>
        <CodigoBarras :valor="exame.numero_interno" />
        <p v-if="exame.urgente" class="font-extrabold">URGENTE</p>
      </div>
    </header>

    <dl class="grid grid-cols-3 gap-x-6 gap-y-2 mt-4">
      <div><dt class="text-xs">Paciente</dt><dd class="font-bold">{{ exame.paciente.nome || 'Não informado' }}</dd></div>
      <div><dt class="text-xs">Prontuário</dt><dd class="font-bold">{{ exame.paciente.prontuario || 'Sem prontuário' }}</dd></div>
      <div>
        <dt class="text-xs">Nascimento</dt>
        <dd>{{ formatarDia(exame.paciente.data_nascimento) }}<template v-if="exame.paciente.idade !== null"> · {{ exame.paciente.idade }} anos</template></dd>
      </div>
      <div><dt class="text-xs">Solicitação</dt><dd>{{ exame.codigo_solicitacao }}</dd></div>
      <div><dt class="text-xs">Origem</dt><dd>{{ exame.origem }}{{ exame.unidade ? ` · ${exame.unidade}` : '' }}</dd></div>
      <div><dt class="text-xs">Clínica</dt><dd>{{ exame.especialidade || 'Não informada' }}</dd></div>
      <div v-if="exame.quantidade_pecas"><dt class="text-xs">Quantidade de peças</dt><dd>{{ exame.quantidade_pecas }}</dd></div>
      <div v-if="exame.procedimento"><dt class="text-xs">Procedimento</dt><dd>{{ exame.procedimento }}</dd></div>
      <div v-if="exame.numero_exame_origem || exame.referencia_hp">
        <dt class="text-xs">Exame de origem</dt><dd>{{ exame.numero_exame_origem || exame.referencia_hp }}</dd>
      </div>
      <div><dt class="text-xs">Recebido</dt><dd>{{ formatarMomento(exame.recebido_em) }} · {{ exame.recebido_por }}</dd></div>
    </dl>

    <h2 class="mt-4 text-xs font-bold uppercase">Informações clínicas</h2>
    <p class="whitespace-pre-line">{{ exame.informacoes_clinica || 'Não informadas no AGHU' }}</p>

    <h2 class="mt-4 text-xs font-bold uppercase">Amostras</h2>
    <table class="w-full mt-1 border-collapse">
      <thead>
        <tr class="text-left border-b border-black">
          <th class="py-1 pr-2 w-20">Amostra</th>
          <th class="py-1 pr-2 w-24">Sigla</th>
          <th class="py-1">Descrição</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="amostra in exame.amostras" :key="amostra.numero_amostra" class="border-b border-gray-400">
          <td class="py-1 pr-2 font-bold">{{ amostra.numero_amostra }}</td>
          <td class="py-1 pr-2">{{ amostra.sigla_exame }}</td>
          <td class="py-1">{{ amostra.descricao_material || amostra.descricao_informada }}</td>
        </tr>
      </tbody>
    </table>

    <h2 class="mt-6 text-xs font-bold uppercase">Macroscopia</h2>
    <div class="h-40 border border-black"></div>
  </article>
</template>

<script setup lang="ts">
import CodigoBarras from './CodigoBarras.vue';
import { formatarDia, formatarMomento, type ExameParaImpressao } from '../../stores/recebimento';

defineProps<{ exame: ExameParaImpressao }>();
</script>
