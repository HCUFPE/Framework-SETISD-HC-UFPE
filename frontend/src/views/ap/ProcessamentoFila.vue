<template>
  <FilaSetor
    v-model:situacao="store.situacao"
    prefixo="proc"
    no-setor="o Processamento"
    descricao="Casos com a macroscopia concluída, aguardando a geração das lâminas. Urgentes no topo; em seguida, as solicitações mais antigas."
    placeholder="Etiqueta AGHU, nº interno (ex.: HP-0001/26) ou código do cassete"
    rota-bancada="/processamento"
    :itens="store.fila"
    :carregando="store.carregando"
    :carregar="store.carregarFila"
    :registrar-chegada="store.registrarChegada"
  />
</template>

<script setup lang="ts">
import FilaSetor from '../../components/ap/fila/FilaSetor.vue';
import { useProcessamentoStore } from '../../stores/processamento';

const store = useProcessamentoStore();
</script>
