<template>
  <section
    class="bg-white rounded-lg shadow-paper px-5 py-4 space-y-4"
    :class="{ 'opacity-70': !exame.recebido && !conferencia.receber }"
    data-testid="exame-conferencia"
    :data-tipo="exame.tipo"
  >
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="text-lg font-bold text-gray-800">
          <template v-if="total > 1">Exame {{ indice + 1 }} · </template>{{ exame.tipo }} · {{ exame.nome_exame }}
        </h2>
        <p class="text-sm text-gray-500">
          sigla {{ exame.siglas.join(', ') }} · lab. {{ exame.codigo_lab }}
          <template v-if="exame.prefixo !== exame.tipo"> · numeração {{ exame.prefixo }}</template>
        </p>
      </div>
      <div v-if="exame.recebido" class="text-right" data-testid="exame-recebido">
        <span class="px-2 py-0.5 rounded-full bg-green-100 text-xs font-bold text-green-800">Recebido</span>
        <p class="mt-1 text-lg font-extrabold text-green-900">{{ exame.recebido.numero_interno }}</p>
        <p class="text-xs text-gray-600">
          por {{ exame.recebido.recebido_por }} em {{ formatarMomento(exame.recebido.recebido_em) }}
        </p>
      </div>
      <label
        v-else-if="exame.recebivel && total > 1"
        class="flex items-center gap-2 text-sm font-bold text-gray-800 cursor-pointer min-h-11"
      >
        <input v-model="conferencia.receber" type="checkbox" class="h-5 w-5" data-testid="receber-exame">
        Receber agora
      </label>
      <span v-else-if="!exame.recebivel" class="text-sm text-gray-600">Todas as amostras do exame são recebidas juntas</span>
    </div>

    <p
      v-if="exame.motivo_bloqueio && !exame.recebido"
      class="px-3 py-2 rounded-md border border-orange-300 bg-orange-50 text-sm font-medium text-orange-900"
      data-testid="bloqueio-exame"
    >
      {{ exame.motivo_bloqueio }}
    </p>

    <p
      v-if="exame.tipo === 'CO' && !exame.recebido"
      class="px-3 py-2 rounded-md border border-red-300 bg-red-50 text-sm font-medium text-red-900"
      data-testid="aviso-congelacao"
    >
      Congelação: ao concluir, acione o residente de plantão, o patologista e o técnico. O CO segue direto para a fila
      da Congelação, sem Macroscopia nem Processamento.
    </p>

    <p
      v-if="semFrasco"
      class="px-3 py-2 rounded-md border border-gray-200 bg-gray-100 text-sm text-gray-700"
      data-testid="ihq-sem-frasco"
    >
      Sem frasco próprio: a IHQ usa o material do {{ origem?.tipo }} desta solicitação. Não há conferência física;
      o vínculo é criado automaticamente no recebimento.
    </p>

    <div v-else class="overflow-x-auto">
      <table class="w-full text-sm">
        <thead>
          <tr class="text-xs font-bold tracking-wider text-left text-gray-500 uppercase border-b border-gray-200 bg-gray-50">
            <th class="px-3 py-2 w-24">Amostra</th>
            <th class="px-3 py-2">Descrição (AGHU)</th>
            <th class="px-3 py-2 w-56">Status no AGHU</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-gray-100">
          <tr
            v-for="amostra in exame.amostras"
            :key="amostra.numero_amostra"
            :data-amostra="`${exame.tipo}-${amostra.numero_amostra}`"
            :class="{ 'bg-blue-50': amostra.numero_amostra === amostraLida }"
          >
            <td class="px-3 py-2 align-top">
              <span class="font-bold">{{ amostra.numero_amostra }}</span>
              <span v-if="exame.siglas.length > 1" class="block text-xs text-gray-500">{{ amostra.sigla_exame }}</span>
              <span v-if="amostra.numero_amostra === amostraLida" class="block text-xs font-bold text-blue-700">Lida agora</span>
            </td>
            <td class="px-3 py-2 align-top">
              <template v-if="amostra.descricao_material">{{ amostra.descricao_material }}</template>
              <template v-else-if="amostra.material_informado">
                {{ amostra.material_informado }}
                <span class="block text-xs text-gray-500">Informado na recepção</span>
              </template>
              <template v-else>
                <span class="inline-block px-2 py-0.5 rounded-full bg-red-100 text-xs font-bold text-red-800">
                  Sem descrição no AGHU
                </span>
                <template v-if="editavel">
                  <label :for="`material-${exame.tipo}-${amostra.numero_amostra}`" class="block mt-2 mb-1 text-xs font-medium text-gray-700">
                    Informe o material do frasco
                  </label>
                  <input
                    :id="`material-${exame.tipo}-${amostra.numero_amostra}`"
                    v-model="conferencia.descricoes[amostra.numero_amostra]"
                    type="text"
                    maxlength="200"
                    class="form-control"
                  >
                </template>
              </template>
              <p v-if="amostra.motivo_bloqueio && !exame.recebido" class="mt-1 text-xs font-medium text-red-700">
                {{ amostra.motivo_bloqueio }}
              </p>
            </td>
            <td class="px-3 py-2 align-top">
              <span
                class="inline-block px-2 py-0.5 rounded-full text-xs font-bold whitespace-nowrap"
                :class="amostra.motivo_bloqueio ? 'bg-gray-200 text-gray-700' : 'bg-green-100 text-green-800'"
              >
                {{ amostra.cod_status_item }} · {{ amostra.status_item_exame }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <template v-if="editavel">
      <fieldset v-if="!semFrasco" class="border-t border-gray-200 pt-3" data-testid="checklist">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <legend class="text-base font-bold text-gray-800">
            Checklist {{ total > 1 ? `do ${exame.tipo}` : 'do recebimento' }} (obrigatório)
          </legend>
          <button
            type="button"
            class="px-4 py-2 rounded border border-paper-primary bg-white text-sm font-bold text-paper-primary-hover hover:bg-cyan-50"
            data-testid="marcar-todos"
            @click="store.marcarTodos(conferencia)"
          >
            {{ todosMarcados ? 'Desmarcar todos' : 'Marcar todos' }}
          </button>
        </div>
        <div class="flex flex-wrap gap-x-8 gap-y-1 mt-2 text-sm text-gray-800">
          <label class="flex items-center gap-2 min-h-11 cursor-pointer">
            <input v-model="conferencia.siglaConfere" type="checkbox" class="h-5 w-5">
            Siglas conferem com o conteúdo dos frascos
          </label>
          <label class="flex items-center gap-2 min-h-11 cursor-pointer">
            <input v-model="conferencia.descricaoConfere" type="checkbox" class="h-5 w-5">
            Descrições conferem com os frascos
          </label>
          <label class="flex items-center gap-2 min-h-11 cursor-pointer">
            <input v-model="conferencia.recipientesConfere" type="checkbox" class="h-5 w-5">
            Nº de recipientes confere ({{ exame.amostras.length }})
          </label>
        </div>
      </fieldset>

      <fieldset v-if="store.ehExterno" class="border-t border-gray-200 pt-3" data-testid="como-chegou">
        <legend class="text-base font-bold text-gray-800">Como o material chegou (Paciente Externo)</legend>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3 mt-2">
          <label
            v-for="caminho in CAMINHOS_EXTERNOS"
            :key="caminho.valor"
            class="flex items-start gap-2 px-3 py-2 rounded-md border text-sm min-h-11"
            :class="
              caminhoValido(caminho.valor, exame.tipo)
                ? conferencia.caminhoExterno === caminho.valor
                  ? 'border-paper-primary bg-cyan-50 cursor-pointer'
                  : 'border-gray-200 cursor-pointer'
                : 'border-gray-200 bg-gray-50 text-gray-400 cursor-not-allowed'
            "
            :data-caminho="caminho.valor"
          >
            <input
              v-model="conferencia.caminhoExterno"
              type="radio"
              class="h-5 w-5 mt-0.5"
              :name="`caminho-${exame.tipo}`"
              :value="caminho.valor"
              :disabled="!caminhoValido(caminho.valor, exame.tipo)"
            >
            <span>
              <span class="block font-bold">{{ caminho.rotulo }}</span>
              <span class="block text-xs" :class="caminhoValido(caminho.valor, exame.tipo) ? 'text-gray-600' : ''">
                {{ caminho.descricao }}
              </span>
            </span>
          </label>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mt-3">
          <div class="form-group">
            <span class="form-label">Etapas feitas fora</span>
            <div class="flex flex-wrap items-center gap-4 mt-2 text-sm">
              <label v-for="etapa in ETAPAS_FEITAS_FORA" :key="etapa.valor" class="flex items-center gap-2 min-h-11 cursor-pointer">
                <input v-model="conferencia.etapasFeitasFora" type="checkbox" class="h-5 w-5" :value="etapa.valor">
                {{ etapa.rotulo }}
              </label>
            </div>
          </div>
          <div class="form-group">
            <label :for="`referencia-externa-${exame.tipo}`" class="form-label">Referência do exame de origem</label>
            <input
              :id="`referencia-externa-${exame.tipo}`"
              v-model="conferencia.referenciaExterna"
              type="text"
              maxlength="200"
              autocomplete="off"
              placeholder="Instituição e nº do bloco ou lâmina"
              class="form-control"
              data-testid="referencia-externa"
            >
          </div>
          <div class="form-group">
            <label :for="`cmce-${exame.tipo}`" class="form-label">Nº do agendamento no CMCE</label>
            <input
              :id="`cmce-${exame.tipo}`"
              v-model="conferencia.numeroCmce"
              type="text"
              maxlength="30"
              autocomplete="off"
              class="form-control"
              data-testid="numero-cmce"
            >
          </div>
        </div>
      </fieldset>

      <fieldset class="border-t border-gray-200 pt-3" data-testid="dados-complementares">
        <legend class="text-base font-bold text-gray-800">Dados complementares {{ exame.tipo === 'HP' ? 'do HP' : '' }}</legend>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mt-2">
          <div v-if="exame.tipo === 'HP'" class="form-group">
            <label :for="`pecas-${exame.tipo}`" class="form-label">Quantidade de peças</label>
            <input
              :id="`pecas-${exame.tipo}`"
              v-model.number="conferencia.quantidadePecas"
              type="number"
              min="1"
              step="1"
              class="form-control"
              data-testid="quantidade-pecas"
            >
          </div>
          <div class="form-group">
            <span class="form-label">Urgência</span>
            <p v-if="exame.tipo === 'CO'" class="mt-2 text-sm font-bold text-red-700">Sim (congelação é sempre urgente)</p>
            <div v-else class="flex items-center gap-4 mt-2 text-sm">
              <label class="flex items-center gap-1"><input v-model="conferencia.urgente" type="radio" :name="`urgencia-${exame.tipo}`" :value="true"> Sim</label>
              <label class="flex items-center gap-1"><input v-model="conferencia.urgente" type="radio" :name="`urgencia-${exame.tipo}`" :value="false"> Não</label>
            </div>
          </div>
          <div v-if="exame.tipo === 'HP'" class="form-group">
            <label :for="`procedimento-${exame.tipo}`" class="form-label">
              Procedimento{{ exame.procedimento_sugerido_id ? ' (pela sigla)' : '' }}
            </label>
            <select
              :id="`procedimento-${exame.tipo}`"
              v-model="conferencia.procedimentoId"
              class="form-control"
              data-testid="procedimento"
            >
              <option :value="null" disabled>Selecione o procedimento</option>
              <option v-for="procedimento in store.procedimentosHp" :key="procedimento.id" :value="procedimento.id">
                {{ procedimento.descricao }}
              </option>
            </select>
          </div>
          <div v-if="exame.tipo === 'IHQ' || origem" class="form-group">
            <label :for="`origem-${exame.tipo}`" class="form-label">{{ origem ? `${origem.tipo} de origem` : 'HP de origem, se houver' }}</label>
            <input
              v-if="origem"
              :id="`origem-${exame.tipo}`"
              type="text"
              readonly
              :value="origem.numero ?? `${origem.tipo} deste recebimento`"
              class="form-control bg-gray-100"
            >
            <template v-else>
              <input
                :id="`origem-${exame.tipo}`"
                v-model="conferencia.referenciaHp"
                type="text"
                maxlength="30"
                autocomplete="off"
                placeholder="Ex.: HP-2025/24"
                class="form-control"
              >
              <p v-if="!store.referenciaHpValida(conferencia)" class="mt-1 text-sm font-medium text-red-700">
                Use o formato HP-AAAA/N.
              </p>
            </template>
          </div>
        </div>
      </fieldset>
    </template>

    <dl v-else-if="exame.recebido" class="flex flex-wrap gap-x-6 gap-y-1 text-sm text-gray-600 border-t border-gray-100 pt-3">
      <div v-if="exame.recebido.quantidade_pecas"><dt class="inline">Peças: </dt><dd class="inline font-medium">{{ exame.recebido.quantidade_pecas }}</dd></div>
      <div v-if="exame.recebido.procedimento"><dt class="inline">Procedimento: </dt><dd class="inline font-medium">{{ exame.recebido.procedimento }}</dd></div>
      <div v-if="exame.recebido.numero_exame_origem"><dt class="inline">Origem: </dt><dd class="inline font-medium">{{ exame.recebido.numero_exame_origem }}</dd></div>
      <div v-if="exame.recebido.referencia_hp"><dt class="inline">HP de origem: </dt><dd class="inline font-medium">{{ exame.recebido.referencia_hp }}</dd></div>
      <div v-if="exame.recebido.caminho_externo">
        <dt class="inline">Externo: </dt><dd class="inline font-medium">{{ rotuloDoCaminho(exame.recebido.caminho_externo) }}</dd>
      </div>
      <div v-if="exame.recebido.referencia_externa"><dt class="inline">Origem externa: </dt><dd class="inline font-medium">{{ exame.recebido.referencia_externa }}</dd></div>
      <div v-if="exame.recebido.numero_cmce"><dt class="inline">CMCE: </dt><dd class="inline font-medium">{{ exame.recebido.numero_cmce }}</dd></div>
      <div v-if="exame.recebido.urgente"><dd class="inline font-bold text-red-700">Urgente</dd></div>
      <div>
        <router-link :to="`/recebimento/concluido?exames=${exame.recebido.id}`" class="font-bold text-paper-primary-hover hover:underline">
          Etiquetas e ficha
        </router-link>
      </div>
    </dl>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import {
  CAMINHOS_EXTERNOS,
  caminhoValido,
  ETAPAS_FEITAS_FORA,
  formatarMomento,
  TOTAL_ITENS_CHECKLIST,
  useRecebimentoStore,
  type CaminhoExterno,
  type ConferenciaDoExame,
  type ExameDaSolicitacao,
} from '../../stores/recebimento';

const props = defineProps<{
  exame: ExameDaSolicitacao;
  conferencia: ConferenciaDoExame;
  indice: number;
  total: number;
  amostraLida: number | null;
}>();

const store = useRecebimentoStore();

/** Só o exame recebível e marcado para receber mostra o checklist e os dados complementares. */
const editavel = computed(() => props.exame.recebivel && props.conferencia.receber);
const origem = computed(() => (props.exame.recebido ? null : store.origemDoExame(props.exame.tipo)));
const semFrasco = computed(() => editavel.value && store.semFrascoProprio(props.exame.tipo));
/** Nome do caminho do externo para o exame já recebido. */
const rotuloDoCaminho = (caminho: CaminhoExterno) =>
  CAMINHOS_EXTERNOS.find((item) => item.valor === caminho)?.rotulo ?? caminho;
const todosMarcados = computed(() => store.itensConferidos(props.conferencia) === TOTAL_ITENS_CHECKLIST);
</script>
