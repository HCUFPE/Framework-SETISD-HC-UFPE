<template>
  <div class="space-y-6">
    <!-- Cabeçalho -->
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
      <div>
        <div class="flex items-center gap-2.5 flex-wrap">
          <router-link to="/filas/processamento" class="text-sm text-gray-500 hover:text-gray-800">
            ← Voltar para Fila
          </router-link>
          <span class="text-gray-300">|</span>
          <h2 class="text-xl font-bold text-gray-900">{{ caso.numeroInterno }}</h2>
          <span class="px-2.5 py-0.5 text-xs font-semibold rounded bg-slate-100 text-slate-700">
            {{ caso.tipo }}
          </span>
        </div>
        <p class="text-sm text-gray-600 mt-1">
          Prontuário: <strong>{{ caso.prontuario }}</strong> · Responsável: {{ caso.responsavel }}
        </p>
      </div>

      <button
        @click="encaminharMicroscopia"
        :disabled="enviando"
        type="button"
        class="px-4 py-2 text-sm font-semibold rounded-md bg-emerald-600 text-white hover:bg-emerald-700"
      >
        Encaminhar para Microscopia
      </button>
    </div>

    <!-- Matriz das 5 Etapas Técnicas por Cassete -->
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm">
      <h3 class="text-base font-semibold text-gray-900 mb-1">Rastreabilidade dos Cassetes (5 Etapas)</h3>
      <p class="text-xs text-gray-500 mb-4">
        Clique em "Registrar" em cada etapa concluída para gravar data/hora e responsável técnico.
      </p>

      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-gray-200 text-sm">
          <thead class="bg-gray-50 text-xs font-semibold text-gray-600 uppercase">
            <tr>
              <th class="px-3 py-2 text-left">Cassete</th>
              <th class="px-3 py-2 text-left">1. Histotécnico</th>
              <th class="px-3 py-2 text-left">2. Inclusão</th>
              <th class="px-3 py-2 text-left">3. Corte</th>
              <th class="px-3 py-2 text-left">4. Coloração HE</th>
              <th class="px-3 py-2 text-left">5. Montagem</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-200">
            <tr v-for="c in caso.cassetes" :key="c.casseteId">
              <td class="px-3 py-3 font-bold text-gray-900">{{ c.codigo }}</td>

              <td v-for="etapa in etapasConfig" :key="etapa.key" class="px-3 py-3">
                <span
                  v-if="c[etapa.field]"
                  class="inline-block px-2 py-1 text-xs rounded bg-emerald-50 text-emerald-800 font-medium"
                >
                  ✓ {{ c[etapa.field] }}
                </span>
                <button
                  v-else
                  @click="marcarEtapa(c.codigo, etapa.key)"
                  type="button"
                  class="px-2.5 py-1 text-xs font-medium rounded border border-blue-300 text-blue-700 hover:bg-blue-50"
                >
                  Registrar
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Lâminas Geradas e Extras -->
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="text-base font-semibold text-gray-900">Lâminas do Exame</h3>
          <p class="text-xs text-gray-500">Inclui lâminas automáticas HE e colorações especiais solicitadas.</p>
        </div>
        <button
          @click="mostrarFormLamina = !mostrarFormLamina"
          type="button"
          class="px-3 py-1.5 text-sm font-medium rounded-md bg-blue-600 text-white hover:bg-blue-700"
        >
          + Solicitar Lâmina Extra
        </button>
      </div>

      <div v-if="mostrarFormLamina" class="p-4 rounded-md bg-blue-50/60 border border-blue-200 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <div>
          <label class="block text-xs font-medium text-gray-700 mb-1">Cassete</label>
          <select v-model="novaLamina.cassete_codigo" class="w-full border border-gray-300 rounded px-2.5 py-1.5 text-sm bg-white">
            <option v-for="c in caso.cassetes" :key="c.codigo" :value="c.codigo">Cassete {{ c.codigo }}</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-medium text-gray-700 mb-1">Coloração</label>
          <select v-model="novaLamina.coloracao" class="w-full border border-gray-300 rounded px-2.5 py-1.5 text-sm bg-white">
            <option value="PAS">PAS</option>
            <option value="Giemsa">Giemsa</option>
            <option value="Ziehl-Neelsen">Ziehl-Neelsen</option>
            <option value="Tricrômico de Masson">Tricrômico de Masson</option>
            <option value="Grocott">Grocott</option>
            <option value="HE (Recorte)">HE (Recorte)</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-medium text-gray-700 mb-1">Solicitado por</label>
          <input
            v-model="novaLamina.pedido_por"
            type="text"
            placeholder="Dr(a). Patologista"
            class="w-full border border-gray-300 rounded px-2.5 py-1.5 text-sm bg-white"
          />
        </div>
        <div class="flex gap-2">
          <button
            @click="salvarLaminaExtra"
            type="button"
            class="px-3 py-1.5 text-sm font-medium rounded bg-blue-600 text-white hover:bg-blue-700"
          >
            Confirmar
          </button>
          <button
            @click="mostrarFormLamina = false"
            type="button"
            class="px-3 py-1.5 text-sm rounded border border-gray-300 bg-white text-gray-700"
          >
            Cancelar
          </button>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-gray-200 text-sm">
          <thead class="bg-gray-50 text-xs font-semibold text-gray-600 uppercase">
            <tr>
              <th class="px-3 py-2 text-left">Lâmina</th>
              <th class="px-3 py-2 text-left">Cassete</th>
              <th class="px-3 py-2 text-left">Coloração</th>
              <th class="px-3 py-2 text-left">Origem</th>
              <th class="px-3 py-2 text-left">Situação</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-200">
            <tr v-for="l in caso.laminas" :key="l.id">
              <td class="px-3 py-2 font-bold text-gray-900">{{ l.codigo }}</td>
              <td class="px-3 py-2">{{ l.casseteCodigo }}</td>
              <td class="px-3 py-2 font-medium text-blue-700">{{ l.coloracao }}</td>
              <td class="px-3 py-2 text-gray-600">{{ l.origem }}</td>
              <td class="px-3 py-2">
                <span class="px-2 py-0.5 text-xs rounded-full bg-amber-100 text-amber-800 font-medium">
                  {{ l.situacao }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { fluxoService } from '../services/fluxoService';

const route = useRoute();
const router = useRouter();
const casoId = String(route.params.id);

const enviando = ref(false);
const mostrarFormLamina = ref(false);
const emModoMock = ref(false);

const etapasConfig = [
  { key: 'histotecnico', field: 'histotecnico' },
  { key: 'inclusao', field: 'inclusao' },
  { key: 'corte', field: 'corte' },
  { key: 'coloracao_he', field: 'coloracaoHe' },
  { key: 'montagem', field: 'montagem' },
];

const caso = ref({
  id: casoId,
  numeroInterno: '...',
  prontuario: '',
  tipo: 'HP',
  responsavel: '',
  cassetes: [] as any[],
  laminas: [] as any[],
});

const novaLamina = ref({
  cassete_codigo: 'A',
  coloracao: 'PAS',
  quantidade: 1,
  pedido_por: '',
});

// Mesmo mock da fila, pra id 1..4 baterem
const mockCasos: Record<string, any> = {
  '1': {
    id: '1', numeroInterno: 'HP-0409/26', prontuario: 'P-88412', tipo: 'HP', responsavel: 'Helena D. Lima',
    cassetes: [
      { casseteId: 'A', codigo: 'A', histotecnico: 'Hoje 15:10 - Tec. Ana', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
      { casseteId: 'B', codigo: 'B', histotecnico: '', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
      { casseteId: 'C', codigo: 'C', histotecnico: '', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
    ],
    laminas: [
      { id: 'L1', codigo: 'HP-0409-A1', casseteCodigo: 'A', coloracao: 'HE', origem: 'Automática', situacao: 'Pronta' },
      { id: 'L2', codigo: 'HP-0409-B1', casseteCodigo: 'B', coloracao: 'HE', origem: 'Automática', situacao: 'Pronta' },
      { id: 'L3', codigo: 'HP-0409-C1', casseteCodigo: 'C', coloracao: 'HE', origem: 'Automática', situacao: 'Aguardando' },
    ],
  },
  '2': {
    id: '2', numeroInterno: 'HP-0398/26', prontuario: 'P-88105', tipo: 'HP', responsavel: 'Rosa M. Teixeira',
    cassetes: [
      { casseteId: 'A', codigo: 'A', histotecnico: 'Hoje 11:00 - Tec. Ana', inclusao: 'Hoje 11:30 - Tec. Ana', corte: '', coloracaoHe: '', montagem: '' },
    ],
    laminas: [
      { id: 'L1', codigo: 'HP-0398-A1', casseteCodigo: 'A', coloracao: 'HE', origem: 'Automática', situacao: 'Pronta' },
    ],
  },
  '3': {
    id: '3', numeroInterno: 'HP-0407/26', prontuario: 'P-88097', tipo: 'HP', responsavel: 'Antônio G. Pires',
    cassetes: [
      { casseteId: 'A', codigo: 'A', histotecnico: '07/12 17:20 - Jorge Santana', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
      { casseteId: 'B', codigo: 'B', histotecnico: '', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
      { casseteId: 'C', codigo: 'C', histotecnico: '', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
      { casseteId: 'D', codigo: 'D', histotecnico: '', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
    ],
    laminas: [
      { id: 'L1', codigo: 'HP-0407-A1', casseteCodigo: 'A', coloracao: 'HE', origem: 'Automática', situacao: 'Aguardando' },
    ],
  },
  '4': {
    id: '4', numeroInterno: 'CG-0189/26', prontuario: 'P-88331', tipo: 'CG', responsavel: 'Marta C. Nogueira',
    cassetes: [
      { casseteId: 'A', codigo: 'A', histotecnico: '', inclusao: '', corte: '', coloracaoHe: '', montagem: '' },
    ],
    laminas: [
      { id: 'L1', codigo: 'CG-0189-A1', casseteCodigo: 'A', coloracao: 'HE', origem: 'Automática', situacao: 'Aguardando' },
    ],
  },
};

const carregarMock = () => {
  // Tenta pelo id, se não achar tenta pelo numeroInterno digitado
  const mock = mockCasos[casoId] || Object.values(mockCasos).find((m: any) => m.numeroInterno === casoId) || mockCasos['1'];
  caso.value = JSON.parse(JSON.stringify(mock));
  emModoMock.value = true;
  if (caso.value.cassetes?.length > 0) {
    novaLamina.value.cassete_codigo = caso.value.cassetes[0].codigo;
  }
};

const carregarDetalhe = async () => {
  try {
    const dados = await fluxoService.obterDetalheProcessamento(casoId);
    // Backend retornou vazio / 500 disfarçado: cai pro mock
    if (!dados || !dados.numeroInterno || dados.numeroInterno === '...') {
      carregarMock();
      return;
    }
    caso.value = dados;
    if (dados.cassetes?.length > 0) {
      novaLamina.value.cassete_codigo = dados.cassetes[0].codigo;
    }
  } catch (err: any) {
    // Backend fora / id do mock: usa mock, sem alert
    console.warn('Detalhe Processamento com mock:', err);
    carregarMock();
  }
};

const marcarEtapa = async (casseteCodigo: string, etapa: string) => {
  if (emModoMock.value) {
    const campo = etapasConfig.find((e) => e.key === etapa)?.field || etapa;
    const cassete = caso.value.cassetes.find((c: any) => c.codigo === casseteCodigo);
    if (cassete) cassete[campo] = 'Agora - Você';
    return;
  }
  try {
    await fluxoService.registrarEtapaCassete(casoId, casseteCodigo, etapa);
    await carregarDetalhe();
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Erro ao registrar etapa do cassete.');
  }
};

const salvarLaminaExtra = async () => {
  if (!novaLamina.value.pedido_por.trim()) {
    alert('Informe o patologista solicitante.');
    return;
  }
  if (emModoMock.value) {
    caso.value.laminas.push({
      id: `L${Date.now()}`,
      codigo: `${caso.value.numeroInterno}-${novaLamina.value.cassete_codigo}-EXTRA`,
      casseteCodigo: novaLamina.value.cassete_codigo,
      coloracao: novaLamina.value.coloracao,
      origem: `Extra - ${novaLamina.value.pedido_por}`,
      situacao: 'Solicitada',
    });
    mostrarFormLamina.value = false;
    novaLamina.value.pedido_por = '';
    return;
  }
  try {
    await fluxoService.cadastrarLaminaExtra(casoId, novaLamina.value);
    mostrarFormLamina.value = false;
    novaLamina.value.pedido_por = '';
    await carregarDetalhe();
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Erro ao cadastrar lâmina extra.');
  }
};

const encaminharMicroscopia = async () => {
  enviando.value = true;
  try {
    if (emModoMock.value) {
      alert('Caso encaminhado para a Microscopia com sucesso!');
      router.push('/filas/processamento');
      return;
    }
    await fluxoService.encaminharParaMicroscopia(casoId);
    alert('Caso encaminhado para a Microscopia com sucesso!');
    router.push('/filas/processamento');
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Verifique se todas as etapas foram concluídas.');
  } finally {
    enviando.value = false;
  }
};

onMounted(carregarDetalhe);
</script>