<template>
  <fieldset :class="{ 'border-t border-gray-200 pt-3': !separado }" data-testid="dados-complementares">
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

<script setup lang="ts">
import { useRecebimentoStore, type ConferenciaDoExame, type ExameDaSolicitacao, type TipoExame } from '../../stores/recebimento';

/** Peças, urgência, procedimento e exame de origem do recebimento (UC005, UC006). */
defineProps<{
  exame: ExameDaSolicitacao;
  conferencia: ConferenciaDoExame;
  origem: { tipo: TipoExame; numero: string | null } | null;
  /** Em card próprio (externo): sem a linha de separação no topo. */
  separado?: boolean;
}>();

const store = useRecebimentoStore();
</script>
