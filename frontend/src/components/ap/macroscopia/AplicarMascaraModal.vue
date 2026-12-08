<template>
  <Modal :show="show" size="xl" :close-on-backdrop="false" @close="emit('close')">
    <template #header>Usar máscara · {{ rotulo }}</template>

    <div class="space-y-4">
      <div>
        <label for="mascara-escolha" class="form-label">Máscara</label>
        <SelectBusca id="mascara-escolha" v-model="escolhida" :opcoes="opcoes" rotulo="Máscara" placeholder="Selecione a máscara" />
        <p v-if="tipoMaterial && !temDoTipo" class="mt-1 text-sm text-gray-500">
          Nenhuma máscara para “{{ tipoMaterial }}”; todas as máscaras ativas estão listadas.
        </p>
      </div>

      <template v-if="mascara">
        <div v-if="mascara.lacunas.length" class="grid gap-3 md:grid-cols-2">
          <div v-for="(lacuna, indice) in mascara.lacunas" :key="lacuna.nome">
            <label :for="`lacuna-${indice}`" class="form-label">{{ lacuna.nome }}</label>
            <select v-if="lacuna.opcoes.length" :id="`lacuna-${indice}`" v-model="valores[lacuna.nome]" class="form-control">
              <option value="">Selecione</option>
              <option v-for="opcao in lacuna.opcoes" :key="opcao" :value="opcao">{{ opcao }}</option>
            </select>
            <input v-else :id="`lacuna-${indice}`" v-model="valores[lacuna.nome]" class="form-control" autocomplete="off" />
          </div>
        </div>
        <div>
          <p class="form-label">Texto montado</p>
          <pre class="whitespace-pre-wrap rounded-md border border-gray-200 bg-gray-50 p-3 font-sans text-sm">{{ texto }}</pre>
          <p v-if="pendentes" class="mt-1 text-sm text-paper-warning-strong">
            {{ AVISO_PENDENTES }}
          </p>
        </div>
        <Alert v-if="textoAtual.trim()" variant="warning">O texto já digitado nesta amostra será substituído.</Alert>
      </template>
    </div>

    <template #footer>
      <Button variant="secondary" @click="emit('close')">Voltar</Button>
      <Button :disabled="!mascara" @click="aplicar">{{ textoAtual.trim() ? 'Substituir descrição' : 'Aplicar' }}</Button>
    </template>
  </Modal>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import Alert from '../../Alert.vue';
import Button from '../../Button.vue';
import Modal from '../../Modal.vue';
import SelectBusca from '../../SelectBusca.vue';
import { montarTexto, temLacunaPendente } from '../../../helpers/mascaras';
import type { MascaraTexto } from '../../../types/ap';

/** Aplica a máscara copiando o texto montado; a descrição continua editável e a máscara não muda. */
const props = defineProps<{
  show: boolean;
  rotulo: string;
  mascaras: MascaraTexto[];
  tipoMaterial: string;
  textoAtual: string;
}>();
const emit = defineEmits<{ (e: 'close'): void; (e: 'aplicar', texto: string, mascaraId: number): void }>();

const AVISO_PENDENTES = 'Lacunas vazias continuam marcadas com {{ }} e precisam ser preenchidas antes de concluir.';
const escolhida = ref<number | null>(null);
const valores = reactive<Record<string, string>>({});

const doTipo = (item: MascaraTexto) => {
  const tipo = props.tipoMaterial.trim().toLowerCase();
  return !!tipo && (item.tipoMaterial.toLowerCase().includes(tipo) || tipo.includes(item.tipoMaterial.toLowerCase()));
};
const temDoTipo = computed(() => props.mascaras.some(doTipo));
/** As do tipo de material informado vêm primeiro; sem nenhuma do tipo, todas ficam disponíveis. */
const opcoes = computed(() => [...props.mascaras]
  .sort((a, b) => Number(doTipo(b)) - Number(doTipo(a)))
  .map((item) => ({ valor: item.id, rotulo: `${item.nome} (${item.tipoMaterial})` })));
const mascara = computed(() => props.mascaras.find((item) => item.id === escolhida.value) ?? null);
const texto = computed(() => (mascara.value ? montarTexto(mascara.value.texto, valores) : ''));
const pendentes = computed(() => temLacunaPendente(texto.value));

watch(() => props.show, (aberto) => {
  if (!aberto) return;
  escolhida.value = props.mascaras.filter(doTipo).length === 1 ? props.mascaras.find(doTipo)!.id : null;
});
watch(escolhida, () => {
  for (const chave of Object.keys(valores)) delete valores[chave];
});

function aplicar(): void {
  if (mascara.value) emit('aplicar', texto.value, mascara.value.id);
}
</script>
