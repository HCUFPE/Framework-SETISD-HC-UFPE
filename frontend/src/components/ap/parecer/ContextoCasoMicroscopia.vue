<template>
  <div class="space-y-4">
    <CabecalhoBancada :caso="caso" />

    <div class="grid gap-4 lg:grid-cols-2">
      <Card>
        <h3 class="mb-3 text-lg font-bold text-gray-800">Macroscopia</h3>
        <!-- O texto do registro já é o da versão vigente do laudo macroscópico. -->
        <RegistrosEtapa :registros="registrosDe('MACROSCOPIA')" vazio="Não registrado: a macroscopia deste caso não tem registro concluído." />
      </Card>
      <Card>
        <h3 class="mb-3 text-lg font-bold text-gray-800">Processamento</h3>
        <RegistrosEtapa :registros="registrosDe('PROCESSAMENTO')" vazio="Não registrado: o processamento deste caso não tem registro concluído." />
      </Card>
    </div>

    <Card>
      <h3 class="mb-3 text-lg font-bold text-gray-800">Materiais</h3>
      <ArvoreMateriais v-if="caso.materiais.length" :itens="caso.materiais" />
      <p v-else class="text-sm text-gray-500">Não registrado: o caso não tem materiais cadastrados.</p>
    </Card>
  </div>
</template>

<script setup lang="ts">
import Card from '../../Card.vue';
import CabecalhoBancada from '../bancada/CabecalhoBancada.vue';
import ArvoreMateriais from '../caso/ArvoreMateriais.vue';
import RegistrosEtapa from '../caso/RegistrosEtapa.vue';
import type { CasoAp, EtapaCodigo } from '../../../types/ap';

/** Contexto do caso para quem escreve ou revisa o parecer: dados AGHU, macro, processamento e materiais. */
const props = defineProps<{ caso: CasoAp }>();

const registrosDe = (etapa: EtapaCodigo) => (props.caso.registros ?? []).filter((registro) => registro.etapa === etapa);
</script>
