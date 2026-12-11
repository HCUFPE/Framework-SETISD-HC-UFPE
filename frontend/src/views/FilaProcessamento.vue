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
const CHAVE_STORAGE = 'fila-processamento-v1';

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
  try {
    localStorage.setItem(CHAVE_STORAGE, JSON.stringify({ abas: abas.value, aReceber: aReceber.value, fila: fila.value }));
  } catch {}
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
  } catch {
    return false;
  }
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
    { id: 'r1', numeroInterno: 'HP-0410/26', oQueChega: '2 cassetes', deOnde: 'Macroscopia', enviado: 'Hoje 15:00' },
    { id: 'r2', numeroInterno: 'HP-0405/26', oQueChega: '4 cassetes', deOnde: 'Macroscopia', enviado: 'Hoje 15:12' },
    { id: 'r3', numeroInterno: 'CG-0190/26', oQueChega: '1 frasco de líquido pleural', deOnde: 'Recepção', enviado: 'Hoje 15:20' },
    { id: 'r4', numeroInterno: 'HP-0401/26', oQueChega: 'Bloco B - coloração PAS pedida', deOnde: 'Microscopia', enviado: 'Hoje 11:30' },
  ];
  fila.value = [
    { id: '1', numeroInterno: 'HP-0409/26', paciente: 'Helena D. Lima', urgente: true, chegouEm: 'Hoje 14:50', responsavelStatus: 'livre', detalhe: '3 blocos - H (histotécnico)' },
    { id: '2', numeroInterno: 'HP-0398/26', paciente: 'Rosa M. Teixeira', statusBadge: { texto: 'Recorte do bloco', cor: 'blue' }, substatus: 'Pedido da Microscopia: 3 recorte', chegouEm: 'Hoje 10:45', responsavelStatus: 'livre', detalhe: 'Bloco A - novo recorte' },
    { id: '3', numeroInterno: 'HP-0407/26', paciente: 'Antônio G. Pires', chegouEm: '07/12 17:10', responsavelStatus: 'bloqueado', responsavelNome: 'Jorge Santana', detalhe: '4 blocos - M (manual)' },
    { id: '4', numeroInterno: 'CG-0189/26', paciente: 'Marta C. Nogueira', chegouEm: 'Hoje 10:05', responsavelStatus: 'livre', detalhe: 'Líquido - cell-block' },
    { id: '5', numeroInterno: 'CV-0512/26', paciente: 'Joana P. Leite', chegouEm: 'Hoje 09:40', responsavelStatus: 'livre', detalhe: 'Lâmina citológica - coloração e triagem' },
  ];
  salvarNoStorage();
};

const carregarFila = async () => {
  // 1. Se já confirmou antes, usa o que foi salvo, não reseta o mock
  if (carregarDoStorage()) return;
  try {
    const dados = await fluxoService.listarFilaSetor('processamento');
    if (dados.abas) abas.value = dados.abas;
    aReceber.value = dados.a_receber || dados.aReceber || [];
    fila.value = dados.fila || [];
    if (!fila.value.length) carregarMock();
    else salvarNoStorage();
  } catch (err) {
    console.error('Erro ao carregar fila do Processamento, usando mock:', err);
    carregarMock();
  }
};

const moverParaFila = (item: any) => {
  if (fila.value.find((f) => String(f.id) === String(item.id))) return;
  fila.value = [...fila.value, {
    id: item.id,
    numeroInterno: item.numeroInterno,
    paciente: item.paciente || 'Paciente da recepção',
    chegouEm: 'Agora',
    responsavelStatus: 'livre',
    detalhe: item.oQueChega || item.detalhe || 'Recebido',
  }];
  const aba = abas.value.find((a) => a.key === 'processamento');
  if (aba) aba.count = fila.value.length;
  salvarNoStorage();
};

const handleConfirmarChegada = async (id: string) => {
  const item = aReceber.value.find((i) => String(i.id) === String(id));
  if (!item) return;
  aReceber.value = aReceber.value.filter((i) => String(i.id) !== String(id));
  moverParaFila(item);
  try {
    await fluxoService.confirmarChegadaSetor('processamento', id);
  } catch {
    // Backend com 500: ignora, já salvamos no storage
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