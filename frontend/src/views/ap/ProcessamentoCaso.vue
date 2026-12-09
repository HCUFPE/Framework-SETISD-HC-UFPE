<template>
  <div class="space-y-4">
    <router-link to="/processamento" class="focus-ring inline-flex items-center gap-1 rounded text-sm text-paper-primary-strong hover:underline">
      <ArrowLeftIcon class="h-4 w-4" aria-hidden="true" /> Fila do Processamento
    </router-link>

    <LoadingIndicator v-if="carregando && !bancada" />
    <Alert v-else-if="erroCarga" variant="danger" title="Não foi possível abrir o caso">{{ erroCarga }}</Alert>

    <template v-else-if="bancada">
      <CabecalhoBancada :caso="bancada.caso" />

      <Alert v-if="bancada.ocorrencia?.status === 'PENDENTE'" variant="info" title="Caso aguardando chegada na bancada">
        <p>Assuma o caso para gerar as lâminas.</p>
        <Button size="sm" class="mt-2" :loading="assumindo" @click="assumir">Assumir na bancada</Button>
      </Alert>

      <Alert v-if="concluido && bancada.ultimaConclusao" variant="success" title="Processamento concluído">
        {{ bancada.ultimaConclusao.responsavelFim?.nome }} · {{ formatarDataHora(bancada.ultimaConclusao.concluidaEm) }}.
        Caso encaminhado à {{ ETAPAS[bancada.caso.etapaAtual ?? 'MICROSCOPIA'] ?? 'Microscopia' }}.
      </Alert>

      <!-- Dados vindos da macroscopia, somente leitura -->
      <Card>
        <h3 class="text-lg font-bold text-gray-800">Da macroscopia</h3>
        <dl v-if="bancada.macroscopia" class="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div><dt class="form-label">Rota de processamento</dt><dd class="font-bold">{{ rota }}</dd></div>
          <div><dt class="form-label">Tipo de material</dt><dd>{{ bancada.macroscopia.tipoMaterial || 'Não informado' }}</dd></div>
          <div><dt class="form-label">Sobra em fixador</dt><dd>{{ bancada.macroscopia.sobraEmFixador ? 'Sim' : 'Não' }}</dd></div>
          <div>
            <dt class="form-label">Macroscopia</dt>
            <dd>{{ bancada.macroscopia.responsavel.nome }} · {{ formatarDataHora(bancada.macroscopia.registradoEm) }}</dd>
          </div>
        </dl>
        <p v-else class="mt-2 text-sm text-gray-500">Não há registro de macroscopia concluído para este caso.</p>
      </Card>

      <Card>
        <div class="flex flex-wrap items-center gap-3">
          <!-- Totais na linha de base do título, à direita dele. -->
          <div class="flex flex-wrap items-baseline gap-x-3">
            <h3 class="text-lg font-bold text-gray-800">Lâminas por cassete *</h3>
            <span class="text-sm text-gray-500" aria-live="polite">{{ totais }}</span>
          </div>
          <Button v-if="bancada.editavel && bancada.cassetes.length" size="sm" variant="secondary" class="-my-0.5 ml-auto"
                  :loading="ocupado === 'sugeridas'" @click="gerarSugeridas">
            Gerar lâminas sugeridas
          </Button>
        </div>
        <p class="text-sm text-gray-500">
          Sugestão: uma H&amp;E por cassete e uma lâmina a mais para cada coloração especial anotada na macro.
        </p>
        <Alert v-if="!bancada.cassetes.length" variant="warning" class="mt-3">
          O caso não tem cassetes registrados na Macroscopia, então não há lâminas a gerar e o processamento não pode ser concluído.
          Confira o registro da macroscopia do caso.
        </Alert>

        <section v-for="cassete in bancada.cassetes" :key="cassete.codigo" class="mt-4 rounded-md border border-gray-200 bg-gray-50 p-3"
                 :aria-labelledby="`proc-cassete-${idDe(cassete.codigo)}`">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h4 :id="`proc-cassete-${idDe(cassete.codigo)}`" class="font-bold text-gray-800">Cassete {{ cassete.rotulo }}</h4>
            <span class="text-sm text-gray-600">{{ amostraDe(cassete.codigoAmostra) }}</span>
            <span v-if="textoFragmentos(cassete)" class="text-xs text-gray-500">{{ textoFragmentos(cassete) }}</span>
            <span v-if="cassete.coloracoesEspeciais.length" class="text-xs font-bold text-paper-primary-strong">
              Macro pediu: {{ cassete.coloracoesEspeciais.map(nomeColoracao).join(', ') }}
            </span>
          </div>

          <ul v-if="laminasDe(cassete.codigo).length" class="mt-3 flex flex-wrap gap-2">
            <li v-for="lamina in laminasDe(cassete.codigo)" :key="lamina.codigo"
                class="inline-flex items-center gap-2 rounded-md border border-gray-200 bg-white px-3 py-1.5 text-sm">
              <RectangleStackIcon class="h-4 w-4 text-gray-500" aria-hidden="true" />
              <span class="font-bold tabular-nums">{{ lamina.rotulo }}</span>
              <span>{{ nomeColoracao(lamina.coloracao) }}</span>
              <button v-if="bancada.editavel" type="button" class="focus-ring rounded-full text-gray-500 hover:text-paper-danger-strong"
                      :aria-label="`Remover a lâmina ${lamina.rotulo} (${nomeColoracao(lamina.coloracao)})`"
                      :disabled="ocupado !== null" @click="remover(lamina.codigo)">
                <XMarkIcon class="h-4 w-4" aria-hidden="true" />
              </button>
            </li>
          </ul>
          <p v-else class="mt-2 text-sm" :class="tentouConcluir ? 'font-bold text-paper-danger-strong' : 'text-gray-500'">
            Nenhuma lâmina gerada para este cassete.
          </p>

          <div v-if="bancada.editavel" class="mt-3 w-64">
            <SelectBusca :id="`proc-lamina-${idDe(cassete.codigo)}`" :model-value="null" :opcoes="opcoesColoracao"
                         :rotulo="`Acrescentar lâmina ao cassete ${cassete.rotulo}`" placeholder="Acrescentar lâmina"
                         :disabled="ocupado !== null" @update:model-value="(valor) => acrescentar(cassete.codigo, String(valor))" />
          </div>
        </section>
      </Card>

      <Alert v-if="erroAcao" variant="danger">{{ erroAcao }}</Alert>

      <div v-if="bancada.editavel" class="flex justify-end">
        <Button v-if="authStore.hasPermission('processamento:concluir')" :loading="ocupado === 'conclusao'"
                :disabled="!bancada.cassetes.length" @click="concluir">
          Concluir e encaminhar à Microscopia
        </Button>
      </div>

      <Alert v-else-if="!concluido && bancada.ocorrencia?.status !== 'PENDENTE'" variant="warning">
        O caso não está disponível para registro no Processamento (situação: {{ STATUS_CASO[bancada.caso.status]?.rotulo ?? bancada.caso.status }}).
      </Alert>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useToast } from 'vue-toastification';
