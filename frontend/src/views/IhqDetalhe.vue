<template>
  <div class="space-y-4">
    <p v-if="carregando" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-gray-500">
      Carregando rotina técnica da IHQ...
    </p>
    <p v-else-if="erro" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-red-700">
      {{ erro }}
    </p>

    <template v-else-if="detalhe">
      <CabecalhoExame
        voltar-para="/filas/ihq"
        voltar-texto="Voltar para a fila da IHQ"
        subtitulo-tipo="Imuno-histoquímica (IHQ) · Rotina técnica"
        :numero-interno="detalhe.numero_interno"
        tipo="IHQ"
        :urgente="detalhe.urgente"
        :externo="detalhe.externo"
        :caminho-externo="detalhe.caminho_externo"
        :etapas="detalhe.etapas"
        :situacao-badge="badgeSituacao"
        header-test-id="cabecalho-ihq"
        etapas-test-id="etapas-ihq"
      >
        <template #metadados>
          Solicitação {{ detalhe.codigo_solicitacao }} · Recebido em {{ formatarMomento(detalhe.recebido_em) }} por
          {{ detalhe.recebido_por }}
        </template>
      </CabecalhoExame>

      <!-- Alerta de envio à rede terceirizada decidido na Microscopia (somente leitura) -->
      <section
        v-if="detalhe.rede_terceirizada"
        class="px-5 py-3 rounded-lg border border-blue-200 bg-blue-50 text-sm text-blue-900"
        data-testid="aviso-rede-ihq"
      >
        <strong>Decisão da Microscopia — Rede terceirizada:</strong>
        envio para <strong>{{ detalhe.rede_terceirizada.instituicao_externa || 'Laboratório externo' }}</strong>
        ({{ detalhe.rede_terceirizada.situacao }}).
        <span v-if="detalhe.rede_terceirizada.descricao"> {{ detalhe.rede_terceirizada.descricao }}</span>
      </section>

      <!-- Dados do exame e HP de origem (somente leitura) -->
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="dados-origem-ihq">
        <h2 class="mb-2 text-xs font-bold tracking-wider text-gray-500 uppercase">
          Dados do exame e HP de origem (somente leitura)
        </h2>
        <p v-if="detalhe.aviso_aghu" class="mb-2 text-xs font-medium text-orange-800">{{ detalhe.aviso_aghu }}</p>
        <dl class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 text-sm">
          <div>
            <dt class="text-gray-500">Nº HISTO (HP de origem)</dt>
            <dd class="font-bold">
              <router-link
                v-if="detalhe.exame_origem"
                :to="`/filas/microscopia/${detalhe.exame_origem.exame_id}`"
                class="text-paper-primary-hover hover:underline"
              >
                {{ detalhe.exame_origem.numero_interno }}
              </router-link>
              <span v-else>{{ detalhe.referencia_hp || detalhe.referencia_externa || 'Sem vínculo HP' }}</span>
            </dd>
          </div>
          <div>
            <dt class="text-gray-500">Paciente</dt>
            <dd class="font-bold">{{ detalhe.aghu?.nome_paciente || '—' }}</dd>
          </div>
          <div>
            <dt class="text-gray-500">Prontuário</dt>
            <dd class="font-bold">{{ detalhe.aghu?.prontuario ?? detalhe.prontuario ?? '—' }}</dd>
          </div>
          <div>
            <dt class="text-gray-500">Origem / Clínica</dt>
            <dd class="font-bold">{{ [detalhe.origem, detalhe.especialidade].filter(Boolean).join(' · ') }}</dd>
          </div>
          <div>
            <dt class="text-gray-500">Solicitação AGHU</dt>
            <dd class="font-bold">{{ detalhe.codigo_solicitacao }}</dd>
          </div>
          <div>
            <dt class="text-gray-500">Recebimento</dt>
            <dd class="font-bold">{{ detalhe.recebido_sem_material ? 'Sem material físico' : 'Com material' }}</dd>
          </div>
        </dl>
      </section>

      <!-- Rotina técnica da rodada atual -->
      <section v-if="rodadaAtual" class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-5" data-testid="rotina-ihq">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 class="text-base font-bold text-gray-900">
              Rotina técnica · {{ rodadaAtual.numero }}ª rodada
            </h2>
            <p class="text-xs text-gray-500">
              Selecione os blocos do HP utilizados, os anticorpos do painel, o responsável e a quantidade de lâminas.
            </p>
          </div>
          <span
            class="px-3 py-1 rounded-full text-xs font-bold"
            :class="
              rodadaAtual.situacao === 'LAMINAS_PRONTAS'
                ? 'bg-green-100 text-green-800'
                : rodadaAtual.situacao === 'EM_ANDAMENTO'
                  ? 'bg-blue-100 text-blue-800'
                  : 'bg-gray-100 text-gray-700'
            "
          >
            {{ rotuloSituacao(rodadaAtual.situacao) }}
          </span>
        </div>

        <!-- Blocos do HP -->
        <div class="space-y-2">
          <h3 class="text-sm font-bold text-gray-800">Blocos do HP utilizados</h3>
          <div v-if="detalhe.cassetes_hp.length" class="flex flex-wrap gap-2">
            <label
              v-for="cassete in detalhe.cassetes_hp"
              :key="cassete.id"
              class="inline-flex items-center gap-2 px-3 py-2 rounded border text-sm cursor-pointer"
              :class="
                blocosSelecionadosIds.includes(cassete.id)
                  ? 'border-paper-primary bg-cyan-50 text-gray-900 font-semibold'
                  : 'border-gray-200 bg-white text-gray-700'
              "
            >
              <input
                v-model="blocosSelecionadosIds"
                type="checkbox"
                :value="cassete.id"
                :disabled="somenteLeitura"
                class="accent-paper-primary"
              />
              <span>Bloco {{ cassete.codigo }} · {{ cassete.topografia }}</span>
            </label>
          </div>

          <!-- Bloco manual (para HP anterior ao sistema ou IHQ externa) -->
          <div class="flex flex-wrap items-center gap-2 pt-1">
            <input
              v-model="novoBlocoTexto"
              type="text"
              maxlength="60"
              placeholder="Identificação manual do bloco (ex.: Bloco A3)"
              class="form-control max-w-xs"
              :disabled="somenteLeitura"
              @keydown.enter.prevent="adicionarBlocoManual"
            />
            <button
              v-if="!somenteLeitura"
              type="button"
              class="px-3 py-2 rounded border border-gray-300 bg-white text-xs font-bold text-gray-700 hover:bg-gray-50"
              @click="adicionarBlocoManual"
            >
              + Adicionar bloco
            </button>
          </div>
          <div v-if="blocosManuais.length" class="flex flex-wrap gap-2 pt-1">
            <span
              v-for="(bloco, idx) in blocosManuais"
              :key="idx"
              class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-100 text-xs font-semibold text-slate-800"
            >
              {{ bloco }}
              <button
                v-if="!somenteLeitura"
                type="button"
                class="text-red-700 hover:text-red-900"
                @click="blocosManuais.splice(idx, 1)"
              >
                ×
              </button>
            </span>
          </div>
        </div>

        <!-- Anticorpos do painel -->
        <div class="space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h3 class="text-sm font-bold text-gray-800">
              Anticorpos do painel ({{ anticorposSelecionadosIds.length }} selecionado{{
                anticorposSelecionadosIds.length === 1 ? '' : 's'
              }})
            </h3>
            <input
              v-model="buscaAnticorpo"
              type="text"
              placeholder="Filtrar anticorpo..."
              class="form-control max-w-xs !py-1.5"
              :disabled="somenteLeitura"
            />
          </div>

          <div v-if="anticorposSelecionados.length" class="flex flex-wrap gap-1.5">
            <span
              v-for="ant in anticorposSelecionados"
              :key="ant.id"
              class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-cyan-100 text-xs font-bold text-paper-primary-hover"
            >
              {{ ant.nome }}
              <button
                v-if="!somenteLeitura"
                type="button"
                class="text-red-700 hover:text-red-900"
                aria-label="Remover anticorpo"
                @click="alternarAnticorpo(ant.id)"
              >
                ×
              </button>
            </span>
          </div>

          <div
            v-if="!somenteLeitura"
            class="max-h-52 overflow-y-auto grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2 p-3 border border-gray-200 rounded-md bg-gray-50"
          >
            <label
              v-for="ant in anticorposFiltrados"
              :key="ant.id"
              class="flex items-center gap-2 text-xs text-gray-800 cursor-pointer hover:text-paper-primary-hover"
            >
              <input
                type="checkbox"
                :checked="anticorposSelecionadosIds.includes(ant.id)"
                class="accent-paper-primary"
                @change="alternarAnticorpo(ant.id)"
              />
              <span class="truncate" :title="ant.nome">{{ ant.nome }}</span>
            </label>
          </div>
        </div>

        <!-- Responsável e lâminas -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div class="form-group">
            <label for="tecnicoIhq" class="form-label">Responsável técnico</label>
            <input
              id="tecnicoIhq"
              v-model="tecnicoId"
              list="lista-tecnicos-ihq"
              type="text"
              maxlength="100"
              class="form-control"
              placeholder="Login do técnico"
              :disabled="somenteLeitura"
            />
            <datalist id="lista-tecnicos-ihq">
              <option v-for="prof in tecnicos" :key="prof.login" :value="prof.login">{{ prof.nome }}</option>
            </datalist>
          </div>

          <div class="form-group">
            <label for="qtdeLaminasIhq" class="form-label">Quantidade de lâminas</label>
            <input
              id="qtdeLaminasIhq"
              v-model.number="qtdeLaminas"
              type="number"
              min="1"
              step="1"
              class="form-control"
              :disabled="somenteLeitura"
            />
          </div>
        </div>

        <div v-if="!somenteLeitura" class="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-gray-200">
          <Button variant="secondary" :loading="ocupado === 'salvar'" @click="salvar">
            Salvar rotina (Em andamento)
          </Button>
          <Button
            variant="primary"
            :loading="ocupado === 'concluir'"
            data-testid="concluir-ihq"
            @click="concluir"
          >
            Lâminas prontas → Enviar à Microscopia
          </Button>
        </div>
      </section>

      <!-- Histórico de rodadas anteriores -->
      <section v-if="detalhe.rodadas.length > 1" class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-3">
        <h3 class="text-sm font-bold text-gray-800">Rodadas anteriores</h3>
        <div
          v-for="r in detalhe.rodadas.slice(1)"
          :key="r.id"
          class="p-3 rounded border border-gray-200 bg-gray-50 text-xs space-y-1"
        >
          <p class="font-bold">
            {{ r.numero }}ª rodada · {{ rotuloSituacao(r.situacao) }} · {{ r.qtde_laminas ?? '—' }} lâminas ·
            Responsável: {{ r.tecnico_id ?? '—' }}
          </p>
          <p class="text-gray-700">
            Anticorpos: {{ r.anticorpos.map((a) => `${a.nome}${a.resultado ? ` (${a.resultado})` : ''}`).join(', ') || '—' }}
          </p>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Button from '../components/Button.vue';
import CabecalhoExame from '../components/CabecalhoExame.vue';
import { ihqService, type IhqDetalhe } from '../services/ihqService';
import { microscopiaService, type Profissional } from '../services/microscopiaService';
import { useAuthStore } from '../stores/auth';
import { formatarMomento, mensagemDeErro } from '../stores/recebimento';

const route = useRoute();
const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();

const exameId = Number(route.params.id);
const detalhe = ref<IhqDetalhe | null>(null);
const carregando = ref(true);
const erro = ref<string | null>(null);
const ocupado = ref<'salvar' | 'concluir' | null>(null);

const tecnicos = ref<Profissional[]>([]);
const blocosSelecionadosIds = ref<number[]>([]);
const blocosManuais = ref<string[]>([]);
const novoBlocoTexto = ref('');
const anticorposSelecionadosIds = ref<number[]>([]);
const buscaAnticorpo = ref('');
const tecnicoId = ref('');
const qtdeLaminas = ref<number | null>(null);

const rodadaAtual = computed(() => detalhe.value?.rodadas[0] ?? null);
const somenteLeitura = computed(
  () =>
    !rodadaAtual.value ||
    rodadaAtual.value.situacao === 'LAMINAS_PRONTAS' ||
    detalhe.value?.etapa_atual !== 'IHQ',
);

const badgeSituacao = computed(() => {
  if (!rodadaAtual.value) return null;
  if (rodadaAtual.value.situacao === 'LAMINAS_PRONTAS') {
    return { texto: 'Lâminas prontas', cor: 'green' as const };
  }
  if (rodadaAtual.value.situacao === 'EM_ANDAMENTO') {
    return { texto: 'Em andamento', cor: 'blue' as const };
  }
  return { texto: 'A fazer', cor: 'gray' as const };
});

const anticorposSelecionados = computed(() => {
  const map = new Map((detalhe.value?.catalogo_anticorpos ?? []).map((a) => [a.id, a]));
  return anticorposSelecionadosIds.value
    .map((id) => map.get(id))
    .filter((item): item is { id: number; nome: string } => Boolean(item));
});

const anticorposFiltrados = computed(() => {
  const termo = buscaAnticorpo.value.trim().toLowerCase();
  const lista = detalhe.value?.catalogo_anticorpos ?? [];
  return termo ? lista.filter((a) => a.nome.toLowerCase().includes(termo)) : lista;
});

function rotuloSituacao(situacao: string) {
  if (situacao === 'A_FAZER') return 'A fazer';
  if (situacao === 'EM_ANDAMENTO') return 'Em andamento';
  if (situacao === 'LAMINAS_PRONTAS') return 'Lâminas prontas';
  return situacao;
}

function preencherRodada(dados: IhqDetalhe) {
  const r = dados.rodadas[0];
  if (!r) return;
  blocosSelecionadosIds.value = r.blocos
    .map((b) => b.cassete_id)
    .filter((id): id is number => id !== null);
  blocosManuais.value = r.blocos
    .filter((b) => b.cassete_id === null && b.identificacao)
    .map((b) => b.identificacao as string);
  anticorposSelecionadosIds.value = r.anticorpos.map((a) => a.anticorpo_id);
  tecnicoId.value = r.tecnico_id ?? authStore.user?.username ?? '';
  qtdeLaminas.value = r.qtde_laminas;
}

function adicionarBlocoManual() {
  const limpo = novoBlocoTexto.value.trim();
  if (!limpo) return;
  if (!blocosManuais.value.includes(limpo)) {
    blocosManuais.value.push(limpo);
  }
  novoBlocoTexto.value = '';
}

function alternarAnticorpo(id: number) {
  const idx = anticorposSelecionadosIds.value.indexOf(id);
  if (idx >= 0) {
    anticorposSelecionadosIds.value.splice(idx, 1);
  } else {
    anticorposSelecionadosIds.value.push(id);
  }
}

async function carregar() {
  carregando.value = true;
  erro.value = null;
  try {
    const [dados, listaProf] = await Promise.all([
      ihqService.obterDetalhe(exameId),
      microscopiaService.listarProfissionais(['TECNICO']).catch(() => []),
    ]);
    detalhe.value = dados;
    tecnicos.value = listaProf;
    preencherRodada(dados);
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível abrir o exame IHQ.');
  } finally {
    carregando.value = false;
  }
}

function montarPayload() {
  const blocos = [
    ...blocosSelecionadosIds.value.map((cassete_id) => ({ cassete_id })),
    ...blocosManuais.value.map((identificacao) => ({ identificacao })),
  ];
  return {
    blocos,
    anticorpo_ids: anticorposSelecionadosIds.value,
    tecnico_id: tecnicoId.value.trim() || null,
    qtde_laminas: qtdeLaminas.value,
  };
}

async function salvar(): Promise<boolean> {
  ocupado.value = 'salvar';
  try {
    detalhe.value = await ihqService.salvarRodada(exameId, montarPayload());
    preencherRodada(detalhe.value);
    toast.success('Rotina da IHQ salva.');
    return true;
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível salvar a rotina da IHQ.'));
    return false;
  } finally {
    ocupado.value = null;
  }
}

async function concluir() {
  if (!(await salvar())) return;
  ocupado.value = 'concluir';
  try {
    await ihqService.concluirRodada(exameId);
    toast.success(`Lâminas de ${detalhe.value?.numero_interno} prontas! Encaminhado para a Microscopia.`);
    router.push('/filas/ihq');
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível concluir a rotina da IHQ.'));
  } finally {
    ocupado.value = null;
  }
}

onMounted(carregar);
</script>
