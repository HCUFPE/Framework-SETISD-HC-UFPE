<template>
  <div class="space-y-4">
    <p v-if="carregando" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-gray-500">
      Carregando laudo da IHQ...
    </p>
    <p v-else-if="erro" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-red-700">
      {{ erro }}
    </p>

    <template v-else-if="detalhe">
      <CabecalhoExame
        voltar-para="/filas/microscopia"
        voltar-texto="Voltar para a fila da Microscopia"
        :numero-interno="detalhe.numero_interno"
        :resumo-inline="resumoCabecalho"
        :status-pill-texto="statusCabecalhoPill"
        :urgente="detalhe.urgente"
        :externo="detalhe.externo"
        :caminho-externo="detalhe.caminho_externo"
        :etapas="detalhe.etapas"
        :situacao-badge="badgeSituacao"
        :responsavel-edicao="detalhe.responsavel_edicao"
        :bloqueado-por-outro="detalhe.bloqueado_por_outro"
        header-test-id="cabecalho-laudo-ihq"
        etapas-test-id="etapas-laudo-ihq"
      />

      <!-- Estrutura em 2 colunas (Tela 22 do protótipo) -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        <!-- Coluna esquerda: Painel e resultados + Conclusão -->
        <section
          class="lg:col-span-8 px-5 py-4 bg-white shadow-paper rounded-lg space-y-4"
          data-testid="painel-anticorpos-laudo"
        >
          <div class="flex flex-wrap items-center justify-between gap-3">
            <h2 class="text-base font-bold text-gray-900">Painel e resultados</h2>

            <form
              v-if="!laudoSomenteLeitura && anticorposDisponiveis.length"
              class="flex items-center gap-2"
              @submit.prevent="adicionarAnticorpo"
            >
              <select
                v-model="anticorpoParaAdicionar"
                class="form-control text-xs sm:text-sm !py-1.5 min-w-52"
                aria-label="Adicionar anticorpo"
              >
                <option :value="null">Adicionar anticorpo (lista de ~{{ detalhe.catalogo_anticorpos?.length || 0 }})</option>
                <option v-for="ab in anticorposDisponiveis" :key="ab.id" :value="ab.id">
                  {{ ab.nome }}
                </option>
              </select>
              <button
                type="submit"
                class="px-3.5 py-1.5 rounded border border-paper-primary bg-white text-xs sm:text-sm font-bold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50"
                :disabled="!anticorpoParaAdicionar || ocupado === 'add_ab'"
              >
                Adicionar
              </button>
            </form>
          </div>

          <div
            v-for="rodada in detalhe.rodadas"
            :key="rodada.id"
            class="overflow-x-auto"
          >
            <div v-if="detalhe.rodadas.length > 1" class="mb-2 text-xs font-semibold text-gray-500">
              {{ rodada.numero }}ª rodada · Blocos:
              {{ rodada.blocos.map((b) => b.codigo || b.identificacao).filter(Boolean).join(', ') || '—' }}
            </div>

            <table class="min-w-full divide-y divide-gray-200 text-sm">
              <thead class="bg-gray-50">
                <tr class="text-left text-[11px] font-bold uppercase tracking-wider text-gray-500">
                  <th class="px-3 py-2.5">Anticorpo</th>
                  <th class="px-3 py-2.5">Resultado</th>
                  <th class="px-3 py-2.5">% Células</th>
                  <th class="px-3 py-2.5">Intensidade</th>
                  <th class="px-3 py-2.5">Padrão</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-100">
                <tr v-for="ant in rodada.anticorpos" :key="ant.id">
                  <td class="px-3 py-2.5 font-semibold text-gray-900 whitespace-nowrap">
                    {{ ant.nome }}
                  </td>
                  <td class="px-3 py-2">
                    <select
                      v-model="resultadosMap[ant.id].resultado"
                      class="form-control !py-1.5 text-sm min-w-32"
                      :disabled="laudoSomenteLeitura"
                      :data-testid="`resultado-anticorpo-${ant.anticorpo_id}`"
                    >
                      <option value="">Selecionar</option>
                      <option value="Positivo">Positivo</option>
                      <option value="Negativo">Negativo</option>
                      <option value="Focal">Focal</option>
                      <option value="Inconclusivo">Inconclusivo</option>
                      <option
                        v-if="resultadosMap[ant.id]?.resultado && !['Positivo', 'Negativo', 'Focal', 'Inconclusivo'].includes(resultadosMap[ant.id].resultado)"
                        :value="resultadosMap[ant.id].resultado"
                      >
                        {{ resultadosMap[ant.id].resultado }}
                      </option>
                    </select>
                  </td>
                  <td class="px-3 py-2">
                    <input
                      v-model="resultadosMap[ant.id].percentual_celulas"
                      type="text"
                      maxlength="50"
                      class="form-control !py-1.5 text-sm w-20"
                      placeholder="Ex.: 90"
                      :disabled="laudoSomenteLeitura"
                    />
                  </td>
                  <td class="px-3 py-2">
                    <select
                      v-model="resultadosMap[ant.id].intensidade"
                      class="form-control !py-1.5 text-sm min-w-28"
                      :disabled="laudoSomenteLeitura"
                    >
                      <option value="">—</option>
                      <option value="Forte">Forte</option>
                      <option value="Moderada">Moderada</option>
                      <option value="Fraca">Fraca</option>
                      <option value="Ausente">Ausente</option>
                    </select>
                  </td>
                  <td class="px-3 py-2">
                    <input
                      v-model="resultadosMap[ant.id].padrao"
                      type="text"
                      maxlength="150"
                      class="form-control !py-1.5 text-sm min-w-32"
                      placeholder="Nuclear, Citoplasmático..."
                      :disabled="laudoSomenteLeitura"
                    />
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Conclusão -->
          <div class="space-y-1.5 pt-2" data-testid="secao-laudo-ihq">
            <div class="flex items-center justify-between gap-2">
              <label for="textoLaudoIhq" class="block text-sm font-semibold text-gray-800">
                Conclusão
              </label>
              <button
                v-if="!laudoSomenteLeitura && resultadosMapSize > 0"
                type="button"
                class="text-xs font-bold text-paper-primary hover:underline"
                @click="gerarTextoComAnticorpos"
              >
                Gerar resumo dos anticorpos
              </button>
            </div>
            <textarea
              id="textoLaudoIhq"
              v-model="formLaudo.texto"
              rows="4"
              class="form-control text-sm"
              placeholder="Conclusão diagnóstica do estudo imuno-histoquímico..."
              :disabled="laudoSomenteLeitura"
              data-testid="texto-laudo-ihq"
            />
          </div>

          <!-- Opções complementares (cópia, PDF, AGHU, nova rodada, equipe) -->
          <details class="pt-2 border-t border-gray-100 text-xs text-gray-600">
            <summary class="cursor-pointer font-semibold text-gray-700 select-none">
              Opções avançadas, cópia para AGHU e nova rodada
            </summary>
            <div class="mt-3 space-y-3">
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                <div class="form-group !mb-0">
                  <label class="form-label">Tipo</label>
                  <select v-model="formLaudo.tipo" class="form-control text-xs" :disabled="laudoSomenteLeitura">
                    <option value="DEFINITIVO">Definitivo</option>
                    <option value="PROVISORIO">Provisório</option>
                    <option value="ADENDO">Adendo</option>
                  </select>
                </div>
                <div class="form-group !mb-0">
                  <label class="form-label">Desfecho</label>
                  <select v-model="formLaudo.desfecho" class="form-control text-xs" :disabled="laudoSomenteLeitura">
                    <option value="DIAGNOSTICO">Diagnóstico fechado</option>
                    <option value="AMOSTRA_INSUFICIENTE">Amostra insuficiente</option>
                  </select>
                </div>
                <div class="form-group !mb-0">
                  <label class="form-label">Estágio</label>
                  <select v-model="formLaudo.situacao" class="form-control text-xs" :disabled="laudoSomenteLeitura">
                    <option value="EM_ELABORACAO">Em elaboração</option>
                    <option value="PRE_LAUDO">Pré-laudo</option>
                    <option value="EM_DISCUSSAO">Em discussão</option>
                  </select>
                </div>
                <div class="form-group !mb-0">
                  <label class="form-label">Residente</label>
                  <input
                    v-model="formLaudo.residente"
                    list="lista-res-ihq"
                    type="text"
                    class="form-control text-xs"
                    placeholder="Login do residente"
                    :disabled="laudoSomenteLeitura"
                  />
                  <datalist id="lista-res-ihq">
                    <option v-for="p in residentes" :key="p.login" :value="p.login">{{ p.nome }}</option>
                  </datalist>
                </div>
                <div class="form-group !mb-0">
                  <label class="form-label">Patologista</label>
                  <input
                    v-model="formLaudo.patologista"
                    list="lista-pat-ihq"
                    type="text"
                    class="form-control text-xs"
                    placeholder="Login do patologista"
                    :disabled="laudoSomenteLeitura"
                  />
                  <datalist id="lista-pat-ihq">
                    <option v-for="p in patologistas" :key="p.login" :value="p.login">{{ p.nome }}</option>
                  </datalist>
                </div>
              </div>

              <div class="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  class="px-3 py-1.5 rounded border border-paper-primary bg-white text-xs font-bold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50"
                  :disabled="!formLaudo.texto.trim()"
                  data-testid="copiar-laudo-ihq"
                  @click="copiarLaudo"
                >
                  Copiar laudo
                </button>
                <button
                  type="button"
                  class="px-3 py-1.5 rounded border border-gray-300 bg-white text-xs font-bold text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                  :disabled="!formLaudo.texto.trim()"
                  @click="exportarPdf"
                >
                  Exportar PDF
                </button>
                <button
                  v-if="!encerrado && !laudoAprovado && !detalhe.bloqueado_por_outro"
                  type="button"
                  class="px-3 py-1.5 rounded border border-amber-400 bg-amber-50 text-xs font-bold text-amber-900 hover:bg-amber-100"
                  data-testid="nova-rodada-ihq"
                  @click="solicitarNovaRodada"
                >
                  + Nova rodada (retornar à IHQ)
                </button>
                <label class="inline-flex items-center gap-2 text-xs font-bold text-gray-800">
                  <input
                    type="checkbox"
                    class="h-4 w-4 accent-paper-primary"
                    :checked="Boolean(detalhe.laudo?.laudo_copiado_aghu)"
                    :disabled="somenteLeitura || !detalhe.laudo?.texto"
                    @change="alternarAghu(($event.target as HTMLInputElement).checked)"
                  />
                  Laudo registrado no AGHU
                </label>
                <span v-if="copiado" class="text-xs font-bold text-green-700">Laudo copiado!</span>
              </div>
            </div>
          </details>
        </section>

        <!-- Coluna direita: HP vinculado + Liberação -->
        <div class="lg:col-span-4 space-y-4">
          <!-- Card: HP vinculado -->
          <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-3" data-testid="contexto-ihq">
            <h2 class="text-base font-bold text-gray-900">HP vinculado</h2>

            <template v-if="detalhe.exame_origem">
              <p class="text-sm text-gray-700">
                <strong>{{ detalhe.exame_origem.numero_interno }}</strong> · {{ statusHpVinculado }}
              </p>
              <router-link
                :to="`/filas/microscopia/${detalhe.exame_origem.exame_id}`"
                class="block w-full text-center px-4 py-2 rounded border border-gray-300 bg-white text-sm font-semibold text-gray-800 hover:bg-gray-50"
              >
                Ver laudo do HP
              </router-link>
            </template>
            <p v-else class="text-sm text-gray-600">
              {{ detalhe.referencia_hp || detalhe.referencia_externa || 'Exame sem vínculo HP interno (externo).' }}
            </p>

            <details class="pt-2 border-t border-gray-100 text-xs text-gray-600">
              <summary class="cursor-pointer font-semibold text-gray-700 select-none">
                Dados do paciente (AGHU)
              </summary>
              <p v-if="detalhe.aviso_aghu" class="mt-1 text-orange-800">{{ detalhe.aviso_aghu }}</p>
              <dl class="mt-2 space-y-1">
                <div><span class="text-gray-500">Paciente:</span> <strong>{{ detalhe.aghu?.nome_paciente || '—' }}</strong></div>
                <div><span class="text-gray-500">Prontuário:</span> <strong>{{ detalhe.aghu?.prontuario ?? detalhe.prontuario ?? '—' }}</strong></div>
                <div><span class="text-gray-500">Solicitação:</span> <strong>{{ detalhe.codigo_solicitacao }}</strong></div>
                <div><span class="text-gray-500">Clínica:</span> <strong>{{ detalhe.especialidade || '—' }}</strong></div>
              </dl>
            </details>
          </section>

          <!-- Card: Liberação -->
          <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-3">
            <h2 class="text-base font-bold text-gray-900">Liberação</h2>
            <div class="space-y-2.5 text-sm text-gray-800">
              <label class="flex items-center gap-2.5 cursor-pointer">
                <input
                  v-model="formLaudo.liberar_com_hp"
                  type="radio"
                  :value="false"
                  class="h-4 w-4 accent-paper-primary"
                  :disabled="laudoSomenteLeitura"
                />
                <span>Liberar a IHQ independente do HP</span>
              </label>
              <label class="flex items-center gap-2.5 cursor-pointer">
                <input
                  v-model="formLaudo.liberar_com_hp"
                  type="radio"
                  :value="true"
                  class="h-4 w-4 accent-paper-primary"
                  :disabled="laudoSomenteLeitura"
                />
                <span>Liberar junto com o HP</span>
              </label>
            </div>
          </section>
        </div>
      </div>

      <!-- Barra inferior fixa (Tela 22) -->
      <div
        v-if="!encerrado"
        class="sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 px-5 py-3 bg-white shadow-paper border border-gray-200 rounded-lg"
      >
        <p class="text-xs sm:text-sm text-gray-600">
          O exame se encerra quando o laudo aparece liberado no AGHU.
        </p>
        <div class="flex flex-wrap items-center gap-2">
          <button
            v-if="!laudoSomenteLeitura"
            type="button"
            class="px-4 py-2 rounded border border-gray-300 bg-white text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            :disabled="ocupado !== null"
            data-testid="salvar-laudo-ihq"
            @click="salvar"
          >
            {{ ocupado === 'salvar' ? 'Salvando...' : 'Salvar' }}
          </button>
          <Button
            v-if="!laudoAprovado && !somenteLeitura"
            variant="primary"
            :disabled="!podeAprovar || !formLaudo.texto.trim()"
            :loading="ocupado === 'aprovar'"
            data-testid="aprovar-laudo-ihq"
            @click="aprovar"
          >
            Aprovar laudo de IHQ
          </Button>
          <Button
            v-else
            variant="primary"
            :disabled="!laudoAprovado || detalhe.bloqueado_por_outro"
            :loading="ocupado === 'concluir'"
            data-testid="concluir-laudo-ihq"
            @click="concluir"
          >
            Concluir IHQ
          </Button>
        </div>
      </div>

      <LaudoImpresso
        :ativo="imprimindoPdf"
        titulo-laudo="Laudo de Imuno-histoquímica (IHQ)"
        :numero-interno="detalhe.numero_interno"
        :codigo-solicitacao="detalhe.codigo_solicitacao"
        :nome-paciente="detalhe.aghu?.nome_paciente"
        :prontuario="detalhe.aghu?.prontuario ?? detalhe.prontuario"
        :origem-clinica="[detalhe.origem, detalhe.especialidade].filter(Boolean).join(' · ')"
        :hp-origem="detalhe.exame_origem?.numero_interno || detalhe.referencia_hp || detalhe.referencia_externa"
        tipo-exame="Imuno-histoquímica (IHQ)"
        :anticorpos="todosAnticorposImpressao"
        :texto-laudo="formLaudo.texto"
        :patologista="formLaudo.patologista"
        :residente="formLaudo.residente"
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
import {
  microscopiaService,
  type LaudoIhqDetalhe,
  type Profissional,
} from '../services/microscopiaService';
import { useAuthStore } from '../stores/auth';
import { copiarParaAreaDeTransferencia } from '../stores/congelacao';
import { mensagemDeErro } from '../stores/recebimento';

