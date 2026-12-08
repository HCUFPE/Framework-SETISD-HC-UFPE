<template>
  <Modal :show="show" size="xl" :close-on-backdrop="false" @close="fechar">
    <template #header>Corrigir laudo macroscópico · versão {{ vigente.versao }}</template>

    <form id="form-correcao-laudo" class="space-y-4" novalidate @submit.prevent="enviar">
      <div>
        <label for="correcao-laudo-texto" class="form-label">Texto do laudo *</label>
        <textarea id="correcao-laudo-texto" v-model="texto" rows="12" class="form-control font-mono text-sm" maxlength="50000"
                  :aria-invalid="erros.texto ? 'true' : undefined" />
        <p v-if="erros.texto" class="mt-1 text-sm text-paper-danger-strong">{{ erros.texto }}</p>
      </div>
      <div>
        <label for="correcao-laudo-motivo" class="form-label">Motivo da correção *</label>
        <input id="correcao-laudo-motivo" v-model="motivo" type="text" class="form-control" maxlength="2000"
               :aria-invalid="erros.motivo ? 'true' : undefined" />
        <p v-if="erros.motivo" class="mt-1 text-sm text-paper-danger-strong">{{ erros.motivo }}</p>
      </div>
      <Alert variant="info">
        A versão {{ vigente.versao }} fica guardada como substituída. Se a correção também for feita no AGHU, que é a fonte
        oficial, registre-a aqui para manter o histórico.
      </Alert>
      <Alert v-if="erro" variant="danger">{{ erro }}</Alert>
    </form>

    <template #footer>
      <Button variant="secondary" :disabled="enviando" @click="fechar">Voltar</Button>
      <Button type="submit" form="form-correcao-laudo" :loading="enviando">Gravar versão {{ vigente.versao + 1 }}</Button>
    </template>
  </Modal>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import Alert from '../../Alert.vue';
import Button from '../../Button.vue';
import Modal from '../../Modal.vue';
import { mensagemDeErro } from '../../../services/ap';
import type { CorrecaoLaudoInput, LaudoMacroscopicoVersao } from '../../../types/ap';

/** Correção do texto (técnico, residente ou staff, 04/12): nova versão com motivo. */
const props = defineProps<{
  show: boolean;
  numeroInterno: string;
  vigente: LaudoMacroscopicoVersao;
  corrigir: (input: CorrecaoLaudoInput) => Promise<void>;
}>();
const emit = defineEmits<{ (e: 'close'): void; (e: 'corrigido'): void }>();

const texto = ref('');
const motivo = ref('');
const enviando = ref(false);
const erro = ref<string | null>(null);
const erros = reactive<{ texto?: string; motivo?: string }>({});

watch(() => props.show, (aberto) => {
  if (!aberto) return;
  texto.value = props.vigente.texto;
  motivo.value = '';
  erro.value = null;
  Object.assign(erros, { texto: undefined, motivo: undefined });
}, { immediate: true });

function fechar(): void {
  if (!enviando.value) emit('close');
}

async function enviar(): Promise<void> {
  erros.texto = !texto.value.trim()
    ? 'O texto do laudo não pode ficar vazio.'
    : texto.value.trim() === props.vigente.texto.trim() ? 'O texto é igual ao da versão vigente.' : undefined;
  erros.motivo = motivo.value.trim() ? undefined : 'Informe o motivo da correção.';
  if (erros.texto || erros.motivo) return;
  enviando.value = true;
  erro.value = null;
  try {
    await props.corrigir({
      numeroInterno: props.numeroInterno, texto: texto.value, motivo: motivo.value, versaoVigente: props.vigente.versao,
    });
    emit('corrigido');
  } catch (falha) {
    erro.value = mensagemDeErro(falha);
  } finally {
    enviando.value = false;
  }
}
</script>
