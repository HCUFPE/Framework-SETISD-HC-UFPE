<template>
  <div class="space-y-4">
    <div ref="blocoBusca" class="flex flex-wrap items-center gap-3 px-4 py-3 bg-white shadow-paper rounded-lg scroll-mt-24">
      <label for="codigoSolicitacao" class="text-sm font-semibold text-paper-text whitespace-nowrap">Etiqueta ou código</label>
      <input
        id="codigoSolicitacao"
        ref="campoCodigo"
        v-model="codigo"
        type="text"
        autocomplete="off"
        placeholder="Bipe a etiqueta do AGHU ou a interna (ex.: HP-0001/26-2), ou digite o código"
        class="form-control flex-1 min-w-64"
        @keydown.enter.prevent="buscar"
      >
      <Button variant="primary" class="whitespace-nowrap" :loading="store.carregando" @click="buscar">Buscar</Button>
    </div>

    <template v-if="!store.solicitacao">
      <div class="flex flex-wrap gap-3">
        <button
          type="button"
          class="px-4 py-2 rounded border border-gray-300 bg-white text-sm font-semibold text-gray-700 hover:bg-gray-100"
          data-testid="material-sem-solicitacao"
          @click="abrirModal"
        >
          Material sem solicitação
        </button>
        <router-link
          to="/recebimento/nao-conformidades"
          class="px-4 py-2 rounded border border-gray-300 bg-white text-sm font-semibold text-gray-700 hover:bg-gray-100"
          data-testid="link-nao-conformidades"
        >
          Rejeitadas e não conformidades
        </router-link>
      </div>
      <ListaSolicitacoes @abrir="abrirDaLista" />
    </template>

    <template v-else>
      <!-- Paciente Externo: cabeçalho compacto do protótipo; os demais dados do AGHU ficam na dica e no botão -->
      <section v-if="store.ehExterno" class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="resumo-solicitacao">
        <div class="flex flex-wrap items-center gap-x-3 gap-y-2">
          <span class="text-xs font-bold tracking-wider text-gray-500 uppercase">Solicitação</span>
          <h2 class="text-xl font-extrabold text-gray-800" data-testid="titulo-solicitacao">{{ store.solicitacao.codigo }}</h2>
          <span class="px-2 py-0.5 rounded-full bg-indigo-100 text-xs font-bold text-indigo-800" data-testid="paciente-externo">
            Paciente Externo
          </span>
          <span
            v-if="store.solicitacao.situacao !== 'AGUARDANDO'"
            class="px-2 py-0.5 rounded-full text-xs font-bold"
            :class="SITUACOES[store.solicitacao.situacao].classe"
            data-testid="situacao-solicitacao"
          >
            {{ SITUACOES[store.solicitacao.situacao].rotulo }}
          </span>
          <span v-if="store.solicitacao.urgente" class="px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white" data-testid="urgente">
            Urgente
          </span>
          <span class="text-sm text-gray-700" :title="detalhesDoExterno">
            {{ resumoDoExterno }} · cadastrada no AGHU pela AP após a regulação abrir o prontuário
          </span>
        </div>
        <div class="flex flex-wrap items-center justify-end gap-3 mt-3">
          <button
            type="button"
            class="text-xs font-bold text-paper-primary-hover hover:underline"
            data-testid="alternar-informacoes"
            @click="clinicasExpandidas = !clinicasExpandidas"
          >
            {{ clinicasExpandidas ? 'Ocultar informações clínicas' : 'Informações clínicas' }}
          </button>
          <Button variant="default" data-testid="voltar-lista" @click="voltarParaLista">Voltar para a lista</Button>
        </div>
        <p v-if="clinicasExpandidas" class="mt-2 pt-2 border-t border-gray-100 text-sm text-gray-800 whitespace-pre-line" data-testid="informacoes-clinicas">
          {{ informacoesClinicas }}
        </p>
      </section>

      <section v-else class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="resumo-solicitacao">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-baseline gap-3">
            <span class="text-xs font-bold tracking-wider text-gray-500 uppercase">Solicitação</span>
            <h2 class="text-xl font-extrabold text-gray-800" data-testid="titulo-solicitacao">{{ store.solicitacao.codigo }}</h2>
            <span
              class="px-2 py-0.5 rounded-full text-xs font-bold"
              :class="SITUACOES[store.solicitacao.situacao].classe"
              data-testid="situacao-solicitacao"
            >
              {{ SITUACOES[store.solicitacao.situacao].rotulo }}
            </span>
            <span v-if="store.solicitacao.urgente" class="px-2 py-0.5 rounded-full bg-red-600 text-xs font-bold text-white" data-testid="urgente">
              Urgente
            </span>
            <span v-if="store.solicitacao.exames.length > 1" class="text-sm text-gray-600">
              <strong>{{ store.solicitacao.exames.length }} exames</strong> nesta solicitação
            </span>
          </div>
          <Button variant="default" data-testid="voltar-lista" @click="voltarParaLista">Voltar para a lista</Button>
        </div>

        <dl class="grid grid-cols-2 lg:grid-cols-4 gap-x-6 gap-y-2 mt-3 text-sm">
          <div v-for="campo in campos" :key="campo.rotulo">
            <dt class="text-xs text-gray-500">{{ campo.rotulo }}</dt>
            <dd class="font-semibold text-gray-800">{{ campo.valor }}</dd>
          </div>
        </dl>

        <div class="mt-3 pt-3 border-t border-gray-100 text-sm" data-testid="informacoes-clinicas">
          <p class="text-xs text-gray-500">Informações clínicas</p>
          <p class="text-gray-800 whitespace-pre-line" :class="{ 'line-clamp-2': textoRecolhido }">{{ informacoesClinicas }}</p>
          <button
            v-if="textoLongo"
            type="button"
            class="mt-1 text-xs font-bold text-paper-primary-hover hover:underline"
            data-testid="alternar-informacoes"
            @click="clinicasExpandidas = !clinicasExpandidas"
          >
            {{ clinicasExpandidas ? 'Mostrar menos' : 'Ler tudo' }}
          </button>
        </div>
      </section>

      <div
        v-if="store.solicitacao.exames.length > 1"
        class="px-4 py-3 rounded-md border border-blue-200 bg-blue-50 text-sm text-blue-900"
        data-testid="aviso-varios-exames"
      >
        Cada exame da solicitação recebe o seu número. A IHQ da mesma solicitação de um HP fica vinculada a
        ele automaticamente, mesmo que os dois sejam recebidos em momentos diferentes. Com CO e HP, a CO
        pode ser recebida agora e o HP quando a sobra voltar da congelação.
      </div>

      <div
        v-if="naoConformidadesPendentes.length"
        class="px-4 py-3 rounded-md border border-orange-300 bg-orange-50 text-sm text-orange-900"
        data-testid="alerta-devolucao"
      >
        <p class="font-bold">Devolvida à origem. Confira se o problema foi resolvido antes de receber.</p>
        <p v-for="registro in naoConformidadesPendentes" :key="registro.id">
          {{ registro.tipo_exame }}: {{ registro.motivo }}<template v-if="registro.detalhamento"> · {{ registro.detalhamento }}</template>
          ({{ formatarMomento(registro.registrado_em) }}, {{ registro.registrado_por }})
        </p>
      </div>

      <ExameConferencia
        v-for="(exame, indice) in store.solicitacao.exames"
        :key="exame.tipo"
        :exame="exame"
        :conferencia="store.conferencias[indice]"
        :indice="indice"
        :total="store.solicitacao.exames.length"
        :amostra-lida="store.solicitacao.numero_amostra_lida"
      />

      <div
        class="sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 px-5 py-3 bg-white border border-gray-300 rounded-lg"
        data-testid="barra-acoes"
      >
        <p class="text-sm text-gray-700" data-testid="progresso-conferencia">
          <template v-if="store.ehExterno && store.marcadas.length === 1">
            Nº interno que será gerado: <strong>{{ previstoDaSelecao ?? '—' }}</strong> · próximo setor:
            <strong>{{ store.proximoSetor(store.marcadas[0]) }}</strong>
            <span v-if="store.pendencias.length" class="block text-xs text-orange-800">{{ store.pendencias[0] }}</span>
          </template>
          <template v-else-if="store.marcadas.length">
            <strong>{{ resumoDaSelecao }}</strong>
            <template v-if="store.pendencias.length"> · {{ store.pendencias[0] }}</template>
            <template v-else> · Pronto para receber</template>
          </template>
          <template v-else-if="store.podeDevolver">Nenhum exame recebível. Registre a não conformidade se for o caso.</template>
          <template v-else>Todos os exames desta solicitação já foram recebidos.</template>
          <span v-if="!(store.ehExterno && store.marcadas.length === 1)" class="block text-xs text-gray-500">Faltou amostra? Registre a não conformidade: o exame não é recebido em parte.</span>
        </p>
        <div class="flex flex-wrap gap-3">
          <Button variant="danger" :disabled="!store.podeDevolver || store.gravando" @click="abrirModal">
            Registrar não conformidade
          </Button>
          <Button variant="primary" :disabled="!store.podeConcluir" :loading="store.gravando" data-testid="concluir" @click="concluir">
            {{ store.marcadas.length > 1 ? `Concluir recebimento dos ${store.marcadas.length} exames` : 'Concluir recebimento' }}
          </Button>
        </div>
      </div>

      <section v-if="store.solicitacao.nao_conformidades.length" class="px-5 py-4 bg-white shadow-paper rounded-lg" data-testid="historico">
        <h3 class="mb-3 text-xs font-bold tracking-wider text-gray-500 uppercase">Não conformidades desta solicitação</h3>
        <ul class="divide-y divide-gray-100 text-sm">
          <li
            v-for="registro in store.solicitacao.nao_conformidades"
            :key="registro.id"
            class="py-2 pl-3 border-l-4"
            :class="registro.situacao === 'AGUARDANDO_NOVA_AMOSTRA' ? 'border-orange-400' : 'border-green-400'"
            data-testid="nao-conformidade"
          >
            <p class="font-semibold text-gray-800">{{ registro.tipo_exame }} · {{ registro.motivo }}</p>
            <p v-if="registro.detalhamento" class="text-gray-700 whitespace-pre-line">{{ registro.detalhamento }}</p>
            <p v-if="registro.numero_cmce || registro.medico_solicitante" class="text-gray-600">
              <template v-if="registro.numero_cmce">Nº no CMCE: {{ registro.numero_cmce }}</template>
              <template v-if="registro.numero_cmce && registro.medico_solicitante"> · </template>
              <template v-if="registro.medico_solicitante">Médico solicitante: {{ registro.medico_solicitante }}</template>
            </p>
            <p class="text-xs text-gray-600">
              Registrada por {{ registro.registrado_por }} em {{ formatarMomento(registro.registrado_em) }} ·
              <span :class="registro.situacao === 'AGUARDANDO_NOVA_AMOSTRA' ? 'text-orange-800' : 'text-green-800'">
                {{ SITUACOES_NC[registro.situacao] }}
                <template v-if="registro.resolvida_em"> por {{ registro.resolvida_por }} em {{ formatarMomento(registro.resolvida_em) }}</template>
              </span>
            </p>
          </li>
        </ul>
      </section>
    </template>

    <ModalNaoConformidade
      :show="modalAberto"
      :codigo="store.solicitacao?.codigo ?? null"
      :tipos-pendentes="tiposPendentes"
      @close="modalAberto = false"
      @registrada="depoisDaNaoConformidade"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Button from '../components/Button.vue';
