<template>
  <div class="space-y-4">
    <router-link to="/filas/congelacao" class="inline-block text-sm font-bold text-paper-primary-hover hover:underline">
      ← Voltar para a fila da Congelação
    </router-link>

    <p v-if="carregando" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-gray-500">Carregando a congelação...</p>
    <p v-else-if="erro" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-red-700">{{ erro }}</p>

    <template v-else-if="congelacao">
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="cabecalho-congelacao">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p class="text-sm text-gray-600">Congelação (CO)</p>
            <p class="text-4xl font-extrabold text-gray-900">{{ congelacao.numero_interno }}</p>
            <span class="inline-block mt-1 px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white">Urgente</span>
            <span
              v-if="congelacao.concluida"
              class="inline-block mt-1 ml-1 px-2 py-0.5 rounded-full bg-green-100 text-xs font-bold text-green-800"
            >
              Concluída em {{ formatarMomento(congelacao.concluido_em) }}
            </span>
          </div>
          <ol class="flex flex-wrap items-center gap-2 text-sm" aria-label="Etapas da congelação" data-testid="etapas-congelacao">
            <li v-for="(etapa, indice) in congelacao.etapas" :key="etapa.etapa" class="flex items-center gap-2">
              <span
                class="px-3 py-1 rounded-full font-bold"
                :class="
                  etapa.feita
                    ? 'bg-green-100 text-green-800'
                    : etapa.etapa === proximaEtapa
                      ? 'bg-paper-primary text-white'
                      : 'bg-gray-100 text-gray-500'
                "
              >
                {{ etapa.feita ? '✓ ' : '' }}{{ etapa.rotulo }}
              </span>
              <span v-if="indice < congelacao.etapas.length - 1" class="text-gray-400" aria-hidden="true">→</span>
            </li>
          </ol>
        </div>
      </section>

      <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="dados-aghu">
        <h2 class="mb-1 text-xs font-bold tracking-wider text-gray-500 uppercase">Dados do AGHU (somente leitura)</h2>
        <p v-if="congelacao.aviso_aghu" class="mb-2 text-sm font-medium text-orange-800">{{ congelacao.aviso_aghu }}</p>
        <dl class="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-4 text-sm">
          <div><dt class="text-gray-500">Nº interno</dt><dd class="font-bold">{{ congelacao.numero_interno }}</dd></div>
          <div><dt class="text-gray-500">Solicitação AGHU</dt><dd class="font-bold">{{ congelacao.codigo_solicitacao }}</dd></div>
          <div><dt class="text-gray-500">Paciente</dt><dd class="font-bold">{{ congelacao.aghu?.nome_paciente || '—' }}</dd></div>
          <div><dt class="text-gray-500">Registro</dt><dd class="font-bold">{{ congelacao.aghu?.prontuario ?? congelacao.prontuario ?? '—' }}</dd></div>
          <div><dt class="text-gray-500">Sexo</dt><dd class="font-bold">{{ formatarSexo(congelacao.aghu?.sexo) }}</dd></div>
          <div><dt class="text-gray-500">Data</dt><dd class="font-bold">{{ congelacao.aghu?.data_solicitacao ? formatarDia(congelacao.aghu.data_solicitacao) : '—' }}</dd></div>
          <div>
            <dt class="text-gray-500">Material</dt>
            <dd class="font-bold">
              <span v-for="amostra in congelacao.amostras" :key="amostra.numero_amostra" class="block">
                {{ amostra.descricao_material || amostra.descricao_informada || amostra.sigla_exame }}
              </span>
            </dd>
          </div>
        </dl>
      </section>

      <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-4" data-testid="dados-congelacao">
        <h2 class="text-base font-bold text-gray-800">Congelação</h2>
        <p class="text-sm text-gray-600">Cortes e coloração no criostato, na bancada da congelação.</p>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div class="form-group">
            <label for="residente" class="form-label">Residente</label>
            <input id="residente" v-model="formulario.residente" type="text" maxlength="100" autocomplete="off" class="form-control" :disabled="somenteLeitura" placeholder="Login do residente">
          </div>
          <div class="form-group">
            <label for="patologista" class="form-label">Patologista responsável</label>
            <input id="patologista" v-model="formulario.patologista" type="text" maxlength="100" autocomplete="off" class="form-control" :disabled="somenteLeitura" placeholder="Login do patologista">
          </div>
          <div class="form-group">
            <label for="laminas" class="form-label">Quantidade de lâminas</label>
            <input id="laminas" v-model.number="formulario.laminas" type="number" min="1" step="1" class="form-control" :disabled="somenteLeitura">
          </div>
        </div>

        <div class="form-group">
          <label for="laudo" class="form-label">Laudo da congelação</label>
          <textarea
            id="laudo"
            v-model="formulario.laudo"
            rows="8"
            maxlength="20000"
            class="form-control"
            :disabled="somenteLeitura"
            placeholder="Texto livre, escrito pelo patologista"
            data-testid="laudo-texto"
          />
        </div>

        <p v-if="laminasInvalidas" class="text-sm font-medium text-red-700">A quantidade de lâminas deve ser um número inteiro a partir de 1.</p>

        <div class="flex flex-wrap items-center gap-3">
          <Button v-if="!somenteLeitura" variant="primary" :disabled="!alterado || laminasInvalidas" :loading="ocupado === 'salvar'" @click="salvar">
            Salvar
          </Button>
          <button
            type="button"
            class="px-4 py-2 rounded border border-paper-primary bg-white text-sm font-bold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50 disabled:cursor-not-allowed"
            :disabled="!formulario.laudo.trim() || laminasInvalidas || ocupado !== null"
            data-testid="copiar-laudo"
            @click="copiarLaudo"
          >
            Copiar laudo
          </button>
          <span v-if="copiado" class="text-sm font-bold text-green-700" role="status">Laudo copiado. Cole no AGHU.</span>
        </div>

        <div class="pt-3 border-t border-gray-200">
          <label class="flex items-center gap-2 min-h-11 text-sm font-bold text-gray-800" :class="{ 'cursor-pointer': podeMarcar }">
            <input
              type="checkbox"
              class="h-5 w-5"
              :checked="congelacao.laudo_copiado_aghu"
              :disabled="!podeMarcar"
              data-testid="laudo-registrado-aghu"
              @change="alternarRegistro(($event.target as HTMLInputElement).checked)"
            >
            Laudo registrado no AGHU
          </label>
          <p class="text-xs text-gray-600">
            O registro no AGHU é manual: copie o laudo, cole no AGHU e marque aqui. O sistema não escreve no AGHU.
          </p>
          <p v-if="congelacao.laudo_copiado_aghu" class="text-sm text-gray-700">
            Marcado por {{ congelacao.laudo_copiado_por }} em {{ formatarMomento(congelacao.laudo_copiado_em) }}.
          </p>
          <p v-else-if="alterado && !somenteLeitura" class="text-xs text-orange-800">Salve as alterações antes de marcar.</p>
        </div>
      </section>

      <div
        v-if="!somenteLeitura"
        class="sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 px-5 py-3 bg-white border border-gray-300 rounded-lg"
      >
        <p class="text-sm text-gray-700" data-testid="pendencia-conclusao">
          <template v-if="alterado">Há alterações não salvas.</template>
          <template v-else-if="congelacao.faltando_para_concluir.length">Para concluir, falta: {{ congelacao.faltando_para_concluir.join(', ') }}.</template>
          <template v-else>Pronta para concluir. O CO sai da fila e segue para o Arquivo.</template>
        </p>
        <Button
          variant="primary"
          :disabled="alterado || congelacao.faltando_para_concluir.length > 0"
          :loading="ocupado === 'concluir'"
          data-testid="concluir-congelacao"
          @click="concluir"
        >
          Concluir congelação
        </Button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Button from '../components/Button.vue';
