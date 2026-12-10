<template>
  <div class="space-y-4">
    <router-link to="/aprovacao" class="focus-ring inline-flex items-center gap-1 rounded text-sm text-paper-primary-strong hover:underline">
      <ArrowLeftIcon class="h-4 w-4" aria-hidden="true" /> Fila de aprovação
    </router-link>

    <LoadingIndicator v-if="store.carregando && !store.parecer" />
    <Alert v-else-if="store.erro" :variant="store.erro.tipo === 'negado' ? 'warning' : 'danger'" :title="tituloErro">
      <p>{{ store.erro.mensagem }}</p>
      <Button v-if="store.erro.tipo === 'indisponivel' || store.erro.tipo === 'erro'" class="mt-3" variant="secondary" size="sm" @click="recarregar">
        Tentar novamente
      </Button>
    </Alert>

    <template v-else-if="store.parecer && store.caso">
      <Alert v-if="concluido" variant="success" title="Laudo concluído">
        <p>
          Parecer aprovado por {{ aprovada?.revisadoPor?.nome }} em {{ formatarDataHora(aprovada?.revisadoEm) }}. O caso está
          "Laudo concluído" e segue para o Arquivo. A liberação oficial no AGHU continua sendo feita pelo patologista, no AGHU.
        </p>
        <router-link :to="rotaDoCaso(numero, { aba: 'laudo' })" class="mt-2 inline-block font-bold text-paper-primary-strong hover:underline">
          Ver o laudo no detalhe do caso
        </router-link>
      </Alert>

      <ContextoCasoMicroscopia :caso="store.caso" />

      <Card>
        <div class="flex flex-wrap items-baseline justify-between gap-2">
          <h3 class="text-lg font-bold text-gray-800">Parecer preliminar</h3>
          <span v-if="emRevisao" class="text-sm text-gray-500">
            Versão {{ emRevisao.versao }} · enviada por {{ emRevisao.autor?.nome }} em {{ formatarDataHora(emRevisao.registradoEm) }}
          </span>
        </div>

        <template v-if="podeRevisar && emRevisao">
          <p class="mt-3 whitespace-pre-line rounded-md border border-gray-200 bg-gray-50 p-4 text-sm text-gray-800">{{ emRevisao.texto }}</p>
          <Alert v-if="erroAcao" variant="danger" class="mt-3">{{ erroAcao }}</Alert>
          <div class="mt-4 flex flex-wrap justify-end gap-3">
            <Button variant="secondary" :disabled="ocupado" @click="abrirDevolucao">Devolver</Button>
            <Button variant="success" :disabled="ocupado" @click="confirmandoAprovacao = true">Aprovar e concluir</Button>
          </div>
        </template>
        <Alert v-else-if="!concluido" variant="info" class="mt-3">{{ situacao }}</Alert>
      </Card>

      <Card>
        <h3 class="mb-3 text-lg font-bold text-gray-800">Versões do parecer</h3>
        <VersoesParecer :versoes="store.parecer.versoes" />
      </Card>
    </template>

    <!-- Confirmação da aprovação: conclui o caso (D-008). -->
    <Modal :show="confirmandoAprovacao" size="md" :close-on-backdrop="false" @close="confirmandoAprovacao = false">
      <template #header>Aprovar e concluir o caso {{ numero }}?</template>
      <p class="text-sm text-gray-700">
        O parecer passa a ser o laudo e o caso fica <strong>Laudo concluído</strong>, seguindo para o Arquivo.
        Isso <strong>não</strong> libera o laudo no AGHU.
      </p>
      <Alert v-if="erroAcao" variant="danger" class="mt-3">{{ erroAcao }}</Alert>
      <template #footer>
        <Button variant="secondary" :disabled="ocupado" @click="confirmandoAprovacao = false">Voltar</Button>
        <Button variant="success" :loading="ocupado" @click="aprovar">Aprovar e concluir</Button>
      </template>
    </Modal>

    <!-- Devolução: motivo obrigatório (D-003); a validação final é do servidor (422). -->
    <Modal :show="devolvendo" size="lg" :close-on-backdrop="false" @close="devolvendo = false">
      <template #header>Devolver o parecer para ajustes</template>
      <form id="form-devolucao-parecer" class="space-y-3" novalidate @submit.prevent="devolver">
        <div>
          <label for="devolucao-motivo" class="form-label">Motivo da devolução *</label>
          <textarea id="devolucao-motivo" v-model="motivo" rows="5" maxlength="4000" class="form-control text-sm"
                    :aria-invalid="erroMotivo ? 'true' : undefined" placeholder="O que o residente precisa ajustar" />
          <p v-if="erroMotivo" class="mt-1 text-sm text-paper-danger-strong">{{ erroMotivo }}</p>
        </div>
        <p class="text-sm text-gray-600">O caso volta à fila da Microscopia, e a versão devolvida fica guardada com o motivo.</p>
        <Alert v-if="erroAcao" variant="danger">{{ erroAcao }}</Alert>
      </form>
      <template #footer>
        <Button variant="secondary" :disabled="ocupado" @click="devolvendo = false">Voltar</Button>
        <Button type="submit" form="form-devolucao-parecer" :loading="ocupado">Devolver ao residente</Button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import { ArrowLeftIcon } from '@heroicons/vue/24/outline';