interface ResultadoAnticorpoForm {
  resultado: string;
  percentual_celulas: string;
  intensidade: string;
  padrao: string;
}

const route = useRoute();
const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();

const exameId = Number(route.params.id);
const detalhe = ref<LaudoIhqDetalhe | null>(null);
const carregando = ref(true);
const erro = ref<string | null>(null);
const ocupado = ref<string | null>(null);
const copiado = ref(false);
const imprimindoPdf = ref(false);
const profissionais = ref<Profissional[]>([]);
const anticorpoParaAdicionar = ref<number | null>(null);
const resultadosMap = reactive<Record<number, ResultadoAnticorpoForm>>({});

const formLaudo = reactive({
  tipo: 'DEFINITIVO',
  desfecho: 'DIAGNOSTICO',
  situacao: 'PRE_LAUDO',
  residente: '',
  patologista: '',
  texto: '',
  liberar_com_hp: false,
});

const residentes = computed(() => profissionais.value.filter((p) => p.perfil === 'RESIDENTE'));
const patologistas = computed(() => profissionais.value.filter((p) => p.perfil === 'PATOLOGISTA'));

const podeAprovar = computed(() => {
  if (authStore.isAdmin || authStore.isPatologista) return true;
  return authStore.user?.perfis?.some((p) => p === 'Admin' || p === 'Medico Patologista') ?? false;
});