import ExameConferencia from '../components/recebimento/ExameConferencia.vue';
import ListaSolicitacoes from '../components/recebimento/ListaSolicitacoes.vue';
import ModalNaoConformidade from '../components/recebimento/ModalNaoConformidade.vue';
import {
  classificarErroDaBusca,
  formatarDia,
  formatarMomento,
  mensagemDeErro,
  SITUACOES,
  SITUACOES_NC,
  useRecebimentoStore,
} from '../stores/recebimento';

// Acima disto, o texto clínico começa recolhido para não empurrar os exames para baixo.
const LIMITE_TEXTO_RECOLHIDO = 180;
const LIMITE_LINHAS_RECOLHIDAS = 2;

const store = useRecebimentoStore();
const toast = useToast();
const route = useRoute();
const router = useRouter();

const campoCodigo = ref<HTMLInputElement | null>(null);
const blocoBusca = ref<HTMLElement | null>(null);
const codigo = ref('');
const modalAberto = ref(false);
const clinicasExpandidas = ref(false);

/** Devolve o foco ao campo de código, com o texto selecionado para a próxima leitura substituí-lo. */
const focarCodigo = async () => {
  await nextTick();
  campoCodigo.value?.focus();
  campoCodigo.value?.select();
  // O cabeçalho é fixo e poderia cobrir o campo se a página já estivesse rolada.
  blocoBusca.value?.scrollIntoView({ block: 'start' });
};