import { ArrowLeftIcon, RectangleStackIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import Alert from '../../components/Alert.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import LoadingIndicator from '../../components/LoadingIndicator.vue';
import SelectBusca from '../../components/SelectBusca.vue';
import CabecalhoBancada from '../../components/ap/bancada/CabecalhoBancada.vue';
import { ETAPAS, STATUS_CASO } from '../../constants/ap';
import { formatarDataHora } from '../../helpers/formato';
import { rotuloAmostra, textoFragmentos } from '../../helpers/laudoMacroscopia';
import { mensagemDeErro } from '../../services/ap';
import { useAuthStore } from '../../stores/auth';
import { useProcessamentoStore } from '../../stores/processamento';

const props = defineProps<{ numero: string }>();

const store = useProcessamentoStore();
const authStore = useAuthStore();
const toast = useToast();

const carregando = ref(false);
const erroCarga = ref<string | null>(null);
const erroAcao = ref<string | null>(null);
const assumindo = ref(false);
/** Operação em andamento: `sugeridas`, `conclusao` ou o código do cassete/lâmina. */
const ocupado = ref<string | null>(null);
/** Depois da 1ª tentativa de concluir, os cassetes sem lâmina ficam destacados. */
const tentouConcluir = ref(false);

const bancada = computed(() => store.bancada);
const concluido = computed(() => !bancada.value?.ocorrencia && !!bancada.value?.ultimaConclusao);
const nomes = computed(() => Object.fromEntries((bancada.value?.catalogoColoracoes ?? []).map((item) => [item.codigo, item.nome])));
const opcoesColoracao = computed(() => (bancada.value?.catalogoColoracoes ?? []).map((item) => ({ valor: item.codigo, rotulo: item.nome })));
const ROTULOS_ROTA = { HISTOTECNICO: 'Histotécnico', MANUAL: 'Manual' } as const;
const rota = computed(() => {
  const valor = bancada.value?.macroscopia?.rotaProcessamento;
  return valor ? ROTULOS_ROTA[valor] : 'Não informada';
});
const totais = computed(() => {
  const laminas = bancada.value?.laminas.length ?? 0;
  const cassetes = bancada.value?.cassetes.length ?? 0;
  return `${laminas} lâmina(s) · ${cassetes} cassete(s)`;
});

const nomeColoracao = (codigo: string): string => nomes.value[codigo] ?? codigo;
const idDe = (codigo: string): string => codigo.replace(/[^A-Za-z0-9]/g, '-');
const laminasDe = (codigoCassete: string) => (bancada.value?.laminas ?? []).filter((item) => item.codigoCassete === codigoCassete);
function amostraDe(codigoAmostra: string): string {
  const amostra = bancada.value?.amostras.find((item) => item.codigoAmostra === codigoAmostra);
  return amostra ? rotuloAmostra(amostra) : '';
}

async function recarregar(): Promise<void> {
  carregando.value = true;
  erroCarga.value = null;
  erroAcao.value = null;
  tentouConcluir.value = false;
  try {
    await store.abrirBancada(props.numero);
  } catch (erro) {
    erroCarga.value = mensagemDeErro(erro);
  } finally {
    carregando.value = false;
  }
}

async function executar(chave: string, acao: () => Promise<unknown>): Promise<boolean> {
  ocupado.value = chave;
  erroAcao.value = null;
  try {
    await acao();
    return true;
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível alterar as lâminas.'));
    return false;
  } finally {
    ocupado.value = null;
  }
}

async function assumir(): Promise<void> {
  assumindo.value = true;
  try {
    await store.registrarChegada(props.numero);
    await recarregar();
  } catch (erro) {
    erroAcao.value = mensagemDeErro(erro);
  } finally {
    assumindo.value = false;
  }
}

function gerarSugeridas(): void {
  void executar('sugeridas', async () => {
    const { criadas } = await store.gerarLaminasSugeridas(props.numero);
    if (!criadas) toast.info('Todos os cassetes já têm lâmina.');
  });
}

function acrescentar(codigoCassete: string, coloracao: string): void {
  void executar(codigoCassete, () => store.criarLamina({ numeroInterno: props.numero, codigoCassete, coloracao }));
}

function remover(codigo: string): void {
  void executar(codigo, () => store.removerLamina(props.numero, codigo));
}

/** O servidor é a referência; a checagem local só destaca os cassetes sem lâmina. */
async function concluir(): Promise<void> {
  tentouConcluir.value = true;
  const semLamina = (bancada.value?.cassetes ?? []).filter((cassete) => !laminasDe(cassete.codigo).length);
  if (semLamina.length) {
    erroAcao.value = semLamina.map((cassete) => `Gere ao menos uma lâmina do cassete ${cassete.rotulo}.`).join(' ');
    return;
  }
  ocupado.value = 'conclusao';
  erroAcao.value = null;
  try {
    await store.concluir(props.numero);
    toast.success(`Processamento do caso ${props.numero} concluído. Encaminhado à Microscopia.`);
  } catch (erro) {
    erroAcao.value = mensagemDeErro(erro);
  } finally {
    ocupado.value = null;
  }
}

watch(() => props.numero, recarregar, { immediate: true });
</script>
