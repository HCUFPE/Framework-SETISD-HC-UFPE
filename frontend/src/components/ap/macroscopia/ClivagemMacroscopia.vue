<template>
  <Card>
    <div class="flex flex-wrap items-center gap-3">
      <h3 class="text-lg font-bold text-gray-800">Clivagem em cassetes *</h3>
      <span class="text-sm text-gray-500" aria-live="polite">{{ cassetes.length ? totaisClivagem(cassetes) : 'Nenhum cassete registrado' }}</span>
      <Button v-if="editavel" size="sm" variant="secondary" class="ml-auto" :loading="ocupado === 'atalho'" @click="umPorAmostra">
        Um cassete por amostra
      </Button>
    </div>
    <p class="text-sm text-gray-500">
      As letras seguem o caso inteiro (a amostra 2 continua de onde a 1 parou). Para subdividir, renomeie para B1 e acrescente B2, B3…
    </p>

    <section v-for="(amostra, indice) in amostras" :key="amostra.codigoAmostra" class="mt-4 rounded-md border border-gray-200 bg-gray-50 p-3"
             :aria-labelledby="`clivagem-amostra-${indice}`">
      <div class="flex flex-wrap items-center gap-2">
        <h4 :id="`clivagem-amostra-${indice}`" class="font-bold text-gray-800">{{ rotuloAmostra(amostra) }}</h4>
        <Button v-if="editavel" size="sm" variant="secondary" class="ml-auto" :loading="ocupado === amostra.codigoAmostra"
                @click="adicionar(amostra)">
          <PlusIcon class="mr-1 h-4 w-4" aria-hidden="true" /> Adicionar cassete
        </Button>
      </div>

      <ul v-if="daAmostra(amostra).length" class="mt-3 space-y-2">
        <CasseteLinha
          v-for="cassete in daAmostra(amostra)"
          :id="`cassete-${cassete.codigo.replace(/[^A-Za-z0-9]/g, '-')}`"
          :key="cassete.codigo"
          :cassete="cassete"
          :catalogo="catalogo"
          :editavel="editavel"
          :removendo="ocupado === cassete.codigo"
          :marcar-pendencias="marcarPendencias"
          :salvar="salvar"
          @remover="remover"
        />
      </ul>
      <div v-else class="mt-3 max-w-md">
        <label :for="`clivagem-justificativa-${indice}`" class="form-label">Sem cassete: justificativa</label>
        <SelectBusca
          :id="`clivagem-justificativa-${indice}`"
          :model-value="justificativas[amostra.codigoAmostra] ?? ''"
          :opcoes="opcoesJustificativa"
          rotulo="Justificativa da amostra sem cassete"
          :invalid="!!erros[amostra.codigoAmostra]"
          :disabled="!editavel"
          @update:model-value="(valor) => emit('justificar', amostra.codigoAmostra, (valor || null) as JustificativaSemCassete | null)"
        />
      </div>
      <p v-if="erros[amostra.codigoAmostra]" class="mt-1 text-sm text-paper-danger-strong">{{ erros[amostra.codigoAmostra] }}</p>
    </section>
  </Card>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useToast } from 'vue-toastification';
import { PlusIcon } from '@heroicons/vue/24/outline';
import Button from '../../Button.vue';
import Card from '../../Card.vue';
import SelectBusca from '../../SelectBusca.vue';
import CasseteLinha from './CasseteLinha.vue';
import { rotuloAmostra, totaisClivagem } from '../../../helpers/laudoMacroscopia';
import { mensagemDeErro } from '../../../services/ap';
import { useMacroscopiaStore } from '../../../stores/macroscopia';
import type { AmostraMacroscopia, CasseteMacroscopia, ColoracaoEspecial, JustificativaSemCassete } from '../../../types/ap';

/** Seção “Clivagem” da bancada: cassetes por amostra, gravados na hora (fora do rascunho). */
const props = defineProps<{
  numeroInterno: string;
  amostras: AmostraMacroscopia[];
  cassetes: CasseteMacroscopia[];
  catalogo: ColoracaoEspecial[];
  justificativasDisponiveis: { codigo: JustificativaSemCassete; rotulo: string }[];
  /** Justificativas do formulário (vão no rascunho, com a descrição de cada amostra). */
  justificativas: Record<string, JustificativaSemCassete | null>;
  erros: Record<string, string>;
  editavel: boolean;
  marcarPendencias: boolean;
}>();
const emit = defineEmits<{ (e: 'justificar', codigoAmostra: string, justificativa: JustificativaSemCassete | null): void }>();

const store = useMacroscopiaStore();
const toast = useToast();
/** Ação em andamento: código da amostra, do cassete ou `atalho`. */
const ocupado = ref<string | null>(null);

const opcoesJustificativa = computed(() => [
  { valor: '', rotulo: 'Sem justificativa' },
  ...props.justificativasDisponiveis.map((item) => ({ valor: item.codigo, rotulo: item.rotulo })),
]);

const daAmostra = (amostra: AmostraMacroscopia): CasseteMacroscopia[] =>
  props.cassetes.filter((item) => item.codigoAmostra === amostra.codigoAmostra);

async function executar(chave: string, acao: () => Promise<unknown>): Promise<void> {
  ocupado.value = chave;
  try {
    await acao();
  } catch (erro) {
    toast.error(mensagemDeErro(erro, 'Não foi possível alterar a clivagem.'));
    throw erro;
  } finally {
    ocupado.value = null;
  }
}

function adicionar(amostra: AmostraMacroscopia): void {
  executar(amostra.codigoAmostra, () =>
    store.criarCassete({ numeroInterno: props.numeroInterno, codigoAmostra: amostra.codigoAmostra }),
  ).catch(() => undefined);
}

function umPorAmostra(): void {
  executar('atalho', async () => {
    const { criados } = await store.umCassetePorAmostra(props.numeroInterno);
    if (!criados) toast.info('Todas as amostras já têm cassete.');
  }).catch(() => undefined);
}

function remover(cassete: CasseteMacroscopia): void {
  executar(cassete.codigo, () => store.removerCassete(props.numeroInterno, cassete.codigo)).catch(() => undefined);
}

/** Usada pela linha; rejeita em erro para a linha voltar ao valor gravado. */
async function salvar(cassete: CasseteMacroscopia): Promise<void> {
  await executar(cassete.codigo, () =>
    store.alterarCassete({
      numeroInterno: props.numeroInterno,
      codigo: cassete.codigo,
      rotulo: cassete.rotulo,
      quantidadeFragmentos: cassete.quantidadeFragmentos,
      fragmentosVarios: cassete.fragmentosVarios,
      descricao: cassete.descricao,
      coloracoesEspeciais: cassete.coloracoesEspeciais,
    }),
  );
}
</script>
