<template>
  <FilaSetor
    setor-atual="arquivo"
    titulo-fila="Fila do Arquivo"
    subtitulo-fila=""
    placeholder-bipagem="Leitor de código"
    coluna-detalhe-header="Material - Arquivo"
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
const CHAVE_STORAGE = 'fila-arquivo-v1';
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
    { id: 'r1', numeroInterno: 'HP-0380/26', oQueChega: '5 blocos + 6 lâminas', deOnde: 'Microscopia', enviado: 'Hoje 14:40' },
    { id: 'r2', numeroInterno: 'CV-0490/26', oQueChega: '2 lâminas', deOnde: 'Microscopia', enviado: 'Hoje 15:00' },
  ];
  fila.value = [
    { id: '1', numeroInterno: 'HP-0375/26', paciente: 'Paulo R. Mendes', chegouEm: 'Hoje 09:10', responsavelStatus: 'livre', detalhe: 'Blocos + lâminas - arquivar' },
    { id: '2', numeroInterno: 'HP-0370/26', paciente: 'Ana C. Ferreira', chegouEm: 'Hoje 10:30', responsavelStatus: 'livre', detalhe: 'Blocos - arquivar' },
    { id: '3', numeroInterno: 'CV-0485/26', paciente: 'Lúcia H. Prado', chegouEm: '07/12 16:00', responsavelStatus: 'bloqueado', responsavelNome: 'Jorge Santana', detalhe: 'Lâminas - arquivar' },
    { id: '4', numeroInterno: 'HP-0365/26', paciente: 'Carlos E. Silva', chegouEm: '07/12 11:20', responsavelStatus: 'livre', detalhe: 'Blocos + lâminas - arquivar' },
  ];
  salvarNoStorage();
};

const carregarFila = async () => {
  if (carregarDoStorage()) return;
  try {
    const dados = await fluxoService.listarFilaSetor('arquivo');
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
  try { await fluxoService.confirmarChegadaSetor('arquivo', id); } catch {}
};

const handleBipar = async (codigo: string) => {
  const termo = codigo.trim().toLowerCase();
  const itemReceber = aReceber.value.find((i) => (i.numeroInterno ?? '').toLowerCase() === termo || String(i.id).toLowerCase() === termo);
  if (itemReceber) { await handleConfirmarChegada(itemReceber.id); return; }
  const itemFila = fila.value.find((i) => (i.numeroInterno ?? '').toLowerCase() === termo || String(i.id).toLowerCase() === termo);
  if (itemFila) handleAbrirCaso(String(itemFila.id));
  else alert(`Código "${codigo}" não encontrado na fila do Arquivo.`);
};

const handleAbrirCaso = (id: string) => {
  router.push(`/arquivo/${id}`);
};

onMounted(carregarFila);
</script>