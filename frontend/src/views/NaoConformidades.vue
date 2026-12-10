<template>
  <div class="space-y-4">
    <section class="flex flex-wrap items-end gap-3 px-4 py-4 bg-white shadow-paper rounded-lg" data-testid="filtros-nc">
      <div class="w-36">
        <label for="ncDe" class="block mb-1 text-sm text-gray-700">De</label>
        <input id="ncDe" v-model="filtros.de" type="date" class="form-control" :max="filtros.ate || undefined">
      </div>
      <div class="w-36">
        <label for="ncAte" class="block mb-1 text-sm text-gray-700">Até</label>
        <input id="ncAte" v-model="filtros.ate" type="date" class="form-control" :min="filtros.de || undefined">
      </div>
      <div class="w-56">
        <label for="ncMotivo" class="block mb-1 text-sm text-gray-700">Motivo</label>
        <select id="ncMotivo" v-model="filtros.motivo_id" class="form-control">
          <option :value="null">Todos</option>
          <option v-for="motivo in motivos" :key="motivo.id" :value="motivo.id">{{ motivo.descricao }}</option>
        </select>
      </div>
      <div class="w-36">
        <label for="ncOrigem" class="block mb-1 text-sm text-gray-700">Origem</label>
        <select id="ncOrigem" v-model="filtros.origem" class="form-control">
          <option value="">Todas</option>
          <option v-for="origem in origens" :key="origem" :value="origem">{{ origem }}</option>
        </select>
      </div>
      <div class="w-28">
        <label for="ncSituacao" class="block mb-1 text-sm text-gray-700">Situação</label>
        <select id="ncSituacao" v-model="filtros.situacao" class="form-control">
          <option value="">Todas</option>
          <option value="PENDENTE">Pendente</option>
          <option value="RESOLVIDA">Resolvida</option>
        </select>
      </div>
    </section>

    <p v-if="erro" class="px-4 py-3 rounded-md border border-red-200 bg-red-50 text-sm text-red-800" data-testid="erro-nc">{{ erro }}</p>

    <div class="grid grid-cols-1 md:grid-cols-3 gap-4" data-testid="resumo-nc">
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg">
        <p class="text-xs text-gray-600">Não conformidades no período</p>
        <p class="mt-1 text-3xl font-extrabold text-gray-900" data-testid="card-total">{{ relacao?.resumo.total ?? '—' }}</p>
      </section>
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg">
        <p class="text-xs text-gray-600">Motivo mais frequente</p>
        <p class="mt-1 text-lg font-extrabold text-gray-900" data-testid="card-motivo">
          <template v-if="relacao?.resumo.motivo_mais_frequente">
            {{ relacao.resumo.motivo_mais_frequente.motivo }} · {{ relacao.resumo.motivo_mais_frequente.quantidade }}
          </template>
          <template v-else>—</template>
        </p>
      </section>
      <section class="px-5 py-4 bg-white shadow-paper rounded-lg">
        <p class="text-xs text-gray-600">Pendentes de resolução</p>
        <p class="mt-1 text-3xl font-extrabold text-paper-danger-hover" data-testid="card-pendentes">
          {{ relacao?.resumo.pendentes ?? '—' }}
        </p>
      </section>
    </div>

    <section class="bg-white shadow-paper rounded-lg overflow-x-auto" data-testid="tabela-nc">
      <div class="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
        <h2 class="text-base font-bold text-gray-900">Rejeitadas e não conformidades</h2>
        <button
          type="button"
          class="px-4 py-2 rounded border border-paper-primary bg-white text-sm font-semibold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50"
          :disabled="exportando || !relacao?.nao_conformidades.length"
          data-testid="exportar-csv"
          @click="exportar"
        >
          {{ exportando ? 'Exportando...' : 'Exportar CSV' }}
        </button>
      </div>

      <p v-if="carregando && !relacao" class="px-4 py-6 text-center text-gray-500">Carregando...</p>
      <p v-else-if="relacao && !relacao.nao_conformidades.length" class="px-4 py-6 text-center text-gray-600">
        Nenhuma não conformidade no período.
      </p>
      <div v-else-if="relacao" class="px-4 pb-4">
      <table class="w-full text-sm" :class="{ 'opacity-60': carregando }">
        <thead>
          <tr class="text-xs font-semibold tracking-wider text-left text-gray-500 uppercase bg-gray-50">
            <th class="px-4 py-2">Data</th>
            <th class="px-4 py-2 whitespace-nowrap">Solicitação · Exame</th>
            <th class="px-4 py-2 w-2/5">Motivo</th>
            <th class="px-4 py-2">Origem</th>
            <th class="px-4 py-2">Ação</th>
            <th class="px-4 py-2">Situação</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          <tr v-for="linha in relacao.nao_conformidades" :key="linha.id" data-testid="linha-nc">
            <td class="px-4 py-3 whitespace-nowrap text-gray-700">{{ formatarDiaHora(linha.registrado_em) }}</td>
            <td class="px-4 py-3">
              <template v-if="linha.codigo_solicitacao">
                <router-link
                  :to="{ path: '/consulta', query: { termo: linha.numero_interno ?? linha.codigo_solicitacao } }"
                  class="text-gray-800 whitespace-nowrap hover:underline"
                  :title="linha.prontuario ? `Pront. ${linha.prontuario}` : undefined"
                >
                  {{ linha.codigo_solicitacao }}<template v-if="linha.tipo_exame"> · {{ linha.tipo_exame }}</template>
                </router-link>
              </template>
              <template v-else>
                <span class="text-gray-800 whitespace-nowrap">Sem solicitação</span>
                <p class="text-xs text-gray-500">{{ linha.identificacao_material }}</p>
              </template>
            </td>
            <td class="px-4 py-3 text-gray-700" :title="linha.detalhamento ?? undefined">{{ linha.motivo }}</td>
            <td class="px-4 py-3 text-gray-700">{{ linha.origem ?? '—' }}</td>
            <td class="px-4 py-3">
              <span class="px-2 py-0.5 rounded-full border text-xs font-semibold whitespace-nowrap" :class="classeDaAcao(linha)">
                {{ linha.acao_rotulo }}
              </span>
            </td>
            <td class="px-4 py-3">
              <span
                class="px-2 py-0.5 rounded-full border text-xs font-semibold whitespace-nowrap"
                :class="linha.pendente ? 'bg-amber-50 border-amber-200 text-amber-800' : 'bg-green-50 border-green-200 text-green-800'"
              >
                {{ linha.situacao_rotulo }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue';
import { formatarDiaHora } from '../services/consultaService';
import {
  diaNoHospital,
  naoConformidadeService,
  type FiltrosDaRelacao,
  type LinhaNaoConformidade,
  type RelacaoNaoConformidades,
} from '../services/naoConformidadeService';
import api from '../services/api';
import { mensagemDeErro, type Motivo } from '../stores/recebimento';

const filtros = reactive<FiltrosDaRelacao>({
  de: diaNoHospital(-7),
  ate: diaNoHospital(),
  motivo_id: null,
  origem: '',
  situacao: '',
});

const relacao = ref<RelacaoNaoConformidades | null>(null);
const motivos = ref<Motivo[]>([]);
const origens = ref<string[]>([]);
const carregando = ref(false);
const exportando = ref(false);
const erro = ref<string | null>(null);

function classeDaAcao(linha: LinhaNaoConformidade): string {
  if (!linha.codigo_solicitacao) return 'bg-gray-100 border-gray-200 text-gray-700';
  if (linha.acao === 'DEVOLUCAO') return 'bg-orange-50 border-orange-200 text-orange-800';
  return 'bg-red-50 border-red-200 text-red-800';
}

let requisicaoAtual = 0;

async function carregar() {
  if (filtros.de && filtros.ate && filtros.de > filtros.ate) {
    erro.value = 'A data inicial não pode ser depois da data final.';
    return;
  }
  const requisicao = ++requisicaoAtual;
  carregando.value = true;
  erro.value = null;
  try {
    const dados = await naoConformidadeService.listar(filtros);
    if (requisicao !== requisicaoAtual) return; // Resposta de um filtro já trocado.
    relacao.value = dados;
    // As origens do filtro vêm do período; a escolhida continua na lista mesmo sem resultado.
    origens.value = Array.from(new Set([...dados.origens, ...(filtros.origem ? [filtros.origem] : [])])).sort();
  } catch (falha) {
    if (requisicao === requisicaoAtual) erro.value = mensagemDeErro(falha, 'Não foi possível carregar as não conformidades.');
  } finally {
    if (requisicao === requisicaoAtual) carregando.value = false;
  }
}

async function exportar() {
  exportando.value = true;
  erro.value = null;
  try {
    await naoConformidadeService.exportarCsv(filtros);
  } catch {
    erro.value = 'Não foi possível exportar o CSV.';
  } finally {
    exportando.value = false;
  }
}

async function carregarMotivos() {
  try {
    const { data } = await api.get<Motivo[]>('/api/recebimento/motivos-nao-conformidade');
    motivos.value = data;
  } catch {
    motivos.value = [];
  }
}

watch(filtros, carregar);

onMounted(() => {
  carregarMotivos();
  carregar();
});
</script>
