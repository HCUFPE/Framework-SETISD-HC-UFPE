<template>
  <Modal :show="show" size="md" :close-on-backdrop="false" @close="fechar">
    <template #header>Não conformidade · {{ numeroInterno }}</template>

    <form id="form-nc-bancada" class="space-y-4" novalidate @submit.prevent="enviar">
      <div>
        <label for="nc-bancada-motivo" class="form-label">Motivo *</label>
        <SelectBusca id="nc-bancada-motivo" v-model="tipo" :opcoes="opcoesMotivo" rotulo="Motivo da não conformidade"
                     placeholder="Selecione o motivo" :invalid="!!erros.tipo" />
        <p v-if="erros.tipo" class="mt-1 text-sm text-paper-danger-strong">{{ erros.tipo }}</p>
      </div>
      <div>
        <label for="nc-bancada-descricao" class="form-label">Descrição{{ tipo === 'OUTROS' ? ' *' : '' }}</label>
        <textarea id="nc-bancada-descricao" v-model="descricao" rows="2" class="form-control" maxlength="2000"
                  :aria-invalid="erros.descricao ? 'true' : undefined" />
        <p v-if="erros.descricao" class="mt-1 text-sm text-paper-danger-strong">{{ erros.descricao }}</p>
      </div>
      <p v-if="laudoJaRegistrado" class="text-sm text-gray-600">
        A macroscopia deste caso já foi concluída antes (revisão da peça), com laudo registrado no sistema. Por isso, a não
        conformidade só pode cancelar o exame.
      </p>
      <fieldset v-else>
        <legend class="form-label">A macro já salvou algo neste exame no AGHU? *</legend>
        <div class="flex gap-4">
          <label class="inline-flex items-center gap-2">
            <input v-model="salvou" type="radio" name="nc-bancada-aghu" :value="false" class="focus-ring" /> Não
          </label>
          <label class="inline-flex items-center gap-2">
            <input v-model="salvou" type="radio" name="nc-bancada-aghu" :value="true" class="focus-ring" /> Sim
          </label>
        </div>
        <p v-if="erros.salvou" class="mt-1 text-sm text-paper-danger-strong">{{ erros.salvou }}</p>
      </fieldset>
      <Alert v-if="salvou !== null" :variant="salvou ? 'warning' : 'info'">
        <template v-if="salvou">
          <strong>Cancelar exame (nova solicitação).</strong> Depois de a macro salvar, o AGHU não permite devolver: o caso será
          cancelado e a Recepção abre uma nova solicitação, com outro número interno.
        </template>
        <template v-else>
          <strong>Devolver à Recepção (mesma solicitação).</strong> A Recepção cancela o recebimento no AGHU e, quando a amostra
          voltar, regulariza o caso, que retorna à fila da Macroscopia. Como a amostra será nova, os cassetes registrados agora
          são descartados e a próxima macroscopia começa do zero.
        </template>
      </Alert>
      <Alert v-if="erro" variant="danger">{{ erro }}</Alert>
    </form>

    <template #footer>
      <Button variant="secondary" :disabled="enviando" @click="fechar">Voltar</Button>
      <Button type="submit" form="form-nc-bancada" :variant="salvou ? 'danger' : 'primary'" :loading="enviando">
        {{ salvou ? 'Cancelar exame' : 'Devolver à Recepção' }}
      </Button>
    </template>
  </Modal>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue';
import Alert from '../../Alert.vue';
import Button from '../../Button.vue';
import Modal from '../../Modal.vue';
import SelectBusca from '../../SelectBusca.vue';
import { MOTIVOS_NC_BANCADA, TIPOS_NAO_CONFORMIDADE } from '../../../constants/ap';
import { mensagemDeErro } from '../../../services/ap';
import type { NaoConformidadeMacroscopiaInput, ResultadoNaoConformidadeMacroscopia, TipoNaoConformidadeCodigo } from '../../../types/ap';

/** Não conformidade identificada na bancada; a resposta sobre o AGHU decide o desfecho (18/11). */
const props = defineProps<{
  show: boolean;
  numeroInterno: string;
  /** Já existe laudo da macro (revisão da peça): só o cancelamento é possível (regra de 18/11). */
  laudoJaRegistrado?: boolean;
  registrar: (input: NaoConformidadeMacroscopiaInput) => Promise<ResultadoNaoConformidadeMacroscopia>;
}>();
const emit = defineEmits<{
  (e: 'close'): void;
  (e: 'registrada', resultado: ResultadoNaoConformidadeMacroscopia): void;
}>();

const opcoesMotivo = MOTIVOS_NC_BANCADA.map((codigo) => ({ valor: codigo, rotulo: TIPOS_NAO_CONFORMIDADE[codigo] }));
const tipo = ref<TipoNaoConformidadeCodigo | null>(null);
const descricao = ref('');
const salvou = ref<boolean | null>(null);
const enviando = ref(false);
const erro = ref<string | null>(null);
const erros = reactive<{ tipo?: string; descricao?: string; salvou?: string }>({});

watch(() => props.show, (aberto) => {
  if (!aberto) return;
  tipo.value = null;
  descricao.value = '';
  salvou.value = props.laudoJaRegistrado ? true : null;
  erro.value = null;
  Object.assign(erros, { tipo: undefined, descricao: undefined, salvou: undefined });
});

function fechar(): void {
  if (!enviando.value) emit('close');
}

async function enviar(): Promise<void> {
  erros.tipo = tipo.value ? undefined : 'Selecione o motivo.';
  erros.descricao = tipo.value === 'OUTROS' && !descricao.value.trim() ? 'Descreva a não conformidade.' : undefined;
  erros.salvou = salvou.value === null ? 'Informe se a macro já salvou no AGHU.' : undefined;
  if (erros.tipo || erros.descricao || erros.salvou) return;
  enviando.value = true;
  erro.value = null;
  try {
    const resultado = await props.registrar({
      numeroInterno: props.numeroInterno,
      tipo: tipo.value!,
      descricao: descricao.value.trim() || null,
      macroSalvaNoAghu: salvou.value!,
    });
    emit('registrada', resultado);
  } catch (falha) {
    erro.value = mensagemDeErro(falha);
  } finally {
    enviando.value = false;
  }
}
</script>
