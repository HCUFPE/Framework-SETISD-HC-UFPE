<template>
  <article class="pagina-impressa p-6 text-sm" data-testid="termo-impresso">
    <header class="flex items-start justify-between border-b-2 border-black pb-2">
      <div>
        <p class="text-xs font-bold tracking-wider uppercase">HC-UFPE · Anatomia Patológica · PATLOG</p>
        <h1 class="text-xl font-extrabold">Termo de não conformidade</h1>
      </div>
      <p class="text-right text-xs">Nº {{ termo.id }}<br>{{ formatarMomento(termo.registrado_em) }}</p>
    </header>

    <dl class="grid grid-cols-2 gap-x-6 gap-y-2 mt-4">
      <template v-if="termo.codigo_solicitacao">
        <div><dt class="text-xs">Solicitação</dt><dd class="font-bold">{{ termo.codigo_solicitacao }}</dd></div>
        <div><dt class="text-xs">Exames devolvidos</dt><dd class="font-bold">{{ termo.tipos.join(', ') }}</dd></div>
        <div><dt class="text-xs">Paciente</dt><dd class="font-bold">{{ termo.paciente?.nome || 'Não informado' }}</dd></div>
        <div><dt class="text-xs">Prontuário</dt><dd class="font-bold">{{ termo.paciente?.prontuario || 'Sem prontuário' }}</dd></div>
        <div><dt class="text-xs">Origem</dt><dd>{{ termo.origem }}{{ termo.unidade ? ` · ${termo.unidade}` : '' }}</dd></div>
        <div><dt class="text-xs">Clínica</dt><dd>{{ termo.especialidade || 'Não informada' }}</dd></div>
      </template>
      <template v-else>
        <div class="col-span-2"><dt class="text-xs">Material sem solicitação no AGHU</dt><dd class="font-bold whitespace-pre-line">{{ termo.identificacao_material }}</dd></div>
        <div><dt class="text-xs">Tipo de exame</dt><dd>{{ termo.tipo_exame || 'Não identificado' }}</dd></div>
      </template>
      <div class="col-span-2"><dt class="text-xs">Motivo</dt><dd class="font-bold">{{ termo.motivo }}</dd></div>
      <div v-if="termo.detalhamento" class="col-span-2"><dt class="text-xs">Detalhamento</dt><dd class="whitespace-pre-line">{{ termo.detalhamento }}</dd></div>
      <div v-if="termo.numero_cmce"><dt class="text-xs">Nº no CMCE</dt><dd>{{ termo.numero_cmce }}</dd></div>
      <div v-if="termo.medico_solicitante"><dt class="text-xs">Médico solicitante</dt><dd>{{ termo.medico_solicitante }}</dd></div>
      <div><dt class="text-xs">Ação</dt><dd>Devolução do material à origem</dd></div>
      <div><dt class="text-xs">Registrado por</dt><dd>{{ termo.registrado_por }}</dd></div>
    </dl>

    <div class="grid grid-cols-2 gap-10 mt-12">
      <p class="border-t border-black pt-1 text-center text-xs">Recepção da Anatomia Patológica</p>
      <p class="border-t border-black pt-1 text-center text-xs">Recebido pelo setor de origem (nome e data)</p>
    </div>
  </article>
</template>

<script setup lang="ts">
import { formatarMomento, type TermoNaoConformidade } from '../../stores/recebimento';

defineProps<{ termo: TermoNaoConformidade }>();
</script>