/** Todos os campos da solicitação vindos do AGHU, fora os exames e o texto clínico. */
const campos = computed(() => {
  const dados = store.solicitacao;
  if (!dados) return [];
  const { paciente } = dados;
  const idade = paciente.idade !== null ? ` · ${paciente.idade} anos` : '';
  return [
    { rotulo: 'Paciente', valor: paciente.nome },
    { rotulo: 'Prontuário', valor: paciente.prontuario || 'Sem prontuário' },
    { rotulo: 'Nascimento', valor: `${formatarDia(paciente.data_nascimento)}${idade}` },
    { rotulo: 'Data da solicitação', valor: formatarDia(dados.data_solicitacao) },
    { rotulo: 'Origem', valor: dados.unidade ? `${dados.origem} · ${dados.unidade}` : dados.origem },
    { rotulo: 'Clínica', valor: dados.especialidade || 'Não informada' },
    { rotulo: 'Convênio', valor: dados.convenio || 'Não informado' },
  ];
});

const informacoesClinicas = computed(() => store.solicitacao?.informacoes_clinica || 'Não informadas no AGHU');
const textoLongo = computed(
  () =>
    informacoesClinicas.value.length > LIMITE_TEXTO_RECOLHIDO ||
    informacoesClinicas.value.split('\n').length > LIMITE_LINHAS_RECOLHIDAS,
);
const textoRecolhido = computed(() => textoLongo.value && !clinicasExpandidas.value);

