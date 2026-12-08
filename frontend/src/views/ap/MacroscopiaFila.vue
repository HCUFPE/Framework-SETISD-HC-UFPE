<template>
  <FilaSetor
    v-model:situacao="store.situacao"
    prefixo="macro"
    no-setor="a Macroscopia"
    descricao="Casos encaminhados pela Recepção para a bancada de Macroscopia. Urgentes no topo; em seguida, as solicitações mais antigas."
    placeholder="Etiqueta AGHU, nº interno (ex.: HP-0001/26) ou código do item"
    rota-bancada="/macroscopia"
    :itens="store.fila"
    :carregando="store.carregando"
    :carregar="store.carregarFila"
    :registrar-chegada="store.registrarChegada"
  />
</template>

<script setup lang="ts">
import FilaSetor from '../../components/ap/fila/FilaSetor.vue';
import { useMacroscopiaStore } from '../../stores/macroscopia';

const store = useMacroscopiaStore();
</script>