import {
  concluirCongelacao,
  copiarParaAreaDeTransferencia,
  formatarSexo,
  marcarLaudoRegistrado,
  obterCongelacao,
  salvarCongelacao,
  type Congelacao,
  type CongelacaoDetalhada,
} from '../stores/congelacao';
import { formatarDia, formatarMomento, mensagemDeErro } from '../stores/recebimento';

const route = useRoute();
const router = useRouter();
const toast = useToast();

const exameId = Number(route.params.id);
const congelacao = ref<CongelacaoDetalhada | null>(null);
const carregando = ref(true);
const erro = ref<string | null>(null);
const ocupado = ref<'salvar' | 'copiar' | 'registro' | 'concluir' | null>(null);
const copiado = ref(false);
const formulario = reactive({ residente: '', patologista: '', laminas: null as number | null, laudo: '' });

const somenteLeitura = computed(() => congelacao.value?.concluida ?? true);
const laminasInvalidas = computed(
  () => formulario.laminas !== null && (!Number.isInteger(formulario.laminas) || formulario.laminas < 1),
);
const alterado = computed(() => {
  const atual = congelacao.value;
  if (!atual) return false;
  return (
    formulario.residente.trim() !== (atual.residente_id ?? '') ||
    formulario.patologista.trim() !== (atual.patologista_id ?? '') ||
    (formulario.laminas ?? null) !== atual.qtde_laminas ||
    formulario.laudo.trim() !== (atual.laudo_texto ?? '')
  );
});
const podeMarcar = computed(
  () => !somenteLeitura.value && !alterado.value && !!congelacao.value?.laudo_texto && ocupado.value === null,
);
const proximaEtapa = computed(() => congelacao.value?.etapas.find((etapa) => !etapa.feita)?.etapa ?? null);