const encerrado = computed(() => detalhe.value?.etapa_exame === 'ARQUIVO');
const laudoAprovado = computed(() => detalhe.value?.laudo?.situacao === 'APROVADO');
const somenteLeitura = computed(() => encerrado.value || Boolean(detalhe.value?.bloqueado_por_outro));
const laudoSomenteLeitura = computed(() => somenteLeitura.value || laudoAprovado.value);
const resultadosMapSize = computed(() => Object.keys(resultadosMap).length);

const resumoCabecalho = computed(() => {
  const d = detalhe.value;
  if (!d) return '';
  const partes: string[] = [];
  partes.push(d.aghu?.nome_paciente || (d.prontuario ? `Pront. ${d.prontuario}` : d.origem));
  if (d.exame_origem) {
    const blocos = d.rodadas?.[0]?.blocos
      .map((b) => b.codigo || b.identificacao)
      .filter(Boolean)
      .join(', ');
    partes.push(
      blocos ? `vinculada a ${d.exame_origem.numero_interno}, bloco ${blocos}` : `vinculada a ${d.exame_origem.numero_interno}`,
    );
  }
  return partes.join(' · ');
});

const statusCabecalhoPill = computed(() => {
  const d = detalhe.value;
  if (!d) return '';
  if (d.bloqueado_por_outro && d.responsavel_edicao) {
    return `Em edição por ${d.responsavel_edicao}`;
  }
  return 'Você é o responsável';
});