const naoConformidadesPendentes = computed(() =>
  (store.solicitacao?.nao_conformidades ?? []).filter((registro) => registro.situacao === 'AGUARDANDO_NOVA_AMOSTRA'),
);

const tiposPendentes = computed(() =>
  (store.solicitacao?.exames ?? []).filter((exame) => !exame.recebido).map((exame) => exame.tipo),
);

/** Linha do cabeçalho do externo: nome · prontuário · tipos (siglas). */
const resumoDoExterno = computed(() => {
  const dados = store.solicitacao;
  if (!dados) return '';
  const exames = dados.exames.map((exame) => `${exame.tipo} (${exame.siglas.join(', ')})`).join(' + ');
  const prontuario = dados.paciente.prontuario ? `Pront. ${dados.paciente.prontuario}` : 'Sem prontuário';
  return `${dados.paciente.nome} · ${prontuario} · ${exames}`;
});
/** Campos do AGHU que o cabeçalho compacto não mostra, na dica do resumo. */
const detalhesDoExterno = computed(() => campos.value.map((campo) => `${campo.rotulo}: ${campo.valor}`).join('\n'));
/** Prévia do nº interno do exame marcado (gerado de fato só ao concluir). */
const previstoDaSelecao = computed(() => {
  const marcada = store.marcadas[0];
  return marcada ? store.exameDoTipo(marcada.tipo)?.numero_interno_previsto ?? null : null;
});

const resumoDaSelecao = computed(() => {
  const marcadas = store.marcadas;
  if (marcadas.length > 1) {
    const destinos = marcadas.map((item) => `${item.tipo} → ${store.proximoSetor(item)}`).join(' · ');
    return `${marcadas.length} exames: ${marcadas.map((item) => item.tipo).join(' + ')} · próximo setor: ${destinos}`;
  }
  const exame = store.exameDoTipo(marcadas[0].tipo);
  const amostras = exame?.amostras.length ?? 0;
  const checklist = store.semFrascoProprio(marcadas[0].tipo)
    ? 'sem checklist'
    : `checklist ${store.itensConferidos(marcadas[0])} de 3`;
  const previsto = exame?.numero_interno_previsto ? ` · nº ${exame.numero_interno_previsto}` : '';
  return `${marcadas[0].tipo}${previsto}: ${amostras} amostra${amostras === 1 ? '' : 's'} · ${checklist} · próximo setor: ${store.proximoSetor(marcadas[0])}`;
});

// Cada solicitação aberta começa com o texto clínico recolhido.
watch(
  () => store.solicitacao?.codigo,
  () => {
    clinicasExpandidas.value = false;
  },
);

/** Leva a amostra bipada para o centro da tela, mesmo em solicitações com muitas amostras. */
const mostrarAmostraLida = async () => {
  const numero = store.solicitacao?.numero_amostra_lida;
  if (!numero) return;
  await nextTick();
  document.querySelector(`tr.bg-blue-50[data-amostra$="-${numero}"]`)?.scrollIntoView({ block: 'center' });
};

/** Atualiza a lista inicial e avisa se a leitura falhar. */
const atualizarLista = async () => {
  try {
    await store.carregarLista();
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível carregar a lista de solicitações.'));
  }
};

/** Busca a solicitação. O leitor envia Enter, e leituras repetidas são ignoradas durante a busca. */
const buscar = async () => {
  const valor = codigo.value.trim();
  if (!valor) {
    toast.error('Bipe a etiqueta ou digite o código da solicitação.');
    await focarCodigo();
    return;
  }
  if (store.carregando) return;
  try {
    await store.buscar(valor);
  } catch (erro) {
    store.limparConferencia();
    const { tipo, mensagem } = classificarErroDaBusca(erro);
    if (tipo === 'nao_encontrada') {
      toast.warning(mensagem);
    } else {
      toast.error(mensagem);
    }
  }
  await focarCodigo();
  await mostrarAmostraLida();
};

/** Abre pela lista o mesmo fluxo da leitura da etiqueta. */
const abrirDaLista = async (codigoDaLinha: string) => {
  codigo.value = codigoDaLinha;
  await buscar();
};

const voltarParaLista = async () => {
  store.limparConferencia();
  codigo.value = '';
  await focarCodigo();
  await atualizarLista();
};

/** Recebe os exames marcados e abre a tela de recebimento concluído (etiquetas e ficha). */
const concluir = async () => {
  if (store.gravando) return;
  try {
    const gravados = await store.concluirRecebimento();
    toast.success(gravados.length > 1 ? `${gravados.length} exames recebidos.` : 'Recebimento concluído.');
    await router.push({
      path: '/recebimento/concluido',
      query: { exames: gravados.map((exame) => exame.id).join(',') },
    });
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível concluir o recebimento. Tente novamente.'));
  }
};

const abrirModal = () => {
  modalAberto.value = true;
};

/** Depois da não conformidade (e do termo), volta para a lista pronta para a próxima leitura. */
const depoisDaNaoConformidade = async () => {
  codigo.value = '';
  await focarCodigo();
  await atualizarLista();
};

onMounted(async () => {
  try {
    await store.carregarListas();
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível carregar as listas de motivos e procedimentos.'));
  }
  // A tela de recebimento concluído manda a próxima etiqueta lida em ?codigo=.
  const codigoDaRota = typeof route.query.codigo === 'string' ? route.query.codigo : '';
  if (codigoDaRota) {
    codigo.value = codigoDaRota;
    await router.replace({ query: {} });
    await buscar();
  } else {
    await focarCodigo();
  }
  await atualizarLista();
});

// A conferência não fica pendente ao sair da tela.
onUnmounted(() => {
  store.limparConferencia();
});
</script>
