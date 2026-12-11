<template>
  <ol v-if="versoes.length" class="space-y-3">
    <li v-for="versao in ordenadas" :key="versao.id" class="rounded-md border border-gray-200 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span class="font-bold text-gray-800">Versão {{ versao.versao }}</span>
        <Badge :variant="STATUS_PARECER[versao.status].variante" size="sm">{{ STATUS_PARECER[versao.status].rotulo }}</Badge>
        <span class="text-xs text-gray-500">
          {{ versao.autor?.nome ?? 'Autor não informado' }} · {{ formatarDataHora(versao.registradoEm) }}
        </span>
      </div>
      <p v-if="versao.revisadoPor" class="mt-1 text-xs text-gray-600">
        {{ versao.status === 'APROVADO' ? 'Aprovado' : 'Revisado' }} por {{ versao.revisadoPor.nome }} em {{ formatarDataHora(versao.revisadoEm) }}
      </p>
      <p v-if="versao.motivoDevolucao" class="mt-1 text-sm text-paper-warning-strong">
        <strong>Motivo da devolução:</strong> {{ versao.motivoDevolucao }}
      </p>
      <details v-if="mostrarTexto" class="mt-2 text-sm">
        <summary class="cursor-pointer font-semibold text-paper-primary-strong">Ver texto</summary>
        <p class="mt-2 whitespace-pre-line text-gray-800">{{ versao.texto || '(vazio)' }}</p>
      </details>
    </li>
  </ol>
  <p v-else class="text-sm text-gray-500">Ainda não há parecer registrado para este caso.</p>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import Badge from '../../Badge.vue';
import type { BadgeVariant } from '../../Badge.vue';
import { formatarDataHora } from '../../../helpers/formato';
import type { StatusParecer, VersaoParecer } from '../../../types/ap';

/** Histórico de versões do parecer, da mais recente para a mais antiga; nenhuma é apagada (D-003). */
const props = withDefaults(defineProps<{ versoes: VersaoParecer[]; mostrarTexto?: boolean }>(), { mostrarTexto: true });

const STATUS_PARECER: Record<StatusParecer, { rotulo: string; variante: BadgeVariant }> = {
  RASCUNHO: { rotulo: 'Rascunho', variante: 'default' },
  EM_REVISAO: { rotulo: 'Em revisão', variante: 'info' },
  DEVOLVIDO: { rotulo: 'Devolvido para ajustes', variante: 'warning' },
  APROVADO: { rotulo: 'Aprovado', variante: 'success' },
  SUBSTITUIDO: { rotulo: 'Substituído', variante: 'default' },
};

const ordenadas = computed(() => [...props.versoes].sort((a, b) => b.versao - a.versao));
</script>
