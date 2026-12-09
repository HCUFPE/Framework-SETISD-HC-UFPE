<template>
  <Card>
    <div class="flex flex-wrap items-center gap-3">
      <h2 class="text-2xl font-bold text-gray-800">{{ caso.numeroInterno }}</h2>
      <Badge v-if="caso.urgente" variant="danger">URGENTE</Badge>
      <Badge :variant="STATUS_CASO[caso.status]?.variante ?? 'info'">{{ STATUS_CASO[caso.status]?.rotulo ?? caso.status }}</Badge>
      <router-link :to="rotaDoCaso(caso.numeroInterno)" class="ml-auto text-sm font-bold text-paper-primary-strong hover:underline">
        Ver detalhe do caso
      </router-link>
    </div>
    <dl class="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-4">
      <div><dt class="form-label">Paciente</dt><dd class="font-bold">{{ caso.solicitacao.nomePaciente }}</dd></div>
      <div><dt class="form-label">Prontuário</dt><dd>{{ caso.solicitacao.prontuario }}</dd></div>
      <div><dt class="form-label">Solicitação AGHU</dt><dd>{{ caso.solicitacao.codigoSolicitacao }} · {{ formatarDataHora(caso.solicitacao.dataSolicitacao) }}</dd></div>
      <div><dt class="form-label">Procedimento</dt><dd>{{ caso.procedimento || 'Não informado' }}</dd></div>
    </dl>
    <p v-if="caso.solicitacao.informacoesClinicas" class="mt-3 rounded-md border border-paper-info/40 bg-paper-info-soft p-3 text-sm">
      <strong>Informações clínicas (AGHU):</strong> {{ caso.solicitacao.informacoesClinicas }}
    </p>
  </Card>
</template>

<script setup lang="ts">
import Badge from '../../Badge.vue';
import Card from '../../Card.vue';
import { STATUS_CASO } from '../../../constants/ap';
import { formatarDataHora } from '../../../helpers/formato';
import { rotaDoCaso } from '../../../helpers/rotas';
import type { BancadaMacroscopia } from '../../../types/ap';

/** Cabeçalho das bancadas setoriais: dados do AGHU, somente leitura. */
defineProps<{ caso: BancadaMacroscopia['caso'] }>();
</script>
