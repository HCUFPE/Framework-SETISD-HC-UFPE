<template>
  <div class="relative h-screen overflow-hidden md:flex">
    <!-- Mobile Menu Header -->
    <div class="bg-paper-sidebar text-gray-100 flex justify-between md:hidden shrink-0">
      <router-link to="/" :title="SYSTEM_TITLE" class="focus-ring [--focus-ring-offset:-2px] block min-w-0 truncate p-4 text-white font-bold hover:text-gray-200 active:text-gray-300 transition">{{ SYSTEM_TITLE }}</router-link>
      <button
        type="button"
        aria-label="Abrir ou fechar o menu"
        :aria-expanded="sidebarOpen"
        @click="sidebarOpen = !sidebarOpen"
        class="focus-ring [--focus-ring-offset:-2px] p-4 hover:bg-paper-active-link active:bg-black/30 transition-colors"
      >
        <Bars3Icon class="h-6 w-6" />
      </button>
    </div>

    <!-- Sidebar (Expansível / Recolhível) -->
    <aside 
      :class="[
        sidebarOpen ? 'translate-x-0' : '-translate-x-full',
        isCollapsed ? 'md:w-20 md:cursor-pointer' : 'md:w-56'
      ]" 
      class="bg-paper-sidebar text-gray-100 pt-7 pb-2 px-2 absolute inset-y-0 left-0 transform md:relative md:translate-x-0 transition-all duration-300 ease-in-out z-20 h-full shrink-0 flex flex-col justify-between"
      @click="expandirAoClicar"
    >
      <div>
        <!-- Identidade do sistema (informativa) + botão próprio para recolher/expandir o menu -->
        <div
          :class="isCollapsed ? 'flex-col items-center gap-3' : 'items-start gap-2'"
          class="flex mb-6 px-1"
        >
          <p v-if="!isCollapsed" class="flex-1 min-w-0 px-2 py-1 text-base font-extrabold leading-snug break-words text-white">
            {{ SYSTEM_TITLE }}
          </p>
          <span v-else class="sr-only">{{ SYSTEM_TITLE }}</span>
          <button
            type="button"
            :aria-label="isCollapsed ? 'Expandir menu' : 'Recolher menu'"
            :title="isCollapsed ? 'Expandir menu' : 'Recolher menu'"
            :aria-expanded="!isCollapsed"
            class="focus-ring hidden md:inline-flex shrink-0 items-center justify-center rounded-md p-2 text-gray-300 transition hover:bg-white/10 hover:text-white active:bg-white/20"
            @click.stop="toggleSidebar"
          >
            <PanelRight class="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div class="px-3 my-4">
          <div class="border-t border-white border-opacity-20"></div>
        </div>

        <!-- Links de Navegação (filtrados pelas permissões da sessão) -->
        <nav aria-label="Menu principal" class="space-y-1">
          <router-link
            v-for="item in itensPrincipais"
            :key="item.chave"
            :to="item.para"
            active-class=""
            exact-active-class=""
            :title="isCollapsed ? item.rotulo : ''"
            :aria-current="itemAtivo(item) ? 'page' : undefined"
            :class="[
              isCollapsed ? 'justify-center px-2' : 'px-4',
              itemAtivo(item) ? 'bg-paper-active-link text-white' : '',
            ]"
            class="focus-ring relative flex items-center gap-3 py-2.5 rounded transition duration-200 hover:bg-paper-active-link hover:text-white active:bg-black/30"
            @click="aoClicarItem(item)"
          >
            <component :is="item.icone" class="h-6 w-6 shrink-0" aria-hidden="true" />
            <span v-if="!isCollapsed" class="flex-1 min-w-0 leading-snug">{{ item.rotulo }}</span>
            <span
              v-if="item.contador && !isCollapsed"
              class="rounded-full bg-paper-warning px-2 py-0.5 text-xs font-bold text-gray-900"
              :aria-label="`${item.contador} solicitações aguardando recebimento`"
            >
              {{ item.contador }}
            </span>
            <span
              v-else-if="item.contador"
              class="absolute top-1 right-2 min-w-4 rounded-full bg-paper-warning px-1 text-[10px] font-bold leading-4 text-center text-gray-900"
              :aria-label="`${item.contador} solicitações aguardando recebimento`"
            >
              {{ item.contador }}
            </span>
          </router-link>

          <!-- Seção "Gestão": só aparece com ao menos um item permitido -->
          <div v-if="itensGestao.length" role="group" aria-labelledby="menu-secao-gestao" class="pt-4 space-y-1">
            <p
              id="menu-secao-gestao"
              :class="isCollapsed ? 'sr-only' : 'px-4 pb-1 text-[11px] font-bold uppercase tracking-wider text-gray-400'"
            >
              Gestão
            </p>
            <div v-if="isCollapsed" class="mx-3 border-t border-white/20" aria-hidden="true"></div>
            <router-link
              v-for="item in itensGestao"
              :key="item.chave"
              :to="item.para"
              active-class=""
              exact-active-class=""
              :title="isCollapsed ? item.rotulo : ''"
              :aria-current="itemAtivo(item) ? 'page' : undefined"
              :class="[
                isCollapsed ? 'justify-center px-2' : 'px-4',
                itemAtivo(item) ? 'bg-paper-active-link text-white' : '',
              ]"
              class="focus-ring relative flex items-center gap-3 py-2.5 rounded transition duration-200 hover:bg-paper-active-link hover:text-white active:bg-black/30"
            >
              <component :is="item.icone" class="h-6 w-6 shrink-0" aria-hidden="true" />
              <span v-if="!isCollapsed" class="flex-1 min-w-0 leading-snug">{{ item.rotulo }}</span>
            </router-link>
          </div>
        </nav>
      </div>

      <!-- Rodapé de Versão da Sidebar -->
      <div v-if="!isCollapsed" class="px-4 pt-3 pb-1 border-t border-white/10 text-xs text-gray-400 mt-auto truncate transition-opacity duration-200">
        <p class="font-semibold text-gray-200 truncate">{{ APP_NAME }}</p>
        <p class="text-[11px] text-gray-400 truncate">Versão {{ APP_VERSION }} | HC-UFPE</p>
      </div>
      <div v-else class="px-2 pt-3 pb-1 border-t border-white/10 text-[10px] text-center text-gray-400 mt-auto">
        v{{ APP_VERSION }}
      </div>
    </aside>

    <!-- Content -->
    <div class="flex-1 flex flex-col bg-paper-bg overflow-y-auto h-full">
      <header class="flex flex-wrap justify-between items-center gap-4 p-6 bg-white/80 backdrop-blur-md border-b border-gray-300 sticky top-0 z-10">
        <div class="min-w-0">
          <h1 class="text-2xl font-semibold text-paper-text truncate">{{ $route.name }}</h1>
        </div>
        <div class="flex items-center gap-4 ml-auto">
          <BuscaCasoField v-if="authStore.isAuthenticated" />
          <router-link v-if="!authStore.isAuthenticated" to="/login">
            <Button variant="primary">
              <template #icon>
                <ArrowRightOnRectangleIcon class="h-5 w-5" />
              </template>
              Login
            </Button>
          </router-link>
          <ProfileDropdown v-else />
        </div>
      </header>
      <main class="flex-1">
        <div class="container py-4 md:py-6">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch, type Component } from 'vue';