const statusHpVinculado = computed(() => {
  const orig = detalhe.value?.exame_origem;
  if (!orig) return '';
  if (orig.liberado_em) return 'laudo liberado no AGHU';
  if (orig.laudo_situacao === 'APROVADO') return 'laudo aprovado, aguardando liberação no AGHU';
  if (orig.laudo_situacao === 'PRE_LAUDO') return 'pré-laudo em revisão';
  return `em ${orig.etapa_atual.toLowerCase()}`;
});

const anticorposDisponiveis = computed(() => {
  const existentes = new Set(
    (detalhe.value?.rodadas?.[0]?.anticorpos ?? []).map((a) => a.anticorpo_id),
  );
  return (detalhe.value?.catalogo_anticorpos ?? []).filter((c) => !existentes.has(c.id));
});

const badgeSituacao = computed(() => {
  if (encerrado.value) return { texto: 'Arquivado', cor: 'green' as const };
  if (laudoAprovado.value) return { texto: 'Laudo IHQ aprovado', cor: 'green' as const };
  return null;
});

const todosAnticorposImpressao = computed(() =>
  (detalhe.value?.rodadas ?? []).flatMap((r) =>
    r.anticorpos.map((a) => {
      const f = resultadosMap[a.id];
      const extras = [f?.percentual_celulas ? `${f.percentual_celulas}%` : '', f?.intensidade, f?.padrao]
        .filter(Boolean)
        .join(', ');
      const resBase = f?.resultado || a.resultado || '—';
      return {
        nome: a.nome,
        resultado: extras ? `${resBase} (${extras})` : resBase,
      };
    }),
  ),
);

