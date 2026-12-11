<template>
  <FilaSetor
    setor-atual="processamento"
    titulo-fila="Fila do Processamento"
    subtitulo-fila=""
    placeholder-bipagem="Leitor de código"
    coluna-detalhe-header="Blocos - Processamento"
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

// Lista de exemplo que versões anteriores guardavam no navegador: apaga para não reaparecer.
localStorage.removeItem('fila-processamento-v1');

const abas = ref([
  { key: 'congelacao', label: 'Congelação', count: 0, route: '/filas/congelacao' },
  { key: 'macroscopia', label: 'Macroscopia', count: 0, route: '/filas/macroscopia' },
  { key: 'processamento', label: 'Processamento', count: 0, route: '/filas/processamento' },
  { key: 'ihq', label: 'IHQ', count: 0, route: '/filas/ihq' },
  { key: 'microscopia', label: 'Microscopia', count: 0, route: '/filas/microscopia' },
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
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Não foi possível carregar a fila do Processamento.');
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
    (i) => (i.numeroInterno ?? '').toLowerCase() === termo || String(i.id).toLowerCase() === termo
  );
  if (itemReceber) {
    await handleConfirmarChegada(itemReceber.id);
    return;
  }
  const itemFila = fila.value.find(
    (i) => (i.numeroInterno ?? '').toLowerCase() === termo || String(i.id).toLowerCase() === termo
  );
  if (itemFila) {
    handleAbrirCaso(String(itemFila.id));
  } else {
    alert(`Código "${codigo}" não encontrado na fila do Processamento.`);
  }
};

const handleAbrirCaso = (id: string) => {
  const caso = fila.value.find((i) => String(i.id) === String(id));
  // Citologia (CV) abre a tela "Processamento – citologia".
  if (caso?.numeroInterno?.startsWith('CV-')) {
    router.push(`/citopatologia/${id}`);
  } else {
    router.push(`/processamento/${id}`);
  }
};

onMounted(carregarFila);
</script>