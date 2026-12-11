<template>
  <Modal :show="show" @close="fechar">
    <template #header>Registrar não conformidade</template>
    <div class="space-y-4 text-sm" data-testid="modal-nao-conformidade">
      <div class="flex flex-wrap gap-2">
        <label
          class="flex-1 min-w-44 flex items-center gap-2 px-3 py-2 rounded-md cursor-pointer"
          :class="origem === 'AGHU' ? 'border-2 border-paper-primary font-bold text-gray-800' : 'border border-gray-300 text-gray-700'"
        >
          <input v-model="origem" type="radio" value="AGHU" :disabled="!codigo"> Solicitação do AGHU
        </label>
        <label
          class="flex-1 min-w-44 flex items-center gap-2 px-3 py-2 rounded-md cursor-pointer"
          :class="origem === 'SEM_SOLICITACAO' ? 'border-2 border-paper-primary font-bold text-gray-800' : 'border border-gray-300 text-gray-700'"
        >
          <input v-model="origem" type="radio" value="SEM_SOLICITACAO" data-testid="origem-sem-solicitacao"> Material sem solicitação
        </label>
      </div>

      <div v-if="origem === 'AGHU'" class="form-group">
        <span class="form-label">Solicitação</span>
        <p class="px-3 py-2 rounded-md border border-gray-200 bg-gray-100 font-bold text-gray-800">{{ codigo }}</p>
        <p class="mt-1 text-xs text-gray-600">
          Exames devolvidos: {{ tiposPendentes.join(', ') }}. Nenhum nº interno é gerado; quando a amostra
          voltar corrigida, a recepção confere de novo.
        </p>
      </div>
      <template v-else>
        <div class="form-group">
          <label for="identificacaoMaterial" class="form-label">Identificação do material (obrigatória)</label>
          <textarea
            id="identificacaoMaterial"
            v-model="identificacao"
            rows="2"
            maxlength="1000"
            placeholder="O que veio no frasco ou na guia: paciente, origem, material"
            class="form-control"
          ></textarea>
        </div>
        <div class="form-group">
          <label for="tipoExameNc" class="form-label">Tipo de exame, se souber</label>
          <select id="tipoExameNc" v-model="tipoExame" class="form-control">
            <option :value="null">Não identificado</option>
            <option v-for="tipo in TODOS_OS_TIPOS" :key="tipo" :value="tipo">{{ tipo }} · {{ NOMES_DOS_TIPOS[tipo] }}</option>
          </select>
        </div>
      </template>

      <div class="form-group">
        <label for="motivoNaoConformidade" class="form-label">Motivo (obrigatório)</label>
        <select id="motivoNaoConformidade" v-model="motivoId" class="form-control">
          <option :value="null" disabled>Selecione o motivo</option>
          <option v-for="motivo in store.motivos" :key="motivo.id" :value="motivo.id">{{ motivo.descricao }}</option>
        </select>
      </div>
      <div class="form-group">
        <label for="detalhamentoNaoConformidade" class="form-label">
          Detalhamento {{ exigeDetalhamento ? '(obrigatório para este motivo)' : '(opcional)' }}
        </label>
        <textarea
          id="detalhamentoNaoConformidade"
          v-model="detalhamento"
          rows="3"
          maxlength="2000"
          class="form-control"
        ></textarea>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div class="form-group">
          <label for="numeroCmce" class="form-label">Nº no CMCE (opcional)</label>
          <input id="numeroCmce" v-model="numeroCmce" type="text" maxlength="30" autocomplete="off" class="form-control">
        </div>
        <div class="form-group">
          <label for="medicoSolicitante" class="form-label">Médico solicitante (opcional)</label>
          <input id="medicoSolicitante" v-model="medicoSolicitante" type="text" maxlength="200" autocomplete="off" class="form-control">
        </div>
      </div>
      <p class="px-3 py-2 rounded-md border border-orange-300 bg-orange-50 text-xs text-orange-900">
        Ação: devolver o material à origem. O termo de não conformidade é impresso para acompanhar o material.
      </p>
    </div>
    <template #footer>
      <Button variant="default" @click="fechar">Cancelar</Button>
      <Button variant="danger" :disabled="!podeConfirmar" :loading="store.gravando" data-testid="confirmar-nc" @click="confirmar">
        Confirmar e imprimir termo
      </Button>
    </template>
  </Modal>

  <AreaDeImpressao v-if="termo">
    <TermoImpresso :termo="termo" />
  </AreaDeImpressao>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import { useToast } from 'vue-toastification';