function preencher(dados: LaudoIhqDetalhe) {
  for (const r of dados.rodadas) {
    for (const a of r.anticorpos) {
      resultadosMap[a.id] = {
        resultado: a.resultado ?? '',
        percentual_celulas: a.percentual_celulas ?? '',
        intensidade: a.intensidade ?? '',
        padrao: a.padrao ?? '',
      };
    }
  }
  const l = dados.laudo;
  if (l) {
    formLaudo.tipo = l.tipo;
    formLaudo.desfecho = l.desfecho ?? 'DIAGNOSTICO';
    formLaudo.situacao = l.situacao === 'APROVADO' ? 'PRE_LAUDO' : l.situacao;
    formLaudo.residente = l.residente ?? '';
    formLaudo.patologista = l.patologista ?? '';
    formLaudo.texto = l.texto ?? '';
    formLaudo.liberar_com_hp = Boolean(l.liberar_com_hp);
  } else {
    formLaudo.residente = podeAprovar.value ? '' : (authStore.user?.username ?? '');
    formLaudo.patologista = podeAprovar.value ? (authStore.user?.username ?? '') : '';
    formLaudo.liberar_com_hp = false;
  }
}

async function carregar() {
  carregando.value = true;
  erro.value = null;
  try {
    const [dados, listaProf] = await Promise.all([
      microscopiaService.obterDetalheLaudoIhq(exameId),
      microscopiaService.listarProfissionais(['RESIDENTE', 'PATOLOGISTA']).catch(() => []),
    ]);
    detalhe.value = dados;
    profissionais.value = listaProf;
    preencher(dados);
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar o laudo de IHQ.');
  } finally {
    carregando.value = false;
  }
}

async function adicionarAnticorpo() {
  if (!anticorpoParaAdicionar.value) return;
  ocupado.value = 'add_ab';
  try {
    const atualizado = await microscopiaService.adicionarAnticorpoIhq(
      exameId,
      anticorpoParaAdicionar.value,
    );
    detalhe.value = atualizado;
    preencher(atualizado);
    anticorpoParaAdicionar.value = null;
    toast.success('Anticorpo adicionado ao painel.');
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível adicionar o anticorpo.'));
  } finally {
    ocupado.value = null;
  }
}

function gerarTextoComAnticorpos() {
  const linhas = ['ESTUDO IMUNO-HISTOQUÍMICO:', ''];
  for (const r of detalhe.value?.rodadas ?? []) {
    for (const a of r.anticorpos) {
      const f = resultadosMap[a.id];
      const extras = [f?.percentual_celulas ? `${f.percentual_celulas}%` : '', f?.intensidade, f?.padrao]
        .filter(Boolean)
        .join(', ');
      const res = (f?.resultado || '').trim() || 'A definir';
      linhas.push(`- ${a.nome}: ${extras ? `${res} (${extras})` : res}`);
    }
  }
  linhas.push('', 'CONCLUSÃO:', '');
  formLaudo.texto = formLaudo.texto.trim()
    ? `${formLaudo.texto.trim()}\n\n${linhas.join('\n')}`
    : linhas.join('\n');
}

