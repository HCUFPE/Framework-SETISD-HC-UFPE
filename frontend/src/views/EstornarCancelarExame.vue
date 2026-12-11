<template>
  <div class="space-y-4">
    <p v-if="erro" class="px-4 py-3 rounded-md border border-red-200 bg-red-50 text-sm text-red-800" data-testid="erro-estorno">{{ erro }}</p>
    <p v-if="carregando && !tela" class="px-4 py-6 text-center text-gray-500">Carregando o exame...</p>

    <template v-if="tela">
      <!-- Cabeçalho: exame, situação e trilha das etapas -->
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="cabecalho-exame">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <p class="flex flex-wrap items-baseline gap-x-2">
            <span class="text-2xl font-extrabold text-gray-900" data-testid="numero-interno">{{ tela.numero_interno }}</span>
            <span class="text-sm text-gray-600">
              <template v-if="tela.paciente">{{ tela.paciente }} · </template>Solicitação {{ tela.codigo_solicitacao }} · recebido
              {{ quandoNoHospital(tela.recebido_em) }} por {{ tela.recebido_por_nome }}
            </span>
          </p>
          <span
            class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-bold"
            :class="selo.classe"
            data-testid="selo-estorno"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
              <rect x="4" y="9" width="12" height="8" rx="1.5" />
              <path d="M7 9V6a3 3 0 0 1 6 0v3" />
            </svg>
            {{ tela.aviso }}
          </span>
        </div>
        <ol class="flex flex-wrap gap-2 mt-3" aria-label="Etapas do exame" data-testid="trilha">
          <li
            v-for="etapa in tela.trilha"
            :key="etapa.etapa"
            class="px-3 py-1 rounded-full text-xs font-semibold"
            :class="etapa.atual ? 'bg-paper-primary text-white' : 'bg-gray-100 text-gray-700'"
            :aria-current="etapa.atual ? 'step' : undefined"
          >
            {{ etapa.rotulo }}
          </li>
        </ol>
      </section>

      <!-- Exame já estornado ou cancelado -->
      <section
        v-if="tela.ultimo_registro"
        class="px-5 py-4 rounded-lg border text-sm"
        :class="tela.situacao === 'CANCELADO' ? 'border-orange-200 bg-orange-50 text-orange-900' : 'border-amber-200 bg-amber-50 text-amber-900'"
        data-testid="registro-feito"
      >
        <p class="font-bold">
          {{ tela.situacao === 'CANCELADO' ? 'Exame cancelado' : 'Recebimento estornado · aguardando a amostra voltar' }}
        </p>
        <p>
          Motivo: {{ tela.ultimo_registro.motivo }}<template v-if="tela.ultimo_registro.observacao"> · {{ tela.ultimo_registro.observacao }}</template>
        </p>
        <p class="text-xs">
          Por {{ tela.ultimo_registro.registrado_por }} em {{ quandoNoHospital(tela.ultimo_registro.registrado_em) }}.
          <template v-if="tela.situacao === 'ESTORNADO'">Ao voltar, o exame é recebido de novo no Recebimento com o mesmo nº.</template>
          <template v-else>Faça também o cancelamento no AGHU.</template>
        </p>
      </section>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 items-start">
        <!-- Estornar recebimento (UC004) -->
        <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="bloco-estorno">
          <h2 class="text-base font-bold text-gray-900">Estornar recebimento</h2>
          <form class="mt-3 space-y-3" @submit.prevent="estornar">
            <div>
              <label for="motivoEstorno" class="block mb-1 text-sm text-gray-700">Motivo</label>
              <select id="motivoEstorno" v-model="estorno.motivoId" class="form-control" :disabled="!podeEstornar">
                <option v-for="motivo in tela.motivos_estorno" :key="motivo.id" :value="motivo.id">{{ motivo.descricao }}</option>
              </select>
            </div>
            <div>
              <label for="observacaoEstorno" class="block mb-1 text-sm text-gray-700">
                Observação<template v-if="motivoEstornoExigeTexto"> (obrigatória)</template>
              </label>
              <textarea
                id="observacaoEstorno"
                v-model="estorno.observacao"
                rows="2"
                maxlength="1000"
                class="form-control"
                :disabled="!podeEstornar"
              />
              <p v-if="estorno.tentou && motivoEstornoExigeTexto && !estorno.observacao.trim()" class="mt-1 text-xs font-medium text-red-700">
                Descreva o motivo na observação.
              </p>
            </div>
            <button
              type="submit"
              class="w-full px-4 py-2.5 rounded border border-paper-primary bg-white text-left text-sm font-semibold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50 disabled:cursor-not-allowed"
              :disabled="!podeEstornar || salvando !== null"
              data-testid="estornar"
            >
              {{ salvando === 'estorno' ? 'Estornando...' : 'Estornar recebimento' }}
            </button>
            <p v-if="tela.situacao === 'ATIVO' && !tela.pode_estornar" class="text-xs text-gray-600">
              O material já seguiu no fluxo: use o cancelamento.
            </p>
          </form>
        </section>

        <!-- Cancelar exame (UC010) -->
        <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="bloco-cancelamento">
          <h2 class="text-base font-bold text-gray-900">Cancelar exame</h2>
          <form class="mt-3 space-y-3" @submit.prevent="cancelar">
            <div>
              <label for="motivoCancelamento" class="block mb-1 text-sm text-gray-700">Motivo</label>
              <select id="motivoCancelamento" v-model="cancelamento.motivoId" class="form-control" :disabled="!ativo">
                <option v-for="motivo in tela.motivos_cancelamento" :key="motivo.id" :value="motivo.id">{{ motivo.descricao }}</option>
              </select>
            </div>
            <div>
              <label for="observacaoCancelamento" class="block mb-1 text-sm text-gray-700">Observação (obrigatória)</label>
              <textarea
                id="observacaoCancelamento"
                v-model="cancelamento.observacao"
                rows="2"
                maxlength="1000"
                class="form-control"
                :class="{ '!border-red-500': cancelamento.tentou && !cancelamento.observacao.trim() }"
                :disabled="!ativo"
                data-testid="observacao-cancelamento"
              />
              <p v-if="cancelamento.tentou && !cancelamento.observacao.trim()" class="mt-1 text-xs font-medium text-red-700" data-testid="aviso-observacao">
                Informe a observação do cancelamento.
              </p>
            </div>
            <button
              type="submit"
              class="w-full px-4 py-2.5 rounded bg-paper-danger text-left text-sm font-bold text-white hover:bg-paper-danger-hover disabled:opacity-50 disabled:cursor-not-allowed"
              :disabled="!ativo || salvando !== null"
              data-testid="cancelar"
            >
              {{ salvando === 'cancelamento' ? 'Cancelando...' : 'Cancelar exame' }}
            </button>
          </form>
        </section>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute } from 'vue-router';