function preencherFormulario(dados: Congelacao) {
  formulario.residente = dados.residente_id ?? '';
  formulario.patologista = dados.patologista_id ?? '';
  formulario.laminas = dados.qtde_laminas;
  formulario.laudo = dados.laudo_texto ?? '';
}

/** Atualiza a tela com a resposta das mutações, mantendo os dados do AGHU já lidos. */
function aplicar(dados: Congelacao) {
  if (!congelacao.value) return;
  congelacao.value = { ...congelacao.value, ...dados };
  preencherFormulario(dados);
}

async function carregar() {
  carregando.value = true;
  erro.value = null;
  try {
    congelacao.value = await obterCongelacao(exameId);
    preencherFormulario(congelacao.value);
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível abrir a congelação.');
  } finally {
    carregando.value = false;
  }
}

async function salvar(): Promise<boolean> {
  ocupado.value = 'salvar';
  try {
    aplicar(
      await salvarCongelacao(exameId, {
        residente_id: formulario.residente.trim() || null,
        patologista_id: formulario.patologista.trim() || null,
        qtde_laminas: formulario.laminas,
        laudo_texto: formulario.laudo.trim() || null,
      }),
    );
    return true;
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível salvar a congelação.'));
    return false;
  } finally {
    ocupado.value = null;
  }
}

/** Salva o que mudou e copia o laudo gravado, para o texto colado no AGHU ser o mesmo do sistema. */
async function copiarLaudo() {
  if (alterado.value && !somenteLeitura.value && !(await salvar())) return;
  ocupado.value = 'copiar';
  try {
    await copiarParaAreaDeTransferencia(congelacao.value?.laudo_texto ?? formulario.laudo);
    copiado.value = true;
    setTimeout(() => (copiado.value = false), 4000);
  } catch {
    toast.error('Não foi possível copiar o laudo. Selecione o texto e copie manualmente.');
  } finally {
    ocupado.value = null;
  }
}

async function alternarRegistro(registrado: boolean) {
  ocupado.value = 'registro';
  try {
    aplicar(await marcarLaudoRegistrado(exameId, registrado));
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível gravar a marcação do AGHU.'));
  } finally {
    ocupado.value = null;
  }
}

async function concluir() {
  ocupado.value = 'concluir';
  try {
    aplicar(await concluirCongelacao(exameId));
    toast.success(`Congelação ${congelacao.value?.numero_interno} concluída.`);
    router.push('/filas/congelacao');
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível concluir a congelação.'));
  } finally {
    ocupado.value = null;
  }
}

onMounted(carregar);
</script>