import { useRoute } from 'vue-router';
import {
  Bars3Icon,
  ArrowRightOnRectangleIcon,
  InboxArrowDownIcon,
  MagnifyingGlassIcon,
  ArrowUturnLeftIcon,
  BeakerIcon,
  EyeIcon,
  RectangleStackIcon,
  SwatchIcon,
  DocumentDuplicateIcon,
  Cog6ToothIcon,
  PresentationChartBarIcon,
  CheckBadgeIcon,
} from '@heroicons/vue/24/outline';
import { PanelRight } from 'lucide-vue-next';
import ProfileDropdown from '../components/ProfileDropdown.vue';
import Button from '../components/Button.vue';
import BuscaCasoField from '../components/ap/BuscaCasoField.vue';
import { useAuthStore } from '../stores/auth';
import { useRecepcaoStore } from '../stores/recepcao';
import { APP_VERSION, APP_NAME, SYSTEM_TITLE } from '../config/version';

interface ItemMenu {
  /** Identificador comparado com `route.meta.menu`. */
  chave: string;
  rotulo: string;
  para: string;
  icone: Component;
  /** Exibido apenas para usuários autenticados. */
  requerLogin?: boolean;
  permissao?: string;
  /** Exibido apenas para administrador autenticado fora do modo mock. */
  somenteAdminInstitucional?: boolean;
  contador?: number;
  /** Seção do menu; sem seção, o item fica na lista principal. */
  secao?: 'gestao';
}