import { useToast } from 'vue-toastification';
import {
  estornoCancelamentoService,
  quandoNoHospital,
  type TelaEstornoCancelamento,
} from '../services/estornoCancelamentoService';
import { mensagemDeErro } from '../stores/recebimento';

const route = useRoute();
const toast = useToast();

const tela = ref<TelaEstornoCancelamento | null>(null);
const carregando = ref(false);
const salvando = ref<'estorno' | 'cancelamento' | null>(null);
const erro = ref<string | null>(null);
const estorno = reactive({ motivoId: 0, observacao: '', tentou: false });
const cancelamento = reactive({ motivoId: 0, observacao: '', tentou: false });

const exameId = computed(() => Number(route.params.id));
const ativo = computed(() => tela.value?.situacao === 'ATIVO');
const podeEstornar = computed(() => ativo.value && !!tela.value?.pode_estornar);
const motivoEstornoExigeTexto = computed(
  () => !!tela.value?.motivos_estorno.find((motivo) => motivo.id === estorno.motivoId)?.exige_detalhamento,
);

/** Verde enquanto o estorno é possível; laranja quando só resta cancelar; cinza fora do fluxo. */
const selo = computed(() => {
  if (!ativo.value) return { classe: 'bg-gray-100 text-gray-700' };
  return tela.value?.pode_estornar
    ? { classe: 'bg-green-50 text-green-800' }
    : { classe: 'bg-orange-50 text-orange-800' };
});

async function carregar() {
  carregando.value = true;
  try {
    tela.value = await estornoCancelamentoService.obterTela(exameId.value);
    estorno.motivoId = tela.value.motivos_estorno[0]?.id ?? 0;
    cancelamento.motivoId = tela.value.motivos_cancelamento[0]?.id ?? 0;
    estorno.tentou = false;
    cancelamento.tentou = false;
    erro.value = null;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar o exame.');
  } finally {
    carregando.value = false;
  }
}

async function estornar() {
  if (!tela.value || salvando.value) return;
  estorno.tentou = true;
  if (motivoEstornoExigeTexto.value && !estorno.observacao.trim()) return;
  if (!window.confirm(`Estornar o recebimento de ${tela.value.numero_interno}? O exame sai das filas e aguarda a amostra voltar.`)) return;
  salvando.value = 'estorno';
  try {
    await estornoCancelamentoService.estornar(tela.value.exame_id, estorno.motivoId, estorno.observacao.trim());
    toast.success(`Recebimento de ${tela.value.numero_interno} estornado. Faça o estorno também no AGHU.`);
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível estornar o recebimento.'));
  } finally {
    salvando.value = null;
  }
}

async function cancelar() {
  if (!tela.value || salvando.value) return;
  cancelamento.tentou = true;
  if (!cancelamento.observacao.trim()) return;
  if (!window.confirm(`Cancelar o exame ${tela.value.numero_interno}? Ele sai do fluxo e não volta.`)) return;
  salvando.value = 'cancelamento';
  try {
    await estornoCancelamentoService.cancelar(tela.value.exame_id, cancelamento.motivoId, cancelamento.observacao.trim());
    toast.success(`Exame ${tela.value.numero_interno} cancelado.`);
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível cancelar o exame.'));
  } finally {
    salvando.value = null;
  }
}

onMounted(carregar);
</script>