async function salvar(): Promise<boolean> {
  ocupado.value = 'salvar';
  try {
    const resultados = Object.entries(resultadosMap).map(([id, item]) => ({
      id: Number(id),
      resultado: item.resultado.trim() || null,
      percentual_celulas: item.percentual_celulas.trim() || null,
      intensidade: item.intensidade.trim() || null,
      padrao: item.padrao.trim() || null,
    }));
    const atualizado = await microscopiaService.salvarLaudoIhq(exameId, {
      tipo: formLaudo.tipo,
      situacao: formLaudo.situacao,
      desfecho: formLaudo.desfecho,
      texto: formLaudo.texto.trim() || null,
      liberar_com_hp: formLaudo.liberar_com_hp,
      residente: formLaudo.residente.trim() || null,
      patologista: formLaudo.patologista.trim() || null,
      resultados_anticorpos: resultados,
    });
    detalhe.value = atualizado;
    preencher(atualizado);
    toast.success('Resultados e laudo de IHQ salvos.');
    return true;
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível salvar o laudo de IHQ.'));
    return false;
  } finally {
    ocupado.value = null;
  }
}

async function aprovar() {
  if (!(await salvar())) return;
  ocupado.value = 'aprovar';
  try {
    await microscopiaService.aprovarLaudoIhq(exameId);
    toast.success('Laudo de IHQ aprovado.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível aprovar o laudo de IHQ.'));
  } finally {
    ocupado.value = null;
  }
}

async function copiarLaudo() {
  try {
    const painel = todosAnticorposImpressao.value
      .map((a) => `${a.nome}: ${a.resultado}`)
      .join('\n');
    const completo = painel ? `${painel}\n\n${formLaudo.texto.trim()}` : formLaudo.texto.trim();
    await copiarParaAreaDeTransferencia(completo);
    copiado.value = true;
    setTimeout(() => (copiado.value = false), 4000);
  } catch {
    toast.error('Não foi possível copiar o laudo.');
  }
}

async function exportarPdf() {
  imprimindoPdf.value = true;
  await nextTick();
  window.print();
  imprimindoPdf.value = false;
}

async function alternarAghu(registrado: boolean) {
  try {
    const laudo = await microscopiaService.marcarLaudoAghu(exameId, registrado);
    if (detalhe.value) detalhe.value.laudo = laudo;
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível marcar o registro no AGHU.'));
  }
}

async function concluir() {
  ocupado.value = 'concluir';
  try {
    const res = await microscopiaService.concluirLaudoIhq(exameId);
    toast.success(
      res.hp_retornado_id
        ? 'Laudo IHQ concluído e HP de origem devolvido à fila da Microscopia.'
        : 'Laudo IHQ concluído e encaminhado ao Arquivo.',
    );
    router.push('/filas/microscopia');
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível concluir o IHQ.'));
  } finally {
    ocupado.value = null;
  }
}

async function solicitarNovaRodada() {
  if (!window.confirm('Solicitar nova rodada de anticorpos? O exame retornará para a fila da IHQ mantendo o mesmo nº.')) {
    return;
  }
  try {
    await microscopiaService.solicitarNovaRodadaIhq(exameId);
    toast.success('Nova rodada aberta e exame devolvido à fila da IHQ.');
    router.push('/filas/ihq');
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível abrir nova rodada.'));
  }
}

onMounted(carregar);
</script>