const sidebarOpen = ref(false);
const isCollapsed = ref(false);

const route = useRoute();
const authStore = useAuthStore();
const recepcaoStore = useRecepcaoStore();

const itens = computed<ItemMenu[]>(() => [
  {
    chave: 'recepcao',
    rotulo: 'Recepção de amostras',
    para: '/recepcao',
    icone: InboxArrowDownIcon,
    requerLogin: true,
    permissao: 'recepcao:receber',
    contador: recepcaoStore.contagemPendentes,
  },
  { chave: 'devolucoes', rotulo: 'Devoluções', para: '/rejeicoes-devolucoes', icone: ArrowUturnLeftIcon, requerLogin: true, permissao: 'devolucoes:consultar' },
  { chave: 'macroscopia', rotulo: 'Fila da Macroscopia', para: '/macroscopia', icone: BeakerIcon, requerLogin: true, permissao: 'macroscopia:registrar' },
  { chave: 'processamento', rotulo: 'Fila do Processamento', para: '/processamento', icone: RectangleStackIcon, requerLogin: true, permissao: 'processamento:registrar' },
  { chave: 'ihq', rotulo: 'Fila da IHQ', para: '/ihq', icone: SwatchIcon, requerLogin: true, permissao: 'ihq:registrar' },
  { chave: 'microscopia', rotulo: 'Fila da Microscopia', para: '/microscopia', icone: EyeIcon, requerLogin: true, permissao: 'microscopia:consultar' },
  { chave: 'aprovacao', rotulo: 'Fila de aprovação', para: '/aprovacao', icone: CheckBadgeIcon, requerLogin: true, permissao: 'microscopia:revisar_parecer' },
  { chave: 'consulta', rotulo: 'Consulta de casos', para: '/casos', icone: MagnifyingGlassIcon, requerLogin: true, permissao: 'casos:consultar' },
  { chave: 'mascaras', rotulo: 'Máscaras de texto', para: '/configuracoes/mascaras', icone: DocumentDuplicateIcon, requerLogin: true, permissao: 'mascaras:gerenciar' },
  { chave: 'painel', rotulo: 'Painel da Coordenação', para: '/painel', icone: PresentationChartBarIcon, requerLogin: true, permissao: 'painel:consultar', secao: 'gestao' },
  { chave: 'configuracoes', rotulo: 'Configurações', para: '/configuracoes', icone: Cog6ToothIcon, requerLogin: true, permissao: 'seguranca:gerenciar', somenteAdminInstitucional: true },
]);

/** Itens permitidos para a sessão atual. */
const itensVisiveis = computed(() =>
  itens.value.filter((item) =>
    (!item.requerLogin || authStore.isAuthenticated) &&
    (!item.permissao || authStore.hasPermission(item.permissao)) &&
    (!item.somenteAdminInstitucional || authStore.isAdmin),
  ),
);

/** Itens da lista principal e da seção "Gestão". */
const itensPrincipais = computed(() => itensVisiveis.value.filter((item) => !item.secao));
const itensGestao = computed(() => itensVisiveis.value.filter((item) => item.secao === 'gestao'));

/** Item ativo: o da rota atual ou o indicado em `meta.menu` (subtelas). */
const itemAtivo = (item: ItemMenu): boolean => route.meta.menu === item.chave || route.path === item.para;

/** Com o menu recolhido, um clique em qualquer parte dele o expande (links continuam navegando). */
const expandirAoClicar = () => {
  if (isCollapsed.value) isCollapsed.value = false;
};

const toggleSidebar = () => {
  isCollapsed.value = !isCollapsed.value;
};

/** "Recepção de amostras" sempre volta à tela inicial, descartando o recebimento em andamento. */
const aoClicarItem = (item: ItemMenu) => {
  if (item.chave === 'recepcao') recepcaoStore.reiniciar();
};

/** Mantém o contador de solicitações pendentes atualizado a cada navegação. */
const atualizarContador = () => {
  if (authStore.isAuthenticated && authStore.hasPermission('recepcao:receber')) {
    recepcaoStore.atualizarContagem();
  }
};

// Close mobile sidebar on route change
watch(() => route.path, () => {
  sidebarOpen.value = false;
  atualizarContador();
}, { immediate: true });
</script>
