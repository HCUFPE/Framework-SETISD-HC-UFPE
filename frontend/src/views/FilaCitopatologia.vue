<template>
  <FilaSetor
    setor-atual="citopatologia"
    titulo-fila="Fila da Citopatologia"
    subtitulo-fila=""
    placeholder-bipagem="Leitor de código"
    coluna-detalhe-header="Lâminas - Citopatologia"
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
const CHAVE_STORAGE = 'fila-citopatologia-v1';
const abas = ref([
  { key: 'congelacao', label: 'Congelação', count: 1, route: '/filas/congelacao' },
  { key: 'macroscopia', label: 'Macroscopia', count: 6, route: '/filas/macroscopia' },
  { key: 'processamento', label: 'Processamento', count: 5, route: '/filas/processamento' },
  { key: 'ihq', label: 'IHQ', count: 3, route: '/filas/ihq' },
  { key: 'microscopia', label: 'Microscopia', count: 5, route: '/filas/microscopia' },
  { key: 'arquivo', label: 'Arquivo', count: 4, route: '/filas/arquivo' },
]);
const aReceber = ref<any[]>([]);
const fila = ref<any[]>([]);

const salvarNoStorage = () => {
  try { localStorage.setItem(CHAVE_STORAGE, JSON.stringify({ abas: abas.value, aReceber: aReceber.value, fila: fila.value })); } catch {}
};
const carregarDoStorage = () => {
  try {
    const salvo = localStorage.getItem(CHAVE_STORAGE);
    if (!salvo) return false;
    const dados = JSON.parse(salvo);
    if (!dados.fila?.length && !dados.aReceber?.length) return false;
    abas.value = dados.abas || abas.value;
    aReceber.value = dados.aReceber || [];
    fila.value = dados.fila || [];
    return true;
  } catch { return false; }
};

const carregarMock = () => {
  abas.value = [
    { key: 'congelacao', label: 'Congelação', count: 1, route: '/filas/congelacao' },
    { key: 'macroscopia', label: 'Macroscopia', count: 6, route: '/filas/macroscopia' },
    { key: 'processamento', label: 'Processamento', count: 5, route: '/filas/processamento' },
    { key: 'ihq', label: 'IHQ', count: 3, route: '/filas/ihq' },
    { key: 'microscopia', label: 'Microscopia', count: 5, route: '/filas/microscopia' },
    { key: 'arquivo', label: 'Arquivo', count: 4, route: '/filas/arquivo' },
  ];
  aReceber.value = [
    { id: 'r1', numeroInterno: 'CV-0513/26', oQueChega: '1 lâmina de Papanicolaou', deOnde: 'Recepção', enviado: 'Hoje 15:05' },
    { id: 'r2', numeroInterno: 'CV-0514/26', oQueChega: '2 lâminas de punção', deOnde: 'Recepção', enviado: 'Hoje 15:20' },
  ];
  fila.value = [
    { id: '1', numeroInterno: 'CV-0512/26', paciente: 'Joana P. Leite', chegouEm: 'Hoje 09:40', responsavelStatus: 'livre', detalhe: 'Lâmina citológica - coloração e triagem' },
    { id: '2', numeroInterno: 'CV-0508/26', paciente: 'Maria A. Souza', chegouEm: 'Hoje 10:15', responsavelStatus: 'livre', detalhe: 'Papanicolaou - triagem' },
    { id: '3', numeroInterno: 'CV-0501/26', paciente: 'Fernanda L. Costa', chegouEm: '07/12 14:00', responsavelStatus: 'bloqueado', responsavelNome: 'Jorge Santana', detalhe: 'Punção - coloração' },
  ];
  salvarNoStorage();
};

const carregarFila = async () => {
  if (carregarDoStorage()) return;
  try {
    const dados = await fluxoService.listarFilaSetor('citopatologia');
    if (dados.abas) abas.value = dados.abas;
    aReceber.value = dados.a_receber || dados.aReceber || [];
    fila.value = dados.fila || [];
    if (!fila.value.length) carregarMock();
    else salvarNoStorage();
  } catch { carregarMock(); }
};

const moverParaFila = (item: any) => {
  if (fila.value.find((f) => String(f.id) === String(item.id))) return;
  fila.value = [...fila.value, { id: item.id, numeroInterno: item.numeroInterno, paciente: item.paciente || 'Paciente da recepção', chegouEm: 'Agora', responsavelStatus: 'livre', detalhe: item.oQueChega || 'Recebido' }];
  salvarNoStorage();
};

const handleConfirmarChegada = async (id: string) => {
  const item = aReceber.value.find((i) => String(i.id) === String(id));
  if (!item) return;
  aReceber.value = aReceber.value.filter((i) => String(i.id) !== String(id));
  moverParaFila(item);
  try { await fluxoService.confirmarChegadaSetor('citopatologia', id); } catch {}
};

const handleBipar = async (codigo: string) => {
  const termo = codigo.trim().toLowerCase();
  const itemReceber = aReceber.value.find((i) => (i.numeroInterno ?? '').toLowerCase() === termo || String(i.id).toLowerCase() === termo);
  if (itemReceber) { await handleConfirmarChegada(itemReceber.id); return; }
  const itemFila = fila.value.find((i) => (i.numeroInterno ?? '').toLowerCase() === termo || String(i.id).toLowerCase() === termo);
  if (itemFila) handleAbrirCaso(String(itemFila.id));
  else alert(`Código "${codigo}" não encontrado na fila da Citopatologia.`);
};

const handleAbrirCaso = (id: string) => {
  router.push(`/citopatologia/${id}`);
};

onMounted(carregarFila);
</script>