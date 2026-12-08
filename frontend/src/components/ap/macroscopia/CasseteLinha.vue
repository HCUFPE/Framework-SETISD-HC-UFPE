<template>
  <li class="grid gap-3 rounded-md border border-gray-200 bg-white p-3 lg:grid-cols-[5.5rem_9rem_1fr_auto]">
    <div>
      <label :for="`${id}-rotulo`" class="form-label">Cassete</label>
      <input
        :id="`${id}-rotulo`"
        v-model="local.rotulo"
        class="form-control text-center font-bold uppercase tabular-nums"
        maxlength="6"
        autocomplete="off"
        :disabled="!editavel || gravando"
        :aria-describedby="`${id}-ajuda`"
        @change="gravar"
      />
      <span :id="`${id}-ajuda`" class="sr-only">Letra do cassete; para subdividir, use número (B1, B2…).</span>
    </div>
    <div>
      <label :for="`${id}-fragmentos`" class="form-label">Fragmentos *</label>
      <SelectBusca
        :id="`${id}-fragmentos`"
        :model-value="fragmentos"
        :opcoes="OPCOES_FRAGMENTOS"
        rotulo="Fragmentos"
        placeholder="Informe"
        :invalid="!fragmentos && marcarPendencias"
        :disabled="!editavel || gravando"
        @update:model-value="alterarFragmentos"
      />
    </div>
    <div class="space-y-2">
      <div>
        <label :for="`${id}-descricao`" class="form-label">Descrição do cassete</label>
        <input
          :id="`${id}-descricao`"
          v-model="local.descricao"
          class="form-control"
          maxlength="2000"
          :disabled="!editavel || gravando"
          @change="gravar"
        />
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <!-- Rótulo em linha própria: os selos e o seletor quebram juntos em telas estreitas. -->
        <p class="w-full text-xs text-gray-500"><span class="font-bold uppercase">Colorações especiais</span> (H&amp;E sempre feita)</p>
        <span
          v-for="codigo in local.coloracoesEspeciais"
          :key="codigo"
          class="inline-flex items-center gap-1 rounded-full bg-paper-primary-soft px-2 py-0.5 text-xs font-bold text-paper-primary-strong"
        >
          {{ nomes[codigo] ?? codigo }}
          <button
            v-if="editavel"
            type="button"
            class="focus-ring rounded-full"
            :aria-label="`Retirar ${nomes[codigo] ?? codigo} do cassete ${cassete.rotulo}`"
            :disabled="gravando"
            @click="retirarColoracao(codigo)"
          >
            <XMarkIcon class="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </span>
        <div v-if="editavel && opcoesColoracao.length" class="w-56">
          <SelectBusca
            :id="`${id}-coloracao`"
            :model-value="null"
            :opcoes="opcoesColoracao"
            rotulo="Acrescentar coloração especial"
            placeholder="Acrescentar coloração"
            :disabled="gravando"
            @update:model-value="acrescentarColoracao"
          />
        </div>
      </div>
    </div>
    <div class="flex items-end">
      <Button
        v-if="editavel"
        variant="secondary"
        size="sm"
        :loading="removendo"
        :aria-label="`Remover o cassete ${cassete.rotulo}`"
        @click="emit('remover', cassete)"
      >
        <TrashIcon class="h-4 w-4" aria-hidden="true" />
      </Button>
    </div>
  </li>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { TrashIcon, XMarkIcon } from '@heroicons/vue/24/outline';
import Button from '../../Button.vue';
import SelectBusca from '../../SelectBusca.vue';
import type { CasseteMacroscopia, ColoracaoEspecial } from '../../../types/ap';

/** Um cassete da clivagem; cada alteração é gravada na hora e a lista volta do servidor. */
const props = defineProps<{
  id: string;
  cassete: CasseteMacroscopia;
  catalogo: ColoracaoEspecial[];
  editavel: boolean;
  removendo: boolean;
  marcarPendencias: boolean;
  /** Grava a alteração; rejeita em erro (a linha volta ao valor do servidor). */
  salvar: (cassete: CasseteMacroscopia) => Promise<void>;
}>();
const emit = defineEmits<{ (e: 'remover', cassete: CasseteMacroscopia): void }>();

const OPCOES_FRAGMENTOS = [
  ...Array.from({ length: 10 }, (_, i) => ({ valor: String(i + 1), rotulo: String(i + 1) })),
  { valor: 'VARIOS', rotulo: 'Vários (> 10)' },
];

const local = reactive({ rotulo: '', descricao: '', coloracoesEspeciais: [] as string[] });
const gravando = ref(false);

function reiniciar(): void {
  local.rotulo = props.cassete.rotulo;
  local.descricao = props.cassete.descricao ?? '';
  local.coloracoesEspeciais = [...props.cassete.coloracoesEspeciais];
}
watch(() => props.cassete, reiniciar, { immediate: true, deep: true });

const nomes = computed(() => Object.fromEntries(props.catalogo.map((item) => [item.codigo, item.nome])));
const opcoesColoracao = computed(() =>
  props.catalogo.filter((item) => !local.coloracoesEspeciais.includes(item.codigo)).map((item) => ({ valor: item.codigo, rotulo: item.nome })),
);
const fragmentos = computed(() =>
  props.cassete.fragmentosVarios ? 'VARIOS' : props.cassete.quantidadeFragmentos ? String(props.cassete.quantidadeFragmentos) : null,
);

async function enviar(alteracao: Partial<CasseteMacroscopia>): Promise<void> {
  gravando.value = true;
  try {
    await props.salvar({
      ...props.cassete,
      rotulo: local.rotulo,
      descricao: local.descricao.trim() || null,
      coloracoesEspeciais: [...local.coloracoesEspeciais],
      ...alteracao,
    });
  } catch {
    reiniciar();
  } finally {
    gravando.value = false;
  }
}

function gravar(): void {
  const mudou =
    local.rotulo.trim().toUpperCase() !== props.cassete.rotulo || (local.descricao.trim() || null) !== props.cassete.descricao;
  if (mudou) void enviar({});
}

function alterarFragmentos(valor: string | number): void {
  void enviar(valor === 'VARIOS'
    ? { fragmentosVarios: true, quantidadeFragmentos: null }
    : { fragmentosVarios: false, quantidadeFragmentos: Number(valor) });
}

function acrescentarColoracao(codigo: string | number): void {
  local.coloracoesEspeciais.push(String(codigo));
  void enviar({});
}

function retirarColoracao(codigo: string): void {
  local.coloracoesEspeciais = local.coloracoesEspeciais.filter((item) => item !== codigo);
  void enviar({});
}
</script>
