<template>
  <FilaSetor
    setor-atual="processamento"
    titulo-fila="Fila do Processamento · por urgência e chegada"
    subtitulo-fila="Cassetes aguardando etapas técnicas até a montagem de lâminas"
    placeholder-bipagem="Bipar etiqueta ou código interno do cassete..."
    coluna-detalhe-header="Cassetes · próxima etapa"
    :abas="abas"
    :a-receber="aReceber"
    :fila="fila"
    @confirmar-chegada="handleConfirmarChegada"
    @bipar="handleBipar"
    @abrir-caso="handleAbrirCaso"
  />
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import FilaSetor from '../components/FilaSetor.vue';
import { fluxoService } from '../services/fluxoService';

const router = useRouter();
const abas = ref([
  { key: 'macroscopia', label: 'Macroscopia', count: 0, route: '/filas/macroscopia' },
  { key: 'processamento', label: 'Processamento', count: 0, route: '/filas/processamento' },
  { key: 'ihq', label: 'IHQ', count: 0, route: '/filas/ihq' },
  { key: 'microscopia', label: 'Microscopia', count: 0, route: '/filas/microscopia' },
  { key: 'citopatologia', label: 'Citopatologia', count: 0, route: '/filas/citopatologia' },
  { key: 'arquivo', label: 'Arquivo', count: 0, route: '/filas/arquivo' },
]);
const aReceber = ref<any[]>([]);
const fila = ref<any[]>([]);

const carregarFila = async () => {
  try {
    const dados = await fluxoService.listarFilaSetor('processamento');
    if (dados.abas) abas.value = dados.abas;
    aReceber.value = dados.a_receber || [];
    fila.value = dados.fila || [];
  } catch (err) {
    console.error('Erro ao carregar fila do Processamento:', err);
  }
};

const handleConfirmarChegada = async (id: string) => {
  try {
    await fluxoService.confirmarChegadaSetor('processamento', id);
    await carregarFila();
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Erro ao confirmar chegada no Processamento.');
  }
};

const handleBipar = async (codigo: string) => {
  const termo = codigo.trim().toLowerCase();
  const itemReceber = aReceber.value.find(
    (i) => i.numeroInterno.toLowerCase() === termo || i.id === termo
  );
  if (itemReceber) {
    await handleConfirmarChegada(itemReceber.id);
    return;
  }
  const itemFila = fila.value.find(
    (i) => i.numeroInterno.toLowerCase() === termo || i.id === termo
  );
  if (itemFila) {
    router.push(`/processamento/${itemFila.id}`);
  } else {
    alert(`Código "${codigo}" não encontrado na fila do Processamento.`);
  }
};

const handleAbrirCaso = (id: string) => {
  router.push(`/processamento/${id}`);
};

onMounted(carregarFila);
</script>