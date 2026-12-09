<template>
  <div class="space-y-4">
    <p class="text-sm text-gray-600">{{ descricao }}</p>

    <Card>
      <form class="flex flex-col gap-3 sm:flex-row sm:items-end" novalidate @submit.prevent="assumir(codigo)">
        <div class="flex-1">
          <label :for="`${prefixo}-leitura`" class="form-label">Ler etiqueta ou número interno</label>
          <input
            :id="`${prefixo}-leitura`"
            ref="campo"
            v-model="codigo"
            type="text"
            autocomplete="off"
            :placeholder="placeholder"
            :aria-invalid="erroLeitura ? 'true' : undefined"
            :aria-describedby="`${prefixo}-leitura-mensagem`"
            :class="erroLeitura ? 'border-2 border-paper-danger' : ''"
            class="form-control h-12 text-lg font-bold tracking-wider tabular-nums placeholder:text-sm placeholder:font-normal placeholder:tracking-normal"
            @input="erroLeitura = null"
          />
        </div>
        <Button type="submit" class="h-12 sm:w-36" :loading="assumindo !== null && assumindo === codigo">Assumir</Button>
      </form>
      <div :id="`${prefixo}-leitura-mensagem`" aria-live="polite">
        <Alert v-if="erroLeitura" variant="danger" class="mt-3">{{ erroLeitura }}</Alert>
      </div>
    </Card>

    <Card>
      <div class="flex flex-wrap items-end gap-3">
        <div class="min-w-64 flex-1">
          <label :for="`${prefixo}-busca`" class="form-label">Buscar na fila</label>
          <div class="relative">
            <MagnifyingGlassIcon class="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-gray-400" aria-hidden="true" />
            <input
              :id="`${prefixo}-busca`"
              v-model="busca"
              type="search"
              autocomplete="off"
              class="form-control pl-10"
              placeholder="Caso, AGHU, prontuário ou nome"
            />
          </div>
        </div>
        <div class="w-48">
          <label :for="`${prefixo}-situacao`" class="form-label">Situação</label>
          <SelectBusca :id="`${prefixo}-situacao`" v-model="situacaoSelecionada" :opcoes="opcoesSituacao" rotulo="Situação" />
        </div>
        <button
          type="button"
          :aria-pressed="somenteUrgentes"
          :class="
            somenteUrgentes
              ? 'border-paper-danger bg-paper-danger-soft text-paper-danger-strong'
              : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'
          "
          class="focus-ring inline-flex h-[38px] items-center gap-2 rounded-md border px-3 text-sm font-semibold transition active:scale-95"
          @click="somenteUrgentes = !somenteUrgentes"
        >
          <ExclamationTriangleIcon class="h-4 w-4" aria-hidden="true" />
          Somente urgentes
        </button>
        <p class="ml-auto flex h-[38px] items-center whitespace-nowrap text-sm text-gray-500" aria-live="polite">{{ contagem }}</p>
      </div>

      <div class="mt-4">
        <DataTable
          :headers="colunas"
          :items="linhas"
          :page-size="15"
          :loading="carregando"
          :highlight="(item) => item.urgente"
          :empty-text="filtrando ? 'Nenhum caso da fila atende à busca ou aos filtros.' : `Nenhum caso aguardando ${noSetor}.`"
        >
          <template #cell-numeroInterno="{ item }">
            <!-- flex-wrap: quando o selo não cabe ao lado do número, desce alinhado à esquerda, sem recuo. -->
            <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
              <router-link
                :to="rotaDoCaso(item.numeroInterno)"
                class="focus-ring whitespace-nowrap rounded font-bold text-paper-primary-strong underline-offset-2 hover:underline active:opacity-70"
              >
                {{ item.numeroInterno }}
              </router-link>
              <Badge v-if="item.urgente" variant="danger" size="sm">URGENTE</Badge>
              <Badge v-if="item.retorno" :variant="item.retorno.tipo === 'TECNICO' ? 'info' : 'warning'" size="sm"
                     :title="item.retorno.motivo ?? undefined">
                {{ item.retorno.rotulo }}
              </Badge>
            </div>
            <span class="block text-xs text-gray-500">AGHU {{ item.codigoSolicitacao }}</span>
            <span class="block whitespace-nowrap text-xs text-gray-500">
              Solicitado {{ formatarDataHora(item.dataSolicitacao) }}
            </span>
          </template>
          <template #cell-paciente="{ item }">
            <span class="block font-bold text-gray-800">{{ item.nomePaciente }}</span>
            <span class="block text-xs text-gray-500">Prontuário {{ item.prontuario }}</span>
          </template>
          <template #cell-material="{ item }">
            <span class="block max-w-56">{{ item.procedimento || 'Procedimento não informado' }}</span>
            <span class="block max-w-56 text-xs text-gray-500">
              {{ item.quantidadeAmostras }} {{ item.quantidadeAmostras === 1 ? 'amostra' : 'amostras' }}{{ item.materiais.length ? ` · ${item.materiais.join('; ')}` : '' }}
            </span>
          </template>
          <template #cell-situacao="{ item }">
            <Badge :variant="item.situacao === 'PENDENTE' ? 'warning' : 'info'" size="md">
              {{ item.situacao === 'PENDENTE' ? 'Aguardando chegada' : 'Em andamento' }}
            </Badge>
            <span class="mt-1 block text-xs text-gray-500">Na etapa há {{ tempoDecorrido(item.naEtapaDesde) }}</span>
            <span v-if="item.responsavel" class="block text-xs text-gray-500">
              {{ item.responsavel.nome }} · {{ formatarDataHora(item.iniciadaEm) }}
            </span>
          </template>
          <template #actions="{ item }">
            <Button
              v-if="item.situacao === 'EM_ANDAMENTO'"
              size="sm"
              variant="secondary"
              class="whitespace-nowrap"
              :aria-label="`Abrir a bancada do caso ${item.numeroInterno}`"
              @click="router.push(`${rotaBancada}/${item.numeroInterno}`)"
            >
              Abrir
            </Button>
            <Button
              v-if="item.situacao === 'PENDENTE'"
              size="sm"
              class="whitespace-nowrap"
              :loading="assumindo === item.numeroInterno"
              :aria-label="`Assumir o caso ${item.numeroInterno} na bancada`"
              @click="assumir(item.numeroInterno)"
            >
              Assumir
            </Button>
          </template>
        </DataTable>
      </div>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { ExclamationTriangleIcon, MagnifyingGlassIcon } from '@heroicons/vue/24/outline';
import { useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Alert from '../../Alert.vue';
import Badge from '../../Badge.vue';
import Button from '../../Button.vue';
import Card from '../../Card.vue';
import DataTable from '../../DataTable.vue';
import SelectBusca from '../../SelectBusca.vue';
import { formatarDataHora, tempoDecorrido } from '../../../helpers/formato';
import { rotaDoCaso } from '../../../helpers/rotas';
import { mensagemDeErro } from '../../../services/ap';
import type { ItemFilaMacroscopia, ResultadoChegadaMacroscopia, SituacaoFilaMacroscopia } from '../../../types/ap';

/**
 * Fila de uma bancada setorial (Macroscopia, Processamento): leitura da etiqueta, filtro por
 * situação e chegada. Cada setor injeta a própria store pelas props.
 */
const props = defineProps<{
  /** Prefixo dos ids dos campos (`macro`, `proc`). */
  prefixo: string;
  /** Setor com preposição, para as mensagens: "a Macroscopia", "o Processamento". */
  noSetor: string;
  descricao: string;
  placeholder: string;
  /** Rota base da bancada do caso (ex.: `/macroscopia`). */
  rotaBancada: string;
  itens: ItemFilaMacroscopia[];
  carregando: boolean;
  situacao: SituacaoFilaMacroscopia;
  carregar: () => Promise<void>;
  registrarChegada: (codigo: string) => Promise<ResultadoChegadaMacroscopia>;
}>();
const emit = defineEmits<{ (e: 'update:situacao', valor: SituacaoFilaMacroscopia): void }>();

const toast = useToast();
const router = useRouter();

const campo = ref<HTMLInputElement | null>(null);
const codigo = ref('');
const erroLeitura = ref<string | null>(null);
/** Código ou número interno em processamento (desabilita o botão correspondente). */
const assumindo = ref<string | null>(null);

const opcoesSituacao: { valor: SituacaoFilaMacroscopia; rotulo: string }[] = [
  { valor: 'TODAS', rotulo: 'Todas' },
  { valor: 'PENDENTE', rotulo: 'Aguardando chegada' },
  { valor: 'EM_ANDAMENTO', rotulo: 'Em andamento' },
];

const situacaoSelecionada = computed<SituacaoFilaMacroscopia>({
  get: () => props.situacao,
  set: (valor) => emit('update:situacao', valor),
});

const colunas = [
  { text: 'Caso', value: 'numeroInterno' },
  { text: 'Paciente', value: 'paciente' },
  { text: 'Procedimento / material', value: 'material' },
  { text: 'Situação na etapa', value: 'situacao' },
];

/** Filtros locais sobre a fila já carregada; a ordem do servidor (urgentes no topo) é mantida. */
const busca = ref('');
const somenteUrgentes = ref(false);
const filtrando = computed(() => busca.value.trim() !== '' || somenteUrgentes.value);

const filtrados = computed(() => {
  const termo = busca.value.trim().toUpperCase();
  return props.itens.filter((item) => {
    if (somenteUrgentes.value && !item.urgente) return false;
    if (!termo) return true;
    const alvo = [item.numeroInterno, item.codigoSolicitacao, item.prontuario, item.nomePaciente];
    return alvo.some((valor) => String(valor ?? '').toUpperCase().includes(termo));
  });
});

const contagem = computed(() => {
  const total = `${props.itens.length} ${props.itens.length === 1 ? 'caso' : 'casos'}`;
  return filtrando.value ? `${filtrados.value.length} de ${total}` : total;
});

const linhas = computed(() => filtrados.value.map((item) => ({ ...item, id: item.numeroInterno })));

async function atualizar(): Promise<void> {
  try {
    await props.carregar();
  } catch (erro) {
    toast.error(mensagemDeErro(erro, `Não foi possível carregar a fila d${props.noSetor}.`));
  }
}

/** Registra a chegada pela leitura ou pela fila; repetir a leitura não duplica o registro. */
async function assumir(valor: string): Promise<void> {
  const leitura = valor.trim();
  if (!leitura) {
    erroLeitura.value = 'Leia a etiqueta ou digite o número interno do caso.';
    campo.value?.focus();
    return;
  }
  assumindo.value = valor;
  try {
    const resultado = await props.registrarChegada(leitura);
    const numero = resultado.caso.numeroInterno;
    if (resultado.registrada) {
      toast.success(`Caso ${numero} assumido na bancada.`);
    } else {
      toast.info(`O caso ${numero} já está em andamento com ${resultado.assumidoPor?.nome ?? 'outro profissional'}.`);
    }
    codigo.value = '';
    await router.push(`${props.rotaBancada}/${numero}`);
  } catch (erro) {
    erroLeitura.value = mensagemDeErro(erro);
  } finally {
    assumindo.value = null;
    campo.value?.focus();
  }
}

watch(() => props.situacao, atualizar);
onMounted(() => {
  atualizar();
  campo.value?.focus();
});
</script>
