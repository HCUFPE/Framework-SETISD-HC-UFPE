<template>
  <div>
    <div class="flex items-stretch shadow-[inset_0_-1px_0_var(--color-gray-200)]">
    <button
      v-if="transborda"
      type="button"
      tabindex="-1"
      aria-hidden="true"
      :disabled="!ocultasAEsquerda"
      class="flex w-8 shrink-0 items-center justify-center text-gray-500 transition hover:text-gray-800 disabled:opacity-30"
      @click="rolar(-1)"
    >
      <ChevronLeftIcon class="h-4 w-4" />
    </button>
    <div
      ref="faixa"
      role="tablist"
      :style="mascara"
      class="flex min-w-0 flex-1 gap-1 overflow-x-auto overflow-y-hidden"
      @scroll.passive="medir"
    >
      <button
        v-for="(tab, index) in tabs"
        :id="tabId(tab.key)"
        :key="tab.key"
        :ref="(el) => setTabRef(el as HTMLButtonElement | null, index)"
        type="button"
        role="tab"
        :aria-selected="tab.key === modelValue"
        :aria-controls="panelId(tab.key)"
        :tabindex="tab.key === modelValue ? 0 : -1"
        :class="
          tab.key === modelValue
            ? 'border-paper-primary text-paper-primary-strong'
            : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300 hover:bg-gray-50'
        "
        class="focus-ring [--focus-ring-offset:-2px] inline-flex items-center gap-2 whitespace-nowrap rounded-t-md border-b-2 px-4 py-2.5 text-sm font-semibold transition active:bg-gray-100"
        @click="select(tab.key)"
        @keydown="onKeydown($event, index)"
      >
        {{ tab.label }}
        <span
          v-if="tab.count !== undefined"
          :class="tab.key === modelValue ? 'bg-paper-primary-soft text-paper-primary-strong' : 'bg-gray-100 text-gray-600'"
          class="rounded-full px-2 py-0.5 text-xs font-bold"
        >
          {{ tab.count }}
        </span>
      </button>
    </div>
    <button
      v-if="transborda"
      type="button"
      tabindex="-1"
      aria-hidden="true"
      :disabled="!ocultasADireita"
      class="flex w-8 shrink-0 items-center justify-center text-gray-500 transition hover:text-gray-800 disabled:opacity-30"
      @click="rolar(1)"
    >
      <ChevronRightIcon class="h-4 w-4" />
    </button>
    </div>

    <template v-for="tab in tabs" :key="tab.key">
      <div
        v-if="tab.key === modelValue"
        :id="panelId(tab.key)"
        role="tabpanel"
        :aria-labelledby="tabId(tab.key)"
        tabindex="0"
        class="focus-ring pt-4 rounded-sm"
      >
        <slot :name="tab.key"></slot>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue';
import { ChevronLeftIcon, ChevronRightIcon } from '@heroicons/vue/20/solid';

export interface TabItem {
  key: string;
  label: string;
  count?: number;
}

const props = defineProps<{
  tabs: TabItem[];
  /** Chave da aba ativa (`v-model`). */
  modelValue: string;
}>();

const emit = defineEmits<{ (e: 'update:modelValue', key: string): void }>();

const uid = useId();
const tabId = (key: string) => `${uid}-tab-${key}`;
const panelId = (key: string) => `${uid}-panel-${key}`;

const tabRefs: (HTMLButtonElement | null)[] = [];
const setTabRef = (el: HTMLButtonElement | null, index: number) => {
  tabRefs[index] = el;
};

/** Ativa a aba informada. */
const select = (key: string) => {
  if (key !== props.modelValue) emit('update:modelValue', key);
};

/** Setas esquerda/direita (e Home/End) movem o foco e ativam a aba vizinha. */
const onKeydown = async (event: KeyboardEvent, index: number) => {
  const last = props.tabs.length - 1;
  let next: number;
  if (event.key === 'ArrowRight') next = index === last ? 0 : index + 1;
  else if (event.key === 'ArrowLeft') next = index === 0 ? last : index - 1;
  else if (event.key === 'Home') next = 0;
  else if (event.key === 'End') next = last;
  else return;

  event.preventDefault();
  select(props.tabs[next].key);
  await nextTick();
  tabRefs[next]?.focus();
};

/*
 * Faixa com mais abas que o espaço disponível: esmaece a borda do lado com abas ocultas, mostra
 * setas para rolar com o mouse e traz a aba ativa para a área visível ao trocar de aba.
 */
const faixa = ref<HTMLDivElement | null>(null);
const ocultasAEsquerda = ref(false);
const ocultasADireita = ref(false);
const transborda = computed(() => ocultasAEsquerda.value || ocultasADireita.value);

const medir = () => {
  const el = faixa.value;
  if (!el) return;
  ocultasAEsquerda.value = el.scrollLeft > 1;
  ocultasADireita.value = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
};

const FADE = '2.5rem';
/** Respeita a preferência do sistema por menos animação. */
const comportamento = (): ScrollBehavior =>
  typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
const mascara = computed(() => {
  if (!transborda.value) return undefined;
  const inicio = ocultasAEsquerda.value ? `transparent, #000 ${FADE}` : '#000';
  const fim = ocultasADireita.value ? `#000 calc(100% - ${FADE}), transparent` : '#000';
  const gradiente = `linear-gradient(to right, ${inicio}, ${fim})`;
  return { maskImage: gradiente, WebkitMaskImage: gradiente };
});

/** Rola a faixa cerca de dois terços da largura visível. */
const rolar = (sentido: 1 | -1) => {
  const el = faixa.value;
  if (el) el.scrollBy({ left: sentido * el.clientWidth * 0.66, behavior: comportamento() });
};

/** Mantém a aba ativa inteira dentro da área visível, sem rolar a página. */
const mostrarAtiva = (suave = true) => {
  const el = faixa.value;
  const aba = tabRefs[props.tabs.findIndex((tab) => tab.key === props.modelValue)];
  if (!el || !aba) return;
  const folga = 40;
  const esquerda = aba.offsetLeft - el.offsetLeft;
  const direita = esquerda + aba.offsetWidth;
  let alvo: number | null = null;
  if (esquerda - folga < el.scrollLeft) alvo = Math.max(0, esquerda - folga);
  else if (direita + folga > el.scrollLeft + el.clientWidth) alvo = direita + folga - el.clientWidth;
  if (alvo !== null) el.scrollTo({ left: alvo, behavior: suave ? comportamento() : 'auto' });
};

let observador: ResizeObserver | null = null;
onMounted(() => {
  medir();
  mostrarAtiva(false);
  if (typeof ResizeObserver !== 'undefined' && faixa.value) {
    observador = new ResizeObserver(medir);
    observador.observe(faixa.value);
  }
});
onBeforeUnmount(() => observador?.disconnect());

watch(
  () => props.modelValue,
  async () => {
    await nextTick();
    mostrarAtiva();
  },
);
watch(
  () => props.tabs.length,
  async () => {
    await nextTick();
    medir();
  },
);
</script>