import Button from '../Button.vue';
import Modal from '../Modal.vue';
import AreaDeImpressao from './AreaDeImpressao.vue';
import TermoImpresso from './TermoImpresso.vue';
import {
  mensagemDeErro,
  NOMES_DOS_TIPOS,
  obterTermoNaoConformidade,
  registrarImpressaoDoTermo,
  TODOS_OS_TIPOS,
  useRecebimentoStore,
  type NaoConformidadeRegistrada,
  type TermoNaoConformidade,
  type TipoExame,
} from '../../stores/recebimento';

const props = defineProps<{ show: boolean; codigo: string | null; tiposPendentes: TipoExame[] }>();
const emit = defineEmits<{ close: []; registrada: [resultado: NaoConformidadeRegistrada] }>();

const store = useRecebimentoStore();
const toast = useToast();

const origem = ref<'AGHU' | 'SEM_SOLICITACAO'>('AGHU');
const identificacao = ref('');
const tipoExame = ref<TipoExame | null>(null);
const motivoId = ref<number | null>(null);
const detalhamento = ref('');
const numeroCmce = ref('');
const medicoSolicitante = ref('');
const termo = ref<TermoNaoConformidade | null>(null);

// Cada abertura começa limpa; sem solicitação aberta, só resta o material sem solicitação.
watch(
  () => props.show,
  (aberto) => {
    if (!aberto) return;
    origem.value = props.codigo ? 'AGHU' : 'SEM_SOLICITACAO';
    identificacao.value = '';
    tipoExame.value = null;
    motivoId.value = null;
    detalhamento.value = '';
    numeroCmce.value = '';
    medicoSolicitante.value = '';
  },
);

const exigeDetalhamento = computed(
  () => store.motivos.find((motivo) => motivo.id === motivoId.value)?.exige_detalhamento ?? false,
);

const podeConfirmar = computed(
  () =>
    motivoId.value !== null &&
    (!exigeDetalhamento.value || detalhamento.value.trim() !== '') &&
    (origem.value === 'AGHU' || identificacao.value.trim() !== ''),
);

const fechar = () => emit('close');

/** Imprime o termo e registra a impressão; uma falha aqui não desfaz a não conformidade. */
const imprimirTermo = async (id: number) => {
  try {
    termo.value = await obterTermoNaoConformidade(id);
    await nextTick();
    window.print();
    await registrarImpressaoDoTermo(id);
  } catch (erro) {
    toast.warning(mensagemDeErro(erro, 'Não conformidade registrada, mas o termo não foi impresso.'));
  }
};

const confirmar = async () => {
  if (store.gravando || motivoId.value === null) return;
  const dados = {
    motivo_id: motivoId.value,
    detalhamento: detalhamento.value.trim() || null,
    numero_cmce: numeroCmce.value.trim() || null,
    medico_solicitante: medicoSolicitante.value.trim() || null,
  };
  try {
    const resultado =
      origem.value === 'AGHU'
        ? await store.registrarNaoConformidade(dados)
        : await store.registrarNaoConformidadeSemSolicitacao({
            ...dados,
            identificacao_material: identificacao.value.trim(),
            tipo_exame: tipoExame.value,
          });
    emit('close');
    toast.success('Não conformidade registrada.');
    await imprimirTermo(resultado.id);
    emit('registrada', resultado);
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível registrar a não conformidade. Tente novamente.'));
  }
};
</script>
