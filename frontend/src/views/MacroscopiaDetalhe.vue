<template>
  <div class="space-y-6">
    <!-- Cabeçalho do Caso -->
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
      <div>
        <div class="flex items-center gap-2.5 flex-wrap">
          <router-link to="/filas/macroscopia" class="text-sm text-gray-500 hover:text-gray-800">
            ← Voltar para Fila
          </router-link>
          <span class="text-gray-300">|</span>
          <h2 class="text-xl font-bold text-gray-900">{{ caso.numeroInterno }}</h2>
          <span v-if="caso.urgente" class="px-2.5 py-0.5 text-xs font-bold rounded-full bg-red-100 text-red-700">
            URGENTE
          </span>
        </div>
        <p class="text-sm text-gray-600 mt-1">
          Prontuário: <strong>{{ caso.prontuario }}</strong> · Origem: {{ caso.origem }}
        </p>
      </div>

      <div class="text-right text-xs text-gray-500">
        <span class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-blue-50 text-blue-800 font-medium">
          Em edição por: {{ caso.responsavel || 'Você' }}
        </span>
      </div>
    </div>

    <!-- Alerta de Bloqueio por outro usuário -->
    <div v-if="caso.bloqueadoPorOutro" class="bg-red-50 border border-red-200 text-red-800 rounded-lg p-4 text-sm">
      Este caso está bloqueado para edição por <strong>{{ caso.responsavel }}</strong>. Você está em modo apenas leitura.
    </div>

    <!-- Amostras Recebidas -->
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm">
      <h3 class="text-base font-semibold text-gray-900 mb-3">Amostras Recebidas</h3>
      <div v-if="caso.amostras.length === 0" class="text-sm text-gray-500">
        Nenhuma amostra vinculada.
      </div>
      <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div
          v-for="amostra in caso.amostras"
          :key="amostra.numero"
          class="border border-gray-200 rounded-md p-3 bg-gray-50"
        >
          <p class="text-xs font-semibold text-gray-500">
            Amostra {{ amostra.numero }} · {{ amostra.sigla }}
          </p>
          <p class="text-sm font-medium text-gray-900 mt-0.5">{{ amostra.material }}</p>
        </div>
      </div>
    </div>

    <!-- Descrição Macroscópica -->
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h3 class="text-base font-semibold text-gray-900">Descrição Macroscópica</h3>
        <div class="flex items-center gap-2">
          <label class="text-xs text-gray-500">Máscara:</label>
          <select
            v-model="mascaraSelecionada"
            @change="aplicarMascara"
            :disabled="caso.bloqueadoPorOutro"
            class="text-sm border border-gray-300 rounded-md px-3 py-1.5 bg-white"
          >
            <option value="Texto livre">Texto livre</option>
            <option value="Biópsia endoscópica">Biópsia endoscópica</option>
            <option value="Peça cirúrgica / ressecção">Peça cirúrgica / ressecção</option>
          </select>
        </div>
      </div>

      <textarea
        v-model="descricaoMacroscopica"
        :disabled="caso.bloqueadoPorOutro"
        rows="6"
        placeholder="Descreva cor, consistência, dimensões, peso e clivagem das amostras..."
        class="w-full border border-gray-300 rounded-md p-3 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
      ></textarea>
    </div>

    <!-- Cassetes Preparados -->
    <div class="bg-white rounded-lg border border-gray-200 p-5 shadow-sm space-y-4">
      <div class="flex items-center justify-between">
        <div>
          <h3 class="text-base font-semibold text-gray-900">Cassetes Gerados</h3>
          <p class="text-xs text-gray-500">Cada cassete gera automaticamente 1 lâmina HE ao concluir.</p>
        </div>
        <button
          v-if="!caso.bloqueadoPorOutro"
          @click="adicionarCassete"
          type="button"
          class="px-3 py-1.5 text-sm font-medium rounded-md bg-blue-600 text-white hover:bg-blue-700"
        >
          + Adicionar Cassete
        </button>
      </div>

      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-gray-200 text-sm">
          <thead class="bg-gray-50 text-xs font-semibold text-gray-600 uppercase">
            <tr>
              <th class="px-3 py-2 text-left">Cassete</th>
              <th class="px-3 py-2 text-left">Amostra</th>
              <th class="px-3 py-2 text-left">Topografia / Material</th>
              <th class="px-3 py-2 text-left">Fragmentos</th>
              <th class="px-3 py-2 text-left">Coloração</th>
              <th class="px-3 py-2 text-right">Ações</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-200">
            <tr v-for="(cassete, idx) in cassetes" :key="idx">
              <td class="px-3 py-2 font-bold text-gray-900">{{ cassete.codigo }}</td>
              <td class="px-3 py-2">
                <input
                  v-model.number="cassete.amostra_numero"
                  type="number"
                  min="1"
                  :disabled="caso.bloqueadoPorOutro"
                  class="w-16 border border-gray-300 rounded px-2 py-1 text-sm"
                />
              </td>
              <td class="px-3 py-2">
                <input
                  v-model="cassete.amostra_topografia"
                  type="text"
                  :disabled="caso.bloqueadoPorOutro"
                  class="w-full border border-gray-300 rounded px-2 py-1 text-sm"
                />
              </td>
              <td class="px-3 py-2">
                <input
                  v-model="cassete.fragmentos"
                  type="text"
                  placeholder="Ex.: 2 frag."
                  :disabled="caso.bloqueadoPorOutro"
                  class="w-28 border border-gray-300 rounded px-2 py-1 text-sm"
                />
              </td>
              <td class="px-3 py-2 text-gray-700">{{ cassete.coloracao }}</td>
              <td class="px-3 py-2 text-right">
                <button
                  v-if="!caso.bloqueadoPorOutro"
                  @click="removerCassete(idx)"
                  type="button"
                  class="text-xs text-red-600 hover:underline"
                >
                  Remover
                </button>
              </td>
            </tr>
            <tr v-if="cassetes.length === 0">
              <td colspan="6" class="px-3 py-6 text-center text-gray-500">
                Nenhum cassete adicionado ainda. Clique em "+ Adicionar Cassete".
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Barra de Ações -->
    <div v-if="!caso.bloqueadoPorOutro" class="flex flex-wrap justify-end gap-3">
      <button
        @click="salvarRascunho"
        :disabled="salvando"
        type="button"
        class="px-4 py-2 text-sm font-medium rounded-md border border-gray-300 bg-white text-gray-700 hover:bg-gray-50"
      >
        Salvar Rascunho
      </button>
      <button
        @click="concluirMacroscopia"
        :disabled="salvando"
        type="button"
        class="px-5 py-2 text-sm font-semibold rounded-md bg-emerald-600 text-white hover:bg-emerald-700"
      >
        Concluir Macroscopia e Enviar ao Processamento
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { fluxoService, CassetePayload } from '../services/fluxoService';

const route = useRoute();
const router = useRouter();
const casoId = String(route.params.id);

const salvando = ref(false);
const mascaraSelecionada = ref('Texto livre');
const descricaoMacroscopica = ref('');
const cassetes = ref<CassetePayload[]>([]);

const caso = ref({
  id: casoId,
  numeroInterno: '...',
  prontuario: '',
  origem: '',
  urgente: false,
  responsavel: '',
  bloqueadoPorOutro: false,
  amostras: [] as Array<{ numero: number; sigla: string; material: string }>,
});

const carregarDetalhe = async () => {
  try {
    const dados = await fluxoService.obterDetalheMacroscopia(casoId);
    caso.value = {
      id: dados.id,
      numeroInterno: dados.numeroInterno,
      prontuario: dados.prontuario,
      origem: dados.origem,
      urgente: dados.urgente,
      responsavel: dados.responsavel,
      bloqueadoPorOutro: dados.bloqueadoPorOutro,
      amostras: dados.amostras || [],
    };
    mascaraSelecionada.value = dados.mascaraUtilizada || 'Texto livre';
    descricaoMacroscopica.value = dados.descricaoMacroscopica || '';
    cassetes.value = (dados.cassetes || []).map((c: any) => ({
      codigo: c.codigo,
      amostra_numero: c.amostraNumero,
      amostra_topografia: c.amostraTopografia,
      fragmentos: c.fragmentos,
      processamento: c.processamento || 'Histotécnico',
      coloracao: c.coloracao || 'HE',
    }));

    if (cassetes.value.length === 0 && caso.value.amostras.length > 0) {
      adicionarCassete();
    }
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Erro ao carregar caso da Macroscopia.');
  }
};

const aplicarMascara = () => {
  if (mascaraSelecionada.value === 'Biópsia endoscópica' && !descricaoMacroscopica.value) {
    descricaoMacroscopica.value =
      'Recebidos fragmentos irregulares de tecido pardacento e elástico, medindo em conjunto 0,5 x 0,4 x 0,2 cm. Todo o material submetido a processamento histológico.';
  } else if (mascaraSelecionada.value === 'Peça cirúrgica / ressecção' && !descricaoMacroscopica.value) {
    descricaoMacroscopica.value =
      'Peça cirúrgica fixada em formol, medindo __ x __ x __ cm e pesando __ g. Superfície externa __. Aos cortes, observa-se __.';
  }
};

const adicionarCassete = () => {
  const proximaLetra = String.fromCharCode(65 + cassetes.value.length);
  const primeiraAmostra = caso.value.amostras[0];
  cassetes.value.push({
    codigo: proximaLetra,
    amostra_numero: primeiraAmostra ? primeiraAmostra.numero : 1,
    amostra_topografia: primeiraAmostra ? primeiraAmostra.material : 'Material principal',
    fragmentos: '1 frag.',
    processamento: 'Histotécnico',
    coloracao: 'HE',
  });
};

const removerCassete = (index: number) => {
  cassetes.value.splice(index, 1);
  cassetes.value.forEach((c, idx) => {
    c.codigo = String.fromCharCode(65 + idx);
  });
};

const salvarRascunho = async () => {
  if (!descricaoMacroscopica.value.trim()) {
    alert('Preencha a descrição macroscópica antes de salvar o rascunho.');
    return;
  }
  salvando.value = true;
  try {
    await fluxoService.salvarRascunhoMacroscopia(casoId, {
      mascara_utilizada: mascaraSelecionada.value,
      descricao_final: descricaoMacroscopica.value,
      cassetes: cassetes.value,
    });
    alert('Rascunho salvo com sucesso no banco de dados!');
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Erro ao salvar rascunho.');
  } finally {
    salvando.value = false;
  }
};

const concluirMacroscopia = async () => {
  if (!descricaoMacroscopica.value.trim()) {
    alert('Preencha a descrição macroscópica antes de concluir.');
    return;
  }
  if (cassetes.value.length === 0) {
    alert('Adicione pelo menos 1 cassete antes de concluir.');
    return;
  }
  salvando.value = true;
  try {
    const res = await fluxoService.concluirMacroscopia(casoId, {
      mascara_utilizada: mascaraSelecionada.value,
      descricao_final: descricaoMacroscopica.value,
      cassetes: cassetes.value,
    });
    alert(
      `Macroscopia concluída! Lâminas HE geradas: ${(res.laminas_he_geradas || []).join(', ')}. Encaminhado ao Processamento.`
    );
    router.push('/filas/macroscopia');
  } catch (err: any) {
    alert(err?.response?.data?.detail || 'Erro ao concluir macroscopia.');
  } finally {
    salvando.value = false;
  }
};

onMounted(carregarDetalhe);
</script>