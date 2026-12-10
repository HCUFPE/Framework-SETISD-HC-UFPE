<template>
  <div class="space-y-4">
    <p v-if="carregando" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-gray-500">Carregando a congelação...</p>
    <p v-else-if="erro" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-red-700">{{ erro }}</p>

    <template v-else-if="congelacao">
      <CabecalhoExame
        voltar-para="/filas/congelacao"
        voltar-texto="Voltar para a fila da Congelação"
        :numero-interno="congelacao.numero_interno"
        :resumo-inline="resumoCabecalho"
        :status-pill-texto="plantaoPillTexto"
        :etapas="congelacao.etapas"
        :situacao-badge="
          congelacao.concluida
            ? { texto: `Concluída em ${formatarMomento(congelacao.concluido_em)}`, cor: 'green' }
            : null
        "
        etapas-aria-label="Etapas da congelação"
        header-test-id="cabecalho-congelacao"
        etapas-test-id="etapas-congelacao"
      />

      <!-- Card 1: Dados da solicitação -->
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="dados-aghu">
        <h2 class="mb-3 text-base font-bold text-gray-800">Dados da solicitação</h2>
        <p v-if="congelacao.aviso_aghu" class="mb-2 text-sm font-medium text-orange-800">{{ congelacao.aviso_aghu }}</p>
        <dl class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-x-6 gap-y-3 text-sm">
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-gray-500">Nº CONGELA</dt>
            <dd class="font-semibold text-gray-900">{{ congelacao.numero_interno }}</dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-gray-500">SOLICITAÇÃO AGHU</dt>
            <dd class="font-semibold text-gray-900">{{ congelacao.codigo_solicitacao }}</dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-gray-500">PACIENTE</dt>
            <dd class="font-semibold text-gray-900">{{ congelacao.aghu?.nome_paciente || '—' }}</dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-gray-500">REGISTRO</dt>
            <dd class="font-semibold text-gray-900">{{ congelacao.aghu?.prontuario ?? congelacao.prontuario ?? '—' }}</dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-gray-500">SEXO</dt>
            <dd class="font-semibold text-gray-900">{{ formatarSexo(congelacao.aghu?.sexo) }}</dd>
          </div>
          <div>
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-gray-500">DATA</dt>
            <dd class="font-semibold text-gray-900">{{ congelacao.aghu?.data_solicitacao ? formatarDia(congelacao.aghu.data_solicitacao) : '—' }}</dd>
          </div>
          <div class="col-span-2 lg:col-span-4">
            <dt class="text-[11px] font-semibold uppercase tracking-wide text-gray-500">MATERIAL</dt>
            <dd class="font-semibold text-gray-900">
              <span v-for="amostra in congelacao.amostras" :key="amostra.numero_amostra" class="mr-3">
                {{ amostra.descricao_material || amostra.descricao_informada || amostra.sigla_exame }}
              </span>
            </dd>
          </div>
        </dl>
      </section>

      <!-- Card 2: Congelação (Residente, Patologista responsável, Qtde de lâminas) -->
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-3" data-testid="dados-congelacao">
        <h2 class="text-base font-bold text-gray-800">Congelação</h2>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div class="form-group mb-0">
            <label for="residente" class="form-label">Residente</label>
            <select
              id="residente"
              v-model="formulario.residente"
              class="form-control"
              :disabled="somenteLeitura"
            >
              <option value="">Selecionar residente</option>
              <option v-if="residenteCustomizado" :value="residenteCustomizado">{{ residenteCustomizado }}</option>
              <option v-for="prof in residentes" :key="prof.login" :value="prof.login">
                {{ prof.nome }}
              </option>
            </select>
          </div>
          <div class="form-group mb-0">
            <label for="patologista" class="form-label">Patologista responsável</label>
            <select
              id="patologista"
              v-model="formulario.patologista"
              class="form-control"
              :disabled="somenteLeitura"
            >
              <option value="">Selecionar patologista</option>
              <option v-if="patologistaCustomizado" :value="patologistaCustomizado">{{ patologistaCustomizado }}</option>
              <option v-for="prof in patologistas" :key="prof.login" :value="prof.login">
                {{ prof.nome }}
              </option>
            </select>
          </div>
          <div class="form-group mb-0">
            <label for="laminas" class="form-label">Qtde de lâminas</label>
            <input
              id="laminas"
              v-model.number="formulario.laminas"
              type="number"
              min="1"
              step="1"
              class="form-control"
              :disabled="somenteLeitura"
            >
          </div>
        </div>
        <p v-if="laminasInvalidas" class="text-sm font-medium text-red-700">
          A quantidade de lâminas deve ser um número inteiro a partir de 1.
        </p>
      </section>

      <!-- Card 3: Laudo da congelação -->
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 class="text-base font-bold text-gray-800">Laudo da congelação</h2>
          <button
            type="button"
            class="px-3 py-1.5 rounded border border-gray-300 bg-white text-xs font-bold text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            :disabled="!formulario.laudo.trim() || ocupado !== null"
            data-testid="exportar-pdf-congelacao"
            @click="exportarPdf"
          >
            Exportar PDF
          </button>
        </div>

        <textarea
          id="laudo"
          v-model="formulario.laudo"
          rows="7"
          maxlength="20000"
          class="form-control"
          :disabled="somenteLeitura"
          placeholder="Texto livre, escrito pelo patologista"
          data-testid="laudo-texto"
        />

        <div class="flex flex-wrap items-center gap-4 pt-1">
          <button
            type="button"
            class="px-4 py-2 rounded border border-paper-primary bg-white text-sm font-bold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50 disabled:cursor-not-allowed"
            :disabled="!formulario.laudo.trim() || laminasInvalidas || ocupado !== null"
            data-testid="copiar-laudo"
            @click="copiarLaudo"
          >
            Copiar laudo
          </button>

          <label class="inline-flex items-center gap-2 text-sm font-medium text-gray-800" :class="{ 'cursor-pointer': podeMarcar }">
            <input
              type="checkbox"
              class="h-4 w-4 accent-paper-primary"
              :checked="congelacao.laudo_copiado_aghu"
              :disabled="!podeMarcar"
              data-testid="laudo-registrado-aghu"
              @change="alternarRegistro(($event.target as HTMLInputElement).checked)"
            >
            Laudo registrado no AGHU
          </label>

          <span v-if="copiado" class="text-sm font-bold text-green-700" role="status">Laudo copiado. Cole no AGHU.</span>
          <span v-else-if="congelacao.laudo_copiado_aghu" class="text-xs text-gray-600">
            Marcado por {{ congelacao.laudo_copiado_por }} em {{ formatarMomento(congelacao.laudo_copiado_em) }}.
          </span>
          <span v-else-if="alterado && !somenteLeitura" class="text-xs text-orange-800">
            Salve as alterações antes de marcar.
          </span>
        </div>
      </section>

      <!-- Barra inferior de ações -->
      <div
        v-if="!somenteLeitura"
        class="sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 px-5 py-3 bg-white shadow-paper border border-gray-200 rounded-lg"
      >
        <p class="text-xs sm:text-sm text-gray-600" data-testid="pendencia-conclusao">
          <template v-if="alterado">Há alterações não salvas.</template>
          <template v-else-if="congelacao.faltando_para_concluir.length">
            Para concluir, falta: {{ congelacao.faltando_para_concluir.join(', ') }}.
          </template>
          <template v-else>
            O laudo é registrado no AGHU manualmente, copiando o texto acima.
          </template>
        </p>
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            class="px-4 py-2 rounded border border-gray-300 bg-white text-sm font-bold text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            :disabled="!alterado || laminasInvalidas || ocupado !== null"
            @click="salvar"
          >
            {{ ocupado === 'salvar' ? 'Salvando...' : 'Salvar' }}
          </button>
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
      </div>
      <LaudoImpresso
        :ativo="imprimindoPdf"
        titulo-laudo="Laudo Transoperatório de Congelação (CO)"
        :numero-interno="congelacao.numero_interno"
        :codigo-solicitacao="congelacao.codigo_solicitacao"
        :nome-paciente="congelacao.aghu?.nome_paciente"
        :prontuario="congelacao.aghu?.prontuario ?? congelacao.prontuario"
        :origem-clinica="congelacao.origem"
        tipo-exame="Congelação (CO)"
        :amostras="
          congelacao.amostras.map((a) => ({
            numero: a.numero_amostra,
            descricao: a.descricao_material || a.descricao_informada || a.sigla_exame,
          }))
        "
        :texto-laudo="formulario.laudo"
        :patologista="formulario.patologista"
        :residente="formulario.residente"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Button from '../components/Button.vue';
import CabecalhoExame from '../components/CabecalhoExame.vue';
import LaudoImpresso from '../components/LaudoImpresso.vue';
import { microscopiaService, type Profissional } from '../services/microscopiaService';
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
const imprimindoPdf = ref(false);
const profissionais = ref<Profissional[]>([]);
const formulario = reactive({ residente: '', patologista: '', laminas: null as number | null, laudo: '' });

const residentes = computed(() => profissionais.value.filter((p) => p.perfil === 'RESIDENTE'));
const patologistas = computed(() => profissionais.value.filter((p) => p.perfil === 'PATOLOGISTA'));

const residenteCustomizado = computed(() => {
  const atual = formulario.residente.trim();
  if (!atual) return '';
  return residentes.value.some((p) => p.login === atual) ? '' : atual;
});

const patologistaCustomizado = computed(() => {
  const atual = formulario.patologista.trim();
  if (!atual) return '';
  return patologistas.value.some((p) => p.login === atual) ? '' : atual;
});

const resumoCabecalho = computed(() => {
  const c = congelacao.value;
  if (!c) return '';
  const partes = [
    c.aghu?.nome_paciente || `Pront. ${c.prontuario ?? '—'}`,
    c.origem,
    c.amostras?.[0]?.descricao_material || c.amostras?.[0]?.descricao_informada || '',
  ].filter(Boolean);
  return partes.join(' · ');
});

const plantaoPillTexto = computed(() => {
  const nomes: string[] = [];
  if (formulario.residente.trim()) {
    const r = residentes.value.find((p) => p.login === formulario.residente.trim());
    nomes.push(r ? r.nome : formulario.residente.trim());
  }
  if (formulario.patologista.trim()) {
    const p = patologistas.value.find((x) => x.login === formulario.patologista.trim());
    nomes.push(p ? p.nome : formulario.patologista.trim());
  }
  return nomes.length ? `Plantão: ${nomes.join(' e ')}` : 'Sem plantonista definido';
});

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
    const [dados, listaProf] = await Promise.all([
      obterCongelacao(exameId),
      microscopiaService.listarProfissionais(['RESIDENTE', 'PATOLOGISTA']).catch(() => []),
    ]);
    congelacao.value = dados;
    profissionais.value = listaProf;
    preencherFormulario(congelacao.value);
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível abrir a congelação.');
  } finally {
    carregando.value = false;
  }
}

async function exportarPdf() {
  imprimindoPdf.value = true;
  await nextTick();
  window.print();
  imprimindoPdf.value = false;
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
