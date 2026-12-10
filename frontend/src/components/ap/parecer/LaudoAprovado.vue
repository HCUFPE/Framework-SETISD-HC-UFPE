<template>
  <div class="mb-4">
    <p v-if="carregando" class="text-sm text-gray-500" role="status">Carregando o laudo...</p>
    <Alert v-else-if="erro" variant="danger" title="Não foi possível carregar o laudo">
      <p>{{ erro }}</p>
      <Button class="mt-2" variant="secondary" size="sm" @click="carregar">Tentar novamente</Button>
    </Alert>

    <section v-else-if="aprovado" class="rounded-lg border border-paper-success/40 bg-paper-success-soft/40 p-4" aria-labelledby="laudo-aprovado-titulo">
      <div class="flex flex-wrap items-center gap-2">
        <h3 id="laudo-aprovado-titulo" class="text-lg font-bold text-gray-800">Laudo</h3>
        <Badge variant="success" size="sm">Aprovado</Badge>
      </div>
      <p class="mt-1 text-sm text-gray-700">
        Aprovado por <strong>{{ aprovado.revisadoPor?.nome ?? 'patologista' }}</strong> em {{ formatarDataHora(aprovado.revisadoEm) }}.
        Parecer preliminar de {{ aprovado.autor?.nome ?? 'residente não informado' }} (versão {{ aprovado.versao }}).
      </p>
      <p class="mt-3 whitespace-pre-line rounded-md border border-gray-200 bg-white p-4 text-sm text-gray-800">{{ aprovado.texto }}</p>
      <p class="mt-2 text-xs text-gray-500">A liberação oficial no AGHU é feita pelo patologista, diretamente no AGHU.</p>
    </section>

    <Alert v-else-if="statusCaso === 'LAUDO_CONCLUIDO' && !podeConsultar" variant="info" title="Laudo concluído">
      O texto do laudo é consultado pela equipe da Microscopia.
    </Alert>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import Alert from '../../Alert.vue';
import Badge from '../../Badge.vue';
import Button from '../../Button.vue';
import { formatarDataHora } from '../../../helpers/formato';
import { mensagemDeErro, microscopiaService } from '../../../services/ap';
import { useAuthStore } from '../../../stores/auth';
import type { StatusCaso, TipoExame, VersaoParecer } from '../../../types/ap';

/** Laudo do caso HP: o parecer aprovado pelo patologista (D-008), com aprovador e data/hora. */
const props = defineProps<{ numeroInterno: string; tipoExame: TipoExame; statusCaso: StatusCaso }>();

const authStore = useAuthStore();
const podeConsultar = computed(() => authStore.hasPermission('microscopia:consultar'));

const aprovado = ref<VersaoParecer | null>(null);
const carregando = ref(false);
const erro = ref<string | null>(null);

async function carregar(): Promise<void> {
  aprovado.value = null;
  erro.value = null;
  // O parecer só existe no fluxo HP, e a API exige microscopia:consultar.
  if (props.tipoExame !== 'HP' || !podeConsultar.value) return;
  carregando.value = true;
  try {
    const parecer = await microscopiaService.obterParecer(props.numeroInterno);
    aprovado.value = parecer.versoes.find((versao) => versao.status === 'APROVADO') ?? null;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Tente novamente em instantes.');
  } finally {
    carregando.value = false;
  }
}

watch(() => [props.numeroInterno, props.statusCaso], carregar, { immediate: true });
</script>
