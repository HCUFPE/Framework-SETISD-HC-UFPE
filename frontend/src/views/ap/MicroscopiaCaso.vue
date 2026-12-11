<template>
  <div class="space-y-4">
    <router-link to="/microscopia" class="focus-ring inline-flex items-center gap-1 rounded text-sm text-paper-primary-strong hover:underline">
      <ArrowLeftIcon class="h-4 w-4" aria-hidden="true" /> Fila da Microscopia
    </router-link>

    <LoadingIndicator v-if="store.carregando && !store.parecer" />
    <Alert v-else-if="store.erro" :variant="store.erro.tipo === 'negado' ? 'warning' : 'danger'" :title="tituloErro">
      <p>{{ store.erro.mensagem }}</p>
      <Button v-if="store.erro.tipo === 'indisponivel' || store.erro.tipo === 'erro'" class="mt-3" variant="secondary" size="sm" @click="recarregar">
        Tentar novamente
      </Button>
    </Alert>

    <template v-else-if="store.parecer && store.caso">
      <AvisoDevolucao :atual="atual" :versoes="store.parecer.versoes" />

      <Alert v-if="enviada" variant="success" title="Parecer enviado para revisão">
        Versão {{ enviada.versao }}, enviada por {{ enviada.autor?.nome }} em {{ formatarDataHora(enviada.registradoEm) }}.
        O caso aguarda a revisão do patologista.
      </Alert>

      <ContextoCasoMicroscopia :caso="store.caso" />

      <Card>
        <div class="flex flex-wrap items-baseline justify-between gap-2">
          <h3 class="text-lg font-bold text-gray-800">Parecer preliminar</h3>
          <span v-if="rascunho" class="text-sm text-gray-500" aria-live="polite">
            Rascunho salvo em {{ formatarDataHora(rascunho.registradoEm) }}
          </span>
        </div>

        <template v-if="editavel">
          <label for="parecer-texto" class="form-label mt-3">Texto do parecer *</label>
          <textarea id="parecer-texto" v-model="texto" rows="12" maxlength="20000" class="form-control text-sm"
                    placeholder="Descreva os achados microscópicos e a impressão diagnóstica." />
          <p class="mt-1 text-xs text-gray-500">
            O rascunho pode ficar incompleto. Para enviar à revisão, o texto não pode estar vazio.
          </p>
          <Alert v-if="erroAcao" variant="danger" class="mt-3">{{ erroAcao }}</Alert>
          <div class="mt-4 flex flex-wrap justify-end gap-3">
            <Button variant="secondary" :loading="ocupado === 'rascunho'" :disabled="ocupado !== null" @click="salvar">
              Salvar rascunho
            </Button>
            <Button :loading="ocupado === 'envio'" :disabled="ocupado !== null || !textoPreenchido" @click="enviar">
              Enviar para revisão
            </Button>
          </div>
        </template>

        <template v-else>
          <p v-if="atual?.texto" class="mt-3 whitespace-pre-line rounded-md border border-gray-200 bg-gray-50 p-4 text-sm text-gray-800">{{ atual.texto }}</p>
          <Alert v-if="motivoSomenteLeitura" variant="info" class="mt-3">{{ motivoSomenteLeitura }}</Alert>
        </template>
      </Card>

      <Card v-if="store.parecer.versoes.length">
        <h3 class="mb-3 text-lg font-bold text-gray-800">Versões do parecer</h3>
        <VersoesParecer :versoes="store.parecer.versoes" />
      </Card>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useToast } from 'vue-toastification';
import { ArrowLeftIcon } from '@heroicons/vue/24/outline';
import Alert from '../../components/Alert.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import LoadingIndicator from '../../components/LoadingIndicator.vue';
import AvisoDevolucao from '../../components/ap/parecer/AvisoDevolucao.vue';
import ContextoCasoMicroscopia from '../../components/ap/parecer/ContextoCasoMicroscopia.vue';
import VersoesParecer from '../../components/ap/parecer/VersoesParecer.vue';
import { STATUS_CASO } from '../../constants/ap';
import { formatarDataHora } from '../../helpers/formato';
import { mensagemDeErro } from '../../services/ap';
import { useAuthStore } from '../../stores/auth';
import { useParecerStore } from '../../stores/parecer';

const props = defineProps<{ numero: string }>();
const store = useParecerStore();
const authStore = useAuthStore();
const toast = useToast();

const texto = ref('');
const erroAcao = ref<string | null>(null);
/** Operação em andamento: `rascunho` ou `envio`. */
const ocupado = ref<'rascunho' | 'envio' | null>(null);

const tituloErro = computed(() => {
  switch (store.erro?.tipo) {
    case 'negado':
      return 'Acesso negado';
    case 'nao_encontrado':
      return 'Caso não encontrado';
    case 'indisponivel':
      return 'Servidor indisponível';
    default:
      return 'Não foi possível abrir o caso';
  }
});

const atual = computed(() => store.parecer?.atual ?? null);
const rascunho = computed(() => (atual.value?.status === 'RASCUNHO' ? atual.value : null));
const enviada = computed(() => (atual.value?.status === 'EM_REVISAO' ? atual.value : null));
const naMicroscopia = computed(
  () => store.parecer?.caso.status === 'EM_MICROSCOPIA' && store.parecer.caso.etapaAtual === 'MICROSCOPIA',
);
const podeRegistrar = computed(() => authStore.hasPermission('microscopia:registrar_parecer'));
/** Editável pelo residente com o caso na Microscopia e sem versão enviada ou aprovada. O servidor revalida. */
const editavel = computed(
  () => podeRegistrar.value && naMicroscopia.value && (!atual.value || ['RASCUNHO', 'DEVOLVIDO'].includes(atual.value.status)),
);
const textoPreenchido = computed(() => texto.value.trim().length > 0);

const motivoSomenteLeitura = computed(() => {
  if (enviada.value) return null;
  if (atual.value?.status === 'APROVADO') return 'Parecer aprovado: é o laudo do caso.';
  if (!podeRegistrar.value) {
    return atual.value ? 'Somente leitura: o parecer é escrito pelo residente.' : 'O residente ainda não escreveu o parecer deste caso.';
  }
  const status = store.parecer?.caso.status;
  return `O caso não está na Microscopia (situação: ${status ? STATUS_CASO[status]?.rotulo ?? status : 'desconhecida'}).`;
});

/** O editor começa com o texto atual; depois de uma devolução, com o texto da versão devolvida. */
function sincronizarTexto(): void {
  texto.value = atual.value?.texto ?? '';
}

async function recarregar(): Promise<void> {
  erroAcao.value = null;
  await store.abrir(props.numero);
  sincronizarTexto();
}

async function executar(tipo: 'rascunho' | 'envio'): Promise<void> {
  ocupado.value = tipo;
  erroAcao.value = null;
  try {
    if (tipo === 'rascunho') {
      await store.salvar(props.numero, texto.value);
      toast.success('Rascunho salvo.');
    } else {
      await store.enviar(props.numero, texto.value);
      toast.success(`Parecer do caso ${props.numero} enviado para revisão.`);
    }
    sincronizarTexto();
  } catch (erro) {
    erroAcao.value = mensagemDeErro(erro, tipo === 'rascunho' ? 'Não foi possível salvar o rascunho.' : 'Não foi possível enviar o parecer.');
  } finally {
    ocupado.value = null;
  }
}

const salvar = () => executar('rascunho');
const enviar = () => executar('envio');

watch(() => props.numero, recarregar, { immediate: true });
</script>
