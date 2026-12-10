<template>
  <Card>
    <form class="flex flex-col gap-3 sm:flex-row sm:items-end" novalidate @submit.prevent="emit('assumir', codigo)">
      <div class="flex-1">
        <label :for="`${prefixo}-leitura`" class="form-label">{{ rotulo }}</label>
        <input
          :id="`${prefixo}-leitura`"
          ref="campo"
          v-model="codigo"
          type="text"
          autocomplete="off"
          :placeholder="placeholder"
          :aria-invalid="erro ? 'true' : undefined"
          :aria-describedby="`${prefixo}-leitura-mensagem`"
          :class="erro ? 'border-2 border-paper-danger' : ''"
          class="form-control h-12 text-lg font-bold tracking-wider tabular-nums placeholder:text-sm placeholder:font-normal placeholder:tracking-normal"
          @input="emit('update:erro', null)"
        />
      </div>
      <Button type="submit" class="h-12 sm:w-36" :loading="carregando">Assumir</Button>
    </form>
    <div :id="`${prefixo}-leitura-mensagem`" aria-live="polite">
      <Alert v-if="erro" variant="danger" class="mt-3">{{ erro }}</Alert>
    </div>
  </Card>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import Alert from '../../Alert.vue';
import Button from '../../Button.vue';
import Card from '../../Card.vue';

/**
 * Leitura de etiqueta para registrar a chegada numa bancada setorial. Compartilhada pelas
 * filas por caso (`FilaSetor`) e pela fila por exame da IHQ.
 */
defineProps<{
  /** Prefixo dos ids dos campos (`macro`, `proc`, `ihq`). */
  prefixo: string;
  rotulo: string;
  placeholder: string;
  /** Mensagem de erro da última leitura. */
  erro: string | null;
  /** Indica que a leitura digitada está sendo processada. */
  carregando: boolean;
}>();
const emit = defineEmits<{
  (e: 'assumir', codigo: string): void;
  (e: 'update:erro', valor: string | null): void;
}>();

/** Texto lido ou digitado (`v-model`); o componente pai o limpa após o sucesso. */
const codigo = defineModel<string>({ default: '' });
const campo = ref<HTMLInputElement | null>(null);

defineExpose({ focar: () => campo.value?.focus() });
</script>
