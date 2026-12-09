<template>
  <div class="space-y-4">
    <p v-if="carregando" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-gray-500">Carregando o recebimento...</p>

    <section v-else-if="!exames.length" class="px-5 py-6 bg-white shadow-paper rounded-lg text-center" data-testid="concluido-vazio">
      <p class="text-gray-700">Nenhum exame recebido para mostrar.</p>
      <router-link to="/recebimento" class="mt-2 inline-block font-bold text-paper-primary-hover hover:underline">Voltar para o recebimento</router-link>
    </section>

    <template v-else>
      <section
        v-if="temCongelacao"
        role="alert"
        class="flex flex-wrap items-center justify-between gap-3 px-5 py-4 rounded-lg border-2 border-red-600 bg-red-50"
        data-testid="alerta-congelacao"
      >
        <div>
          <p class="text-lg font-extrabold text-red-800">Congelação: acione agora o residente de plantão, o patologista e o técnico.</p>
          <p class="text-sm text-red-900">
            O CO já está na fila da Congelação, urgente. Cortes e coloração no criostato, sem Macroscopia nem Processamento.
          </p>
        </div>
        <router-link
          to="/filas/congelacao"
          class="px-4 py-2 rounded bg-red-700 hover:bg-red-800 text-sm font-bold text-white"
        >
          Abrir a fila da Congelação
        </router-link>
      </section>

      <section
        v-for="exame in exames"
        :key="exame.id"
        class="flex flex-wrap items-center justify-between gap-6 px-6 py-5 bg-white rounded-lg border-2 border-green-600 shadow-paper"
        data-testid="exame-concluido"
      >
        <div>
          <p class="text-sm font-semibold text-gray-600">
            Solicitação {{ exame.codigo_solicitacao }} recebida no sistema · {{ formatarMomento(exame.recebido_em) }} · {{ exame.recebido_por }}
          </p>
          <p class="mt-2 text-sm text-gray-600">Nº interno do exame {{ exame.tipo }}</p>
          <p class="text-5xl font-extrabold leading-tight text-green-900" data-testid="numero-interno">{{ exame.numero_interno }}</p>
          <p class="mt-1 text-sm text-gray-700">{{ resumo(exame) }}</p>
          <p v-if="exame.urgente" class="mt-1 inline-block px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white">Urgente</p>
        </div>
        <div class="flex flex-col gap-2 min-w-64">
          <Button variant="primary" :loading="imprimindo === `etiquetas-${exame.id}`" data-testid="imprimir-etiquetas" @click="imprimirEtiquetas(exame)">
            {{ exame.etiquetas_impressas ? 'Reimprimir etiquetas' : 'Imprimir etiquetas' }} ({{ exame.amostras.length }})
          </Button>
          <Button
            variant="primary"
            :disabled="exame.ficha_impressa"
            :loading="imprimindo === `ficha-${exame.id}`"
            data-testid="imprimir-ficha"
            @click="imprimirFicha(exame)"
          >
            {{ exame.ficha_impressa ? 'Ficha de trabalho já impressa' : 'Imprimir ficha de trabalho' }}
          </Button>
        </div>
      </section>

      <section class="px-5 py-4 bg-white shadow-paper rounded-lg">
        <h2 class="mb-3 text-lg font-bold text-gray-800">Prévia da etiqueta</h2>
        <EtiquetaImpressa v-if="previa" :exame="previa.exame" :amostra="previa.amostra" class="w-fit max-w-full" />
        <p class="mt-3 text-sm text-gray-600">
          Uma etiqueta por frasco, com código de barras do nº interno e da amostra (ex.: {{ exemploDeCodigo }}). A
          ficha de trabalho é impressa uma única vez.
        </p>
        <div class="flex flex-wrap items-end gap-3 mt-4 pt-3 border-t border-gray-100">
          <div class="form-group mb-0">
            <label for="etiquetaAvulsa" class="form-label">Reimprimir etiqueta avulsa</label>
            <select id="etiquetaAvulsa" v-model="avulsa" class="form-control" data-testid="etiqueta-avulsa">
              <template v-for="exame in exames" :key="exame.id">
                <option v-for="amostra in exame.amostras" :key="`${exame.id}-${amostra.numero_amostra}`" :value="`${exame.id}:${amostra.numero_amostra}`">
                  {{ exame.numero_interno }} · amostra {{ amostra.numero_amostra }} · {{ amostra.descricao_material || amostra.descricao_informada || amostra.sigla_exame }}
                </option>
              </template>
            </select>
          </div>
          <button
            type="button"
            class="px-4 py-2 rounded border border-paper-primary text-sm font-bold text-paper-primary-hover hover:bg-cyan-50"
            data-testid="reimprimir-avulsa"
            @click="reimprimirAvulsa"
          >
            Reimprimir
          </button>
        </div>
      </section>
    </template>

    <section class="px-5 py-4 bg-white shadow-paper rounded-lg">
      <h2 class="mb-3 text-lg font-bold text-gray-800">Próxima solicitação</h2>
      <div class="flex flex-wrap items-center gap-3">
        <input
          ref="campoProxima"
          v-model="proxima"
          type="text"
          autocomplete="off"
          aria-label="Etiqueta ou código"
          placeholder="Bipe a próxima etiqueta"
          class="form-control flex-1 min-w-64"
          data-testid="proxima-etiqueta"
          @keydown.enter.prevent="lerProxima"
        >
        <router-link to="/recebimento" class="px-4 py-2 rounded border border-gray-300 text-sm font-semibold text-gray-700 hover:bg-gray-100">
          Voltar para a lista
        </router-link>
      </div>
    </section>

    <AreaDeImpressao v-if="impressao">
      <FichaDeTrabalho v-if="impressao.tipo === 'ficha'" :exame="impressao.exame" />
      <div v-else class="flex flex-col gap-2 p-2">
        <EtiquetaImpressa v-for="amostra in impressao.amostras" :key="amostra.numero_amostra" :exame="impressao.exame" :amostra="amostra" />
      </div>
    </AreaDeImpressao>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Button from '../components/Button.vue';