import Alert from '../../components/Alert.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import LoadingIndicator from '../../components/LoadingIndicator.vue';
import Modal from '../../components/Modal.vue';
import ContextoCasoMicroscopia from '../../components/ap/parecer/ContextoCasoMicroscopia.vue';
import VersoesParecer from '../../components/ap/parecer/VersoesParecer.vue';
import { STATUS_CASO } from '../../constants/ap';
import { formatarDataHora } from '../../helpers/formato';
import { rotaDoCaso } from '../../helpers/rotas';
import { mensagemDeErro } from '../../services/ap';
import { useParecerStore } from '../../stores/parecer';

const props = defineProps<{ numero: string }>();
const store = useParecerStore();
const router = useRouter();
const toast = useToast();

const ocupado = ref(false);
const erroAcao = ref<string | null>(null);
const confirmandoAprovacao = ref(false);
const devolvendo = ref(false);
const motivo = ref('');
const erroMotivo = ref<string | null>(null);

const tituloErro = computed(() => {
  switch (store.erro?.tipo) {
    case 'negado':
      return 'Acesso negado';
    case 'nao_encontrado':
      return 'Caso não encontrado';
    case 'indisponivel':
      return 'Servidor indisponível';
    default:
      return 'Não foi possível abrir o parecer';
  }
});

const atual = computed(() => store.parecer?.atual ?? null);
const emRevisao = computed(() => (atual.value?.status === 'EM_REVISAO' ? atual.value : null));
const aprovada = computed(() => (atual.value?.status === 'APROVADO' ? atual.value : null));
const concluido = computed(() => store.parecer?.caso.status === 'LAUDO_CONCLUIDO' && !!aprovada.value);
/** Os botões só aparecem com o caso aguardando aprovação e uma versão em revisão; o servidor revalida. */
const podeRevisar = computed(() => store.parecer?.caso.status === 'AGUARDANDO_APROVACAO');

/** Por que não há o que revisar (já revisado, devolvido ou ainda na microscopia). */
const situacao = computed(() => {
  const status = store.parecer?.caso.status;
  if (atual.value?.status === 'DEVOLVIDO' || status === 'EM_MICROSCOPIA') {
    return 'O parecer está com o residente (devolvido para ajustes ou ainda não enviado).';
  }
  const rotulo = status ? STATUS_CASO[status]?.rotulo ?? status : 'desconhecida';
  return `Não há parecer aguardando revisão neste caso (situação: ${rotulo}).`;
});

async function recarregar(): Promise<void> {
  erroAcao.value = null;
  await store.abrir(props.numero);
}

function abrirDevolucao(): void {
  motivo.value = '';
  erroMotivo.value = null;
  erroAcao.value = null;
  devolvendo.value = true;
}

async function aprovar(): Promise<void> {
  ocupado.value = true;
  erroAcao.value = null;
  try {
    await store.aprovar(props.numero);
    confirmandoAprovacao.value = false;
    toast.success(`Caso ${props.numero} concluído: laudo aprovado.`);
  } catch (erro) {
    erroAcao.value = mensagemDeErro(erro, 'Não foi possível aprovar o parecer.');
  } finally {
    ocupado.value = false;
  }
}

async function devolver(): Promise<void> {
  erroMotivo.value = motivo.value.trim() ? null : 'Informe o motivo da devolução.';
  if (erroMotivo.value) return;
  ocupado.value = true;
  erroAcao.value = null;
  try {
    await store.devolver(props.numero, motivo.value);
    devolvendo.value = false;
    toast.success(`Parecer do caso ${props.numero} devolvido ao residente.`);
    await router.push('/aprovacao');
  } catch (erro) {
    erroAcao.value = mensagemDeErro(erro, 'Não foi possível devolver o parecer.');
  } finally {
    ocupado.value = false;
  }
}

watch(() => props.numero, recarregar, { immediate: true });
</script>
