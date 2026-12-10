<template>
  <div class="space-y-4">
    <p class="text-sm text-gray-600">
      Exames de imuno-histoquímica (IHQ) ativos na bancada, ordenados por urgência e data de recebimento.
    </p>

    <LeituraChegada
      ref="componenteLeitura"
      v-model="codigo"
      v-model:erro="erroLeitura"
      prefixo="ihq"
      rotulo="Ler etiqueta ou código interno"
      placeholder="Código da IHQ (ex.: IH-0003/26), caso de origem, bloco ou etiqueta AGHU"
      :carregando="assumindo !== null && assumindo === codigo"
      @assumir="assumir"
    />

    <Card>
      <div class="flex flex-wrap items-end gap-3">
        <div class="w-full min-w-0 flex-1 sm:w-auto sm:min-w-64">
          <label for="ihq-busca" class="form-label">Buscar na fila</label>
          <div class="relative">
            <MagnifyingGlassIcon
              class="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-gray-400"
              aria-hidden="true"
            />
            <input
              id="ihq-busca"
              v-model="store.busca"
              type="search"
              autocomplete="off"
              class="form-control pl-10"
              placeholder="IHQ, caso de origem, AGHU, prontuário, paciente ou anticorpo"
            />
          </div>
        </div>
        <div class="w-full sm:w-56">
          <label for="ihq-situacao" class="form-label">Situação</label>
          <SelectBusca
            id="ihq-situacao"
            v-model="store.situacao"
            :opcoes="opcoesSituacao"
            rotulo="Situação"
          />
        </div>
        <button
          type="button"
          :aria-pressed="store.somenteUrgentes"
          :class="
            store.somenteUrgentes
              ? 'border-paper-danger bg-paper-danger-soft text-paper-danger-strong'
              : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'
          "
          class="focus-ring inline-flex h-[38px] items-center gap-2 rounded-md border px-3 text-sm font-semibold transition active:scale-95"
          @click="store.somenteUrgentes = !store.somenteUrgentes"
        >
          <ExclamationTriangleIcon class="h-4 w-4" aria-hidden="true" />
          Somente urgentes
        </button>
        <p class="flex h-[38px] items-center whitespace-nowrap text-sm text-gray-500 sm:ml-auto" aria-live="polite">
          {{ contagem }}
        </p>
      </div>

      <div class="mt-4">
        <DataTable
          :headers="colunas"
          :items="linhas"
          :page-size="15"
          :loading="store.carregando"
          :highlight="(item) => item.urgente"
          :empty-text="
            filtrando
              ? 'Nenhum exame de IHQ atende à busca ou aos filtros.'
              : 'Nenhum exame de IHQ ativo na fila no momento.'
          "
        >
          <template #cell-codigoInternoIhq="{ item }">
            <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
              <span class="whitespace-nowrap font-bold text-gray-900 tabular-nums">
                {{ item.codigoInternoIhq }}
              </span>
              <Badge v-if="item.urgente" variant="danger" size="sm">URGENTE</Badge>
              <Badge
                v-if="item.retorno"
                :variant="item.retorno.tipo === 'TECNICO' ? 'info' : 'warning'"
                size="sm"
                :title="item.retorno.motivo ?? undefined"
              >
                {{ item.retorno.rotulo }}
              </Badge>
            </div>
            <span class="block text-xs text-gray-500">
              Caso
              <router-link
                :to="rotaDoCaso(item.casoNumero, { aba: 'ihq' })"
                class="focus-ring rounded font-semibold text-paper-primary-strong underline-offset-2 hover:underline active:opacity-70"
              >
                {{ item.casoNumero }}
              </router-link>
              · AGHU {{ item.solicitacaoAghuCodigo }}
            </span>
            <span class="block whitespace-nowrap text-xs text-gray-500">
              Recebida {{ formatarDataHora(item.recebidaEm) }}
            </span>
          </template>

          <template #cell-paciente="{ item }">
            <span class="block font-bold text-gray-800">{{ item.nomePaciente }}</span>
            <span class="block text-xs text-gray-500">Prontuário {{ item.prontuario }}</span>
          </template>

          <template #cell-material="{ item }">
            <span class="block max-w-56">{{ item.procedimento || 'Procedimento não informado' }}</span>
            <div class="mt-1 flex flex-wrap items-center gap-1.5">
              <Badge v-if="!item.possuiBlocos" variant="warning" size="sm">Aguardando blocos do HP</Badge>
              <span v-else class="text-xs text-gray-600">
                {{ item.quantidadeBlocos }} {{ item.quantidadeBlocos === 1 ? 'bloco disponível' : 'blocos disponíveis' }}
              </span>
              <span v-if="item.quantidadeRodadas > 0" class="text-xs text-gray-500">
                · {{ item.quantidadeRodadas }} {{ item.quantidadeRodadas === 1 ? 'rodada' : 'rodadas' }}
              </span>
            </div>
            <span v-if="item.anticorpos.length" class="mt-0.5 block max-w-56 text-xs text-gray-500">
              {{ item.anticorpos.join(', ') }}
            </span>
          </template>

          <template #cell-status="{ item }">
            <Badge :variant="STATUS_EXAME_IHQ[item.status].variante" size="md">
              {{ STATUS_EXAME_IHQ[item.status].rotulo }}
            </Badge>
            <span v-if="item.diasAguardandoExterno !== null" class="mt-1 block text-xs text-gray-500">
              No laboratório externo há {{ item.diasAguardandoExterno }}
              {{ item.diasAguardandoExterno === 1 ? 'dia' : 'dias' }}
            </span>
            <span v-else class="mt-1 block text-xs text-gray-500">Na fila há {{ tempoDecorrido(item.recebidaEm) }}</span>
            <span v-if="item.laboratorioExterno" class="block text-xs text-gray-500">
              {{ item.laboratorioExterno }}
            </span>
            <span v-if="item.responsavel" class="block text-xs text-gray-500">
              {{ item.responsavel.nome }}<template v-if="item.iniciadaEm"> · {{ formatarDataHora(item.iniciadaEm) }}</template>
            </span>
          </template>

          <template #actions="{ item }">
            <Button
              v-if="item.status === 'SOLICITADA'"
              size="sm"
              class="whitespace-nowrap"
              :loading="assumindo === item.codigoInternoIhq"
              :aria-label="`Assumir o exame ${item.codigoInternoIhq} na bancada`"
              @click="assumir(item.codigoInternoIhq)"
            >
              Assumir
            </Button>
            <Button
              v-else
              size="sm"
              variant="secondary"
              class="whitespace-nowrap"
              :aria-label="`Abrir a bancada do exame ${item.codigoInternoIhq}`"
              @click="router.push(`/ihq/${item.codigoInternoIhq}`)"
            >
              Abrir
            </Button>
          </template>
        </DataTable>
      </div>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { ExclamationTriangleIcon, MagnifyingGlassIcon } from '@heroicons/vue/24/outline';
import { useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Badge from '../../components/Badge.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import DataTable from '../../components/DataTable.vue';
import SelectBusca from '../../components/SelectBusca.vue';
import LeituraChegada from '../../components/ap/fila/LeituraChegada.vue';
import { STATUS_EXAME_IHQ } from '../../constants/ap';
import { formatarDataHora, tempoDecorrido } from '../../helpers/formato';
import { rotaDoCaso } from '../../helpers/rotas';
import { mensagemDeErro } from '../../services/ap';
import { useIhqStore } from '../../stores/ihq';
import type { SituacaoFilaIhq } from '../../types/ap';

const toast = useToast();
const router = useRouter();
const store = useIhqStore();

const componenteLeitura = ref<InstanceType<typeof LeituraChegada> | null>(null);
const codigo = ref('');
const erroLeitura = ref<string | null>(null);
const assumindo = ref<string | null>(null);

const SITUACOES_ATIVAS = ['SOLICITADA', 'EM_EXECUCAO_INTERNA', 'AGUARDANDO_EXTERNO', 'RESULTADO_RECEBIDO'] as const;
const opcoesSituacao: { valor: SituacaoFilaIhq; rotulo: string }[] = [
  { valor: 'TODAS', rotulo: 'Todas' },
  ...SITUACOES_ATIVAS.map((valor) => ({ valor, rotulo: STATUS_EXAME_IHQ[valor].rotulo })),
];

const colunas = [
  { text: 'Exame IHQ', value: 'codigoInternoIhq' },
  { text: 'Paciente', value: 'paciente' },
  { text: 'Material / blocos', value: 'material' },
  { text: 'Situação', value: 'status' },
];

const filtrando = computed(
  () => store.busca.trim() !== '' || store.somenteUrgentes || store.situacao !== 'TODAS',
);

const contagem = computed(() => {
  const n = store.fila.length;
  return `${n} ${n === 1 ? 'exame' : 'exames'}`;
});

const linhas = computed(() =>
  store.fila.map((item) => ({ ...item, id: item.codigoInternoIhq })),
);

async function atualizar(): Promise<void> {
  try {
    await store.carregarFila();
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível carregar a fila da IHQ.'));
  }
}

async function assumir(valor: string): Promise<void> {
  const leitura = valor.trim();
  if (!leitura) {
    erroLeitura.value = 'Leia a etiqueta ou digite o código interno da IHQ.';
    componenteLeitura.value?.focar();
    return;
  }
  assumindo.value = valor;
  erroLeitura.value = null;
  try {
    const resultado = await store.registrarChegada(leitura);
    const codigoIhq = resultado.exame.codigoInternoIhq;
    if (resultado.registrada) {
      toast.success(`Exame ${codigoIhq} assumido na bancada da IHQ.`);
    } else {
      toast.info(
        `O exame ${codigoIhq} já está em andamento${resultado.assumidoPor?.nome ? ` com ${resultado.assumidoPor.nome}` : ''}.`,
      );
    }
    codigo.value = '';
    await router.push(`/ihq/${codigoIhq}`);
  } catch (erro) {
    erroLeitura.value = mensagemDeErro(erro);
  } finally {
    assumindo.value = null;
    componenteLeitura.value?.focar();
  }
}

let temporizadorBusca: ReturnType<typeof setTimeout> | null = null;
watch(() => [store.situacao, store.somenteUrgentes], atualizar);
watch(
  () => store.busca,
  () => {
    if (temporizadorBusca) clearTimeout(temporizadorBusca);
    temporizadorBusca = setTimeout(atualizar, 250);
  },
);

onMounted(() => {
  atualizar();
  componenteLeitura.value?.focar();
});

onUnmounted(() => {
  if (temporizadorBusca) clearTimeout(temporizadorBusca);
});
</script>