import AreaDeImpressao from '../components/recebimento/AreaDeImpressao.vue';
import EtiquetaImpressa from '../components/recebimento/EtiquetaImpressa.vue';
import FichaDeTrabalho from '../components/recebimento/FichaDeTrabalho.vue';
import {
  codigoDaEtiqueta,
  formatarMomento,
  mensagemDeErro,
  obterExameParaImpressao,
  registrarImpressaoDoExame,
  type AmostraGravada,
  type ExameParaImpressao,
} from '../stores/recebimento';

type Impressao =
  | { tipo: 'ficha'; exame: ExameParaImpressao }
  | { tipo: 'etiquetas'; exame: ExameParaImpressao; amostras: AmostraGravada[] };

const route = useRoute();
const router = useRouter();
const toast = useToast();

const exames = ref<ExameParaImpressao[]>([]);
const carregando = ref(true);
const imprimindo = ref<string | null>(null);
const impressao = ref<Impressao | null>(null);
const avulsa = ref('');
/** Com um CO entre os recebidos, a Recepção aciona a equipe de plantão (RF020, RF024). */
const temCongelacao = computed(() => exames.value.some((exame) => exame.tipo === 'CO'));
const proxima = ref('');
const campoProxima = ref<HTMLInputElement | null>(null);

const previa = computed(() => {
  const exame = exames.value[0];
  return exame?.amostras.length ? { exame, amostra: exame.amostras[0] } : null;
});
const exemploDeCodigo = computed(() =>
  previa.value ? codigoDaEtiqueta(previa.value.exame.numero_interno, previa.value.amostra.numero_amostra) : 'HP-0001/26-1',
);

/** Linha de resumo sob o número: amostras, peças, procedimento e clínica. */
const resumo = (exame: ExameParaImpressao) => {
  const partes = [`${exame.amostras.length} amostra${exame.amostras.length === 1 ? '' : 's'}`];
  if (exame.quantidade_pecas) partes.push(`${exame.quantidade_pecas} peça${exame.quantidade_pecas === 1 ? '' : 's'}`);
  if (exame.procedimento) partes.push(exame.procedimento);
  if (exame.numero_exame_origem) partes.push(`origem ${exame.numero_exame_origem}`);
  if (exame.especialidade) partes.push(exame.especialidade);
  return partes.join(' · ');
};

/** Relê o exame para atualizar os contadores de impressão. */
const atualizar = async (id: number) => {
  const atualizado = await obterExameParaImpressao(id);
  exames.value = exames.value.map((exame) => (exame.id === id ? atualizado : exame));
};

/**
 * Registra a impressão e só então abre a impressão do navegador: a ficha é única, e o registro
 * é o que garante que uma segunda estação não a imprima de novo.
 */
const imprimir = async (
  chave: string,
  exame: ExameParaImpressao,
  conteudo: Impressao,
  registrar: () => Promise<unknown>,
) => {
  if (imprimindo.value) return;
  imprimindo.value = chave;
  try {
    await registrar();
    impressao.value = conteudo;
    await nextTick();
    window.print();
    await atualizar(exame.id);
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível imprimir. Tente novamente.'));
    await atualizar(exame.id).catch(() => undefined);
  } finally {
    imprimindo.value = null;
    await focarProxima();
  }
};

const imprimirEtiquetas = (exame: ExameParaImpressao) =>
  imprimir(`etiquetas-${exame.id}`, exame, { tipo: 'etiquetas', exame, amostras: exame.amostras }, () =>
    registrarImpressaoDoExame(exame.id, 'ETIQUETA'),
  );

const imprimirFicha = (exame: ExameParaImpressao) =>
  imprimir(`ficha-${exame.id}`, exame, { tipo: 'ficha', exame }, () => registrarImpressaoDoExame(exame.id, 'FICHA'));

const reimprimirAvulsa = () => {
  const [id, numero] = avulsa.value.split(':').map(Number);
  const exame = exames.value.find((item) => item.id === id);
  const amostra = exame?.amostras.find((item) => item.numero_amostra === numero);
  if (!exame || !amostra) return;
  return imprimir(`avulsa-${exame.id}`, exame, { tipo: 'etiquetas', exame, amostras: [amostra] }, () =>
    registrarImpressaoDoExame(exame.id, 'ETIQUETA', amostra.numero_amostra),
  );
};

const focarProxima = async () => {
  await nextTick();
  campoProxima.value?.focus();
};

/** A próxima etiqueta lida abre direto a conferência. */
const lerProxima = async () => {
  const valor = proxima.value.trim();
  if (!valor) return;
  await router.push({ path: '/recebimento', query: { codigo: valor } });
};

onMounted(async () => {
  const ids = String(route.query.exames ?? '')
    .split(',')
    .map(Number)
    .filter((id) => Number.isInteger(id) && id > 0);
  try {
    exames.value = await Promise.all(ids.map(obterExameParaImpressao));
    const primeiro = exames.value[0];
    if (primeiro?.amostras.length) avulsa.value = `${primeiro.id}:${primeiro.amostras[0].numero_amostra}`;
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível carregar o recebimento.'));
  } finally {
    carregando.value = false;
  }
  await focarProxima();
});
</script>
