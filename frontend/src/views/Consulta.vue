<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center gap-3 px-4 py-3 bg-white shadow-paper rounded-lg">
      <label for="termoConsulta" class="text-sm text-gray-700 whitespace-nowrap">Buscar exame</label>
      <input
        id="termoConsulta"
        ref="campoBusca"
        v-model="termo"
        type="text"
        autocomplete="off"
        maxlength="80"
        placeholder="Nº interno, nº da solicitação, código de barras, prontuário ou nome"
        class="form-control flex-1 min-w-64"
        data-testid="campo-consulta"
        @keydown.enter.prevent="buscar"
      >
      <Button variant="primary" class="whitespace-nowrap" :loading="buscando" @click="buscar">Buscar</Button>
    </div>

    <p v-if="erro" class="px-4 py-3 rounded-md border border-red-200 bg-red-50 text-sm text-red-800" data-testid="erro-consulta">
      {{ erro }}
    </p>

    <!-- Lista inicial (recebidos mais recentes) ou vários exames para o mesmo termo -->
    <section
      v-if="resultado && temLista && !exameNaUrl"
      class="bg-white shadow-paper rounded-lg overflow-x-auto"
      data-testid="resultados-consulta"
    >
      <h2 class="px-5 pt-4 pb-2 text-base font-bold text-gray-800">
        <template v-if="listaInicial">Recebidos recentemente</template>
        <template v-else>{{ resultado.total }} exames encontrados para “{{ resultado.termo }}”</template>
      </h2>
      <table class="w-full text-sm">
        <thead>
          <tr class="text-xs font-bold tracking-wider text-left text-gray-500 uppercase border-b border-gray-200 bg-gray-50">
            <th class="px-4 py-2">Nº interno</th>
            <th class="px-4 py-2">Solicitação</th>
            <th class="px-4 py-2">Paciente</th>
            <th class="px-4 py-2">Prontuário</th>
            <th class="px-4 py-2">Etapa atual</th>
            <th class="px-4 py-2">Recebido em</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          <tr
            v-for="item in resultado.exames"
            :key="item.exame_id"
            class="cursor-pointer hover:bg-cyan-50"
            :class="{ 'bg-cyan-50': exame?.exame_id === item.exame_id }"
            tabindex="0"
            @click="abrir(item.exame_id)"
            @keydown.enter="abrir(item.exame_id)"
          >
            <td class="px-4 py-2 font-bold text-gray-900 whitespace-nowrap">
              {{ item.numero_interno }}
              <span v-if="item.urgente" class="ml-2 px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white">Urgente</span>
            </td>
            <td class="px-4 py-2">{{ item.codigo_solicitacao }}</td>
            <td class="px-4 py-2">{{ item.nome_paciente ?? '—' }}</td>
            <td class="px-4 py-2">{{ item.prontuario ?? '—' }}</td>
            <td class="px-4 py-2">{{ item.etapa_rotulo }}</td>
            <td class="px-4 py-2 whitespace-nowrap">{{ formatarDiaHora(item.recebido_em) }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <button
      v-if="temLista && exameNaUrl"
      type="button"
      class="text-sm font-semibold text-paper-primary hover:underline"
      data-testid="voltar-lista-consulta"
      @click="voltarParaLista"
    >
      ← Voltar para a lista
    </button>

    <p v-if="carregandoExame" class="px-4 py-6 text-center text-gray-500">Carregando o exame...</p>

    <div v-if="exame && !carregandoExame" class="grid grid-cols-1 lg:grid-cols-5 gap-4 items-start" data-testid="detalhe-consulta">
      <div class="lg:col-span-2 space-y-4">
        <section class="px-5 py-4 bg-white shadow-paper rounded-lg">
          <div class="flex flex-wrap items-center gap-2">
            <h2 class="text-2xl font-extrabold text-gray-800" data-testid="numero-interno">{{ exame.numero_interno }}</h2>
            <span v-if="exame.urgente" class="px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white">Urgente</span>
          </div>
          <p class="mt-1 text-sm text-gray-600" data-testid="paciente-consulta">
            {{ exame.nome_paciente ?? 'Paciente não disponível no AGHU' }}
            <template v-if="exame.prontuario"> · Pront. {{ exame.prontuario }}</template>
          </p>

          <dl class="mt-3 space-y-2.5 text-sm">
            <div>
              <dt class="text-xs text-gray-500">Situação</dt>
              <dd class="font-semibold text-paper-info" data-testid="situacao-exame">{{ exame.situacao }}</dd>
            </div>
            <div>
              <dt class="text-xs text-gray-500">Etapa atual</dt>
              <dd class="font-bold text-gray-900" :title="dicaDaEtapa" data-testid="etapa-exame">{{ exame.etapa_rotulo }}</dd>
            </div>
            <div>
              <dt class="text-xs text-gray-500">Solicitação</dt>
              <dd class="font-semibold text-gray-800">{{ exame.codigo_solicitacao }}</dd>
            </div>
            <div>
              <dt class="text-xs text-gray-500">Tempo total</dt>
              <dd class="font-semibold text-gray-800">{{ exame.tempo_total ?? '—' }}</dd>
            </div>
            <div>
              <dt class="text-xs text-gray-500">Patologista</dt>
              <dd class="font-semibold text-gray-800">{{ exame.patologista ?? '—' }}</dd>
            </div>
            <div>
              <dt class="text-xs text-gray-500">Vínculos</dt>
              <dd class="font-semibold text-gray-800" data-testid="vinculos">
                <template v-if="exame.vinculos.length">
                  <span v-for="(vinculo, indice) in exame.vinculos" :key="`${vinculo.relacao}-${vinculo.numero_interno}`">
                    <template v-if="indice">, </template>
                    <button
                      v-if="vinculo.exame_id"
                      type="button"
                      class="text-paper-primary-hover hover:underline"
                      @click="abrirVinculo(vinculo.exame_id, vinculo.numero_interno)"
                    >
                      {{ vinculo.numero_interno }}
                    </button>
                    <span v-else>{{ vinculo.numero_interno }}</span>
                    <span class="font-normal text-gray-500"> ({{ ROTULOS_VINCULO[vinculo.relacao] }})</span>
                  </span>
                </template>
                <template v-else>—</template>
              </dd>
            </div>
          </dl>

          <div class="mt-4 px-3 py-2.5 rounded bg-gray-100 text-sm text-gray-700" :title="exame.estagio_laudo_rotulo" data-testid="estagio-laudo">
            <strong class="text-gray-800">Laudo:</strong> o texto fica disponível para a Recepção depois da liberação no AGHU.
          </div>
          <router-link
            :to="`/recebimento/exames/${exame.exame_id}/estornar-cancelar`"
            class="inline-block mt-3 text-sm font-bold text-paper-danger-hover hover:underline"
            data-testid="link-estornar-cancelar"
          >
            Estornar ou cancelar exame
          </router-link>
        </section>

        <section class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="arvore-materiais">
          <h3 class="text-base font-bold text-gray-800">Frascos, blocos e lâminas</h3>
          <p v-if="!exame.amostras.length" class="mt-2 text-sm text-gray-500">Nenhum material registrado.</p>
          <ul v-else class="mt-2 space-y-2 text-sm">
            <li v-for="frasco in exame.amostras" :key="frasco.numero_amostra">
              <p class="font-semibold text-gray-800">
                Frasco {{ frasco.numero_amostra }}
                <span class="font-normal text-gray-600">· {{ frasco.descricao ?? frasco.sigla_exame }}</span>
              </p>
              <ul v-if="frasco.cassetes.length" class="mt-1 ml-4 pl-3 border-l border-gray-200 space-y-1">
                <li v-for="bloco in frasco.cassetes" :key="bloco.codigo">
                  <span class="font-semibold text-gray-700">Bloco {{ bloco.codigo }}</span>
                  <span class="text-gray-500"> · {{ bloco.fragmentos }}</span>
                  <span v-if="bloco.laminas.length" class="text-gray-600">
                    — lâminas
                    {{ bloco.laminas.map((lamina) => `${lamina.codigo} (${lamina.coloracao})`).join(', ') }}
                  </span>
                </li>
              </ul>
            </li>
          </ul>
        </section>
      </div>

      <section class="lg:col-span-3 px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="historico-movimentacoes">
        <h3 class="text-base font-bold text-gray-900">Histórico de movimentações</h3>
        <p v-if="!exame.historico.length" class="mt-2 text-sm text-gray-500">Nenhuma movimentação registrada.</p>
        <ol v-else class="mt-3 divide-y divide-gray-100">
          <li v-for="(item, indice) in exame.historico" :key="indice" class="flex gap-4 py-2.5 text-sm" data-testid="item-historico">
            <span class="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full" :class="corDoMarcador(item, indice)" />
            <span class="w-20 shrink-0 text-gray-500 whitespace-nowrap">{{ formatarDiaHora(item.momento) }}</span>
            <div class="min-w-0">
              <p class="font-bold text-gray-900">{{ item.evento }}</p>
              <p class="text-xs text-gray-500">{{ [item.responsavel, item.setor].filter(Boolean).join(' · ') }}</p>
            </div>
          </li>
        </ol>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import Button from '../components/Button.vue';
import {
  consultaService,
  formatarDiaHora,
  type ExameConsultado,
  type MovimentacaoDoExame,
  type ResultadoDaBusca,
  type VinculoDoExame,
} from '../services/consultaService';
import { mensagemDeErro } from '../stores/recebimento';

const ROTULOS_VINCULO: Record<VinculoDoExame['relacao'], string> = {
  origem: 'origem',
  pedido: 'pedida',
  referencia: 'referência',
  externa: 'externa',
};

const route = useRoute();
const router = useRouter();

const campoBusca = ref<HTMLInputElement | null>(null);
const termo = ref('');
const resultado = ref<ResultadoDaBusca | null>(null);
const exame = ref<ExameConsultado | null>(null);
const buscando = ref(false);
const carregandoExame = ref(false);
const erro = ref<string | null>(null);

/** Sem termo na URL, a tela mostra os exames recebidos mais recentes. */
const listaInicial = computed(() => !!resultado.value && !resultado.value.termo);

/** Há uma lista para escolher: a inicial ou vários resultados da busca. */
const temLista = computed(
  () => !!resultado.value && (resultado.value.total > 1 || (listaInicial.value && resultado.value.total > 0)),
);

/** Com um exame escolhido, a tela mostra só o detalhe dele; a lista volta pelo "Voltar para a lista". */
const exameNaUrl = computed(() => !!Number(route.query.exame));

/** Tempo na etapa e responsável (UC012), no balão da etapa atual para manter o layout do protótipo. */
const dicaDaEtapa = computed(() => {
  if (!exame.value) return '';
  const partes = [];
  if (exame.value.tempo_na_etapa) partes.push(`Na etapa há ${exame.value.tempo_na_etapa}`);
  if (exame.value.responsavel_etapa) partes.push(`com ${exame.value.responsavel_etapa}`);
  return partes.join(' ');
});

/** Marcador do histórico: o evento mais recente em destaque e as não conformidades em vermelho. */
function corDoMarcador(item: MovimentacaoDoExame, indice: number): string {
  if (item.tipo === 'NAO_CONFORMIDADE') return 'bg-paper-danger';
  return indice === 0 ? 'bg-paper-primary' : 'bg-gray-400';
}

async function carregarExame(exameId: number) {
  carregandoExame.value = true;
  erro.value = null;
  try {
    exame.value = await consultaService.obterExame(exameId);
  } catch (falha) {
    exame.value = null;
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar o exame.');
  } finally {
    carregandoExame.value = false;
  }
}

/** Executa a busca do termo e abre direto quando há um único exame. */
async function executarBusca(texto: string, exameId: number | null) {
  buscando.value = true;
  erro.value = null;
  exame.value = null;
  try {
    resultado.value = await consultaService.buscar(texto);
    if (resultado.value.total === 0) {
      erro.value = `Nenhum exame encontrado para “${texto}”.`;
      return;
    }
    const alvo = exameId ?? (resultado.value.total === 1 ? resultado.value.exames[0].exame_id : null);
    if (alvo !== null) await carregarExame(alvo);
  } catch (falha) {
    resultado.value = null;
    erro.value = mensagemDeErro(falha, 'Não foi possível buscar o exame.');
  } finally {
    buscando.value = false;
  }
}

/** A busca fica na URL (?termo=...&exame=...), para voltar e compartilhar a consulta. */
function buscar() {
  const texto = termo.value.trim();
  // Busca vazia volta à lista inicial.
  router.push({ path: '/consulta', query: texto ? { termo: texto } : {} });
}

function abrir(exameId: number) {
  router.push({ path: '/consulta', query: { ...route.query, exame: String(exameId) } });
}

function voltarParaLista() {
  const { exame: _exame, ...semExame } = route.query;
  router.push({ path: '/consulta', query: semExame });
}

function abrirVinculo(exameId: number, numeroInterno: string) {
  router.push({ path: '/consulta', query: { termo: numeroInterno, exame: String(exameId) } });
}

/** Carrega a lista inicial (uma vez) e, se a URL pedir, o exame escolhido nela. */
async function carregarListaInicial(exameId: number | null) {
  if (!listaInicial.value) {
    buscando.value = true;
    erro.value = null;
    try {
      resultado.value = await consultaService.buscar();
      if (resultado.value.total === 0) erro.value = 'Nenhum exame recebido ainda.';
    } catch (falha) {
      resultado.value = null;
      erro.value = mensagemDeErro(falha, 'Não foi possível carregar os exames recentes.');
    } finally {
      buscando.value = false;
    }
  }
  if (exameId) await carregarExame(exameId);
  else exame.value = null;
}

async function sincronizarComAUrl() {
  const texto = typeof route.query.termo === 'string' ? route.query.termo : '';
  const exameId = Number(route.query.exame) || null;
  termo.value = texto;
  if (!texto) {
    await carregarListaInicial(exameId);
    return;
  }
  if (resultado.value?.termo === texto && exameId) {
    await carregarExame(exameId);
    return;
  }
  await executarBusca(texto, exameId);
}

watch(() => route.query, sincronizarComAUrl);

onMounted(async () => {
  await sincronizarComAUrl();
  await nextTick();
  campoBusca.value?.focus();
});
</script>
