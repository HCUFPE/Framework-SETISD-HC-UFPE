<template>
  <div class="relative h-screen overflow-hidden md:flex">
    <!-- Cabeçalho do menu no celular -->
    <div class="bg-paper-sidebar text-gray-100 flex justify-between items-center md:hidden shrink-0">
      <router-link to="/" class="flex items-center gap-2 p-4 font-extrabold tracking-wider text-white">
        <LogoPatlog class="h-7 w-7" />
        {{ SYSTEM_TITLE }}
      </router-link>
      <button
        type="button"
        class="p-4 focus:outline-none focus-visible:bg-paper-active-link"
        :aria-expanded="sidebarOpen"
        aria-controls="menu-lateral"
        aria-label="Abrir ou fechar o menu"
        @click="sidebarOpen = !sidebarOpen"
      >
        <Bars3Icon class="h-6 w-6" />
      </button>
    </div>

    <!-- Menu lateral (recolhível) -->
    <aside
      id="menu-lateral"
      :class="[
        sidebarOpen ? 'translate-x-0' : '-translate-x-full',
        isCollapsed ? 'md:w-20' : 'md:w-60',
      ]"
      class="bg-paper-sidebar text-gray-100 w-60 pt-7 pb-3 px-2 absolute inset-y-0 left-0 transform md:relative md:translate-x-0 transition-all duration-300 ease-in-out z-20 h-full shrink-0 flex flex-col"
    >
      <div class="flex items-center gap-3 px-3 pb-5 border-b border-white/20">
        <router-link to="/" class="shrink-0 rounded-[10px] bg-paper-primary p-1.5" :title="SYSTEM_TITLE">
          <LogoPatlog class="h-6 w-6" />
        </router-link>
        <div v-if="!isCollapsed" class="min-w-0 flex-1">
          <p class="text-[22px] font-extrabold leading-tight tracking-wider text-white">{{ SYSTEM_TITLE }}</p>
          <p class="text-xs text-slate-300 truncate">Anatomia Patológica · HC-UFPE</p>
        </div>
      </div>

      <nav aria-label="Menu principal" class="flex flex-col gap-1 mt-4 overflow-y-auto">
        <template v-for="entrada in MENU" :key="entrada.rotulo">
          <div v-if="ehGrupo(entrada)" role="group" :aria-label="entrada.rotulo" class="flex flex-col gap-0.5">
            <p
              v-if="!isCollapsed"
              class="flex items-center gap-3 px-3.5 pt-2.5 pb-1 text-[15px] text-gray-200"
            >
              <component :is="entrada.icone" class="h-5 w-5 shrink-0" aria-hidden="true" />
              {{ entrada.rotulo }}
            </p>
            <div v-else class="mx-3 my-1 border-t border-white/20" aria-hidden="true"></div>
            <router-link
              v-for="item in entrada.itens"
              :key="item.rota"
              :to="item.rota"
              :title="isCollapsed ? item.rotulo : undefined"
              :class="[classeDoLink(item.rota), isCollapsed ? 'justify-center px-2 py-2' : 'pl-11 pr-3.5 py-1.5 text-sm']"
            >
              <component v-if="isCollapsed" :is="item.icone" class="h-5 w-5 shrink-0" aria-hidden="true" />
              <span :class="{ 'sr-only': isCollapsed }">{{ item.rotulo }}</span>
            </router-link>
          </div>
          <router-link
            v-else
            :to="entrada.rota"
            :title="isCollapsed ? entrada.rotulo : undefined"
            :class="[classeDoLink(entrada.rota), isCollapsed ? 'justify-center px-2 py-2.5' : 'px-3.5 py-2.5 text-[15px]']"
          >
            <component :is="entrada.icone" class="h-5 w-5 shrink-0" aria-hidden="true" />
            <span :class="{ 'sr-only': isCollapsed }">{{ entrada.rotulo }}</span>
          </router-link>
        </template>
      </nav>

      <button
        type="button"
        class="hidden md:flex items-center gap-2 mt-auto mx-1 px-3 py-2 rounded text-xs text-gray-300 hover:bg-paper-active-link hover:text-white"
        :aria-label="isCollapsed ? 'Expandir o menu' : 'Recolher o menu'"
        @click="toggleSidebar"
      >
        <ChevronDoubleRightIcon v-if="isCollapsed" class="h-4 w-4 mx-auto" aria-hidden="true" />
        <template v-else>
          <ChevronDoubleLeftIcon class="h-4 w-4" aria-hidden="true" />
          Recolher menu
        </template>
      </button>

      <!-- Rodapé com a versão (SemVer), obrigatório pelo framework -->
      <div
        class="mt-2 md:mt-1 px-3.5 pt-3 border-t border-white/10 text-xs text-gray-300 truncate"
        :class="{ 'text-center px-1 text-[10px]': isCollapsed }"
        data-testid="versao-sistema"
      >
        <template v-if="isCollapsed">v{{ APP_VERSION }}</template>
        <template v-else>{{ SYSTEM_TITLE }} · versão {{ APP_VERSION }}</template>
      </div>
    </aside>

    <!-- Fundo escuro do menu aberto no celular -->
    <div
      v-if="sidebarOpen"
      class="fixed inset-0 z-10 bg-black/30 md:hidden"
      aria-hidden="true"
      @click="sidebarOpen = false"
    ></div>

    <!-- Conteúdo -->
    <div class="flex-1 min-w-0 flex flex-col bg-paper-bg overflow-y-auto h-full">
      <header class="flex flex-wrap justify-between items-center gap-4 px-7 py-5 bg-white/80 backdrop-blur-md border-b border-gray-300 sticky top-0 z-10">
        <h1 class="text-2xl font-semibold text-paper-text">{{ tituloDaPagina }}</h1>
        <div class="flex items-center gap-3">
          <router-link v-if="!authStore.isAuthenticated" to="/login">
            <Button variant="primary">
              <template #icon>
                <ArrowRightOnRectangleIcon class="h-5 w-5" />
              </template>
              Login
            </Button>
          </router-link>
          <template v-else>
            <div class="hidden sm:block text-right text-[13px] leading-tight">
              <p class="font-bold text-gray-700">{{ nomeDoUsuario }}</p>
              <p v-if="setorDoUsuario" class="text-gray-500">{{ setorDoUsuario }}</p>
            </div>
            <ProfileDropdown />
          </template>
        </div>
      </header>
      <main class="flex-1">
        <div class="w-full max-w-[1180px] mx-auto px-4 py-5 md:px-7 md:py-6">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import {
  ArrowRightOnRectangleIcon,
  Bars3Icon,
  ChevronDoubleLeftIcon,
  ChevronDoubleRightIcon,
} from '@heroicons/vue/24/outline';
import ProfileDropdown from '../components/ProfileDropdown.vue';
import Button from '../components/Button.vue';
import LogoPatlog from '../components/LogoPatlog.vue';
import { useAuthStore } from '../stores/auth';
import { APP_VERSION, SYSTEM_TITLE } from '../config/version';
import { ehGrupo, MENU } from '../config/menu';

const CHAVE_MENU_RECOLHIDO = 'patlog.menuRecolhido';

const sidebarOpen = ref(false);
const isCollapsed = ref(localStorage.getItem(CHAVE_MENU_RECOLHIDO) === '1');

const route = useRoute();
const authStore = useAuthStore();

const tituloDaPagina = computed(() => String(route.meta.titulo ?? route.name ?? ''));
const nomeDoUsuario = computed(
  () => authStore.user?.displayName?.[0] || authStore.user?.givenName?.[0] || authStore.user?.username || '',
);
const setorDoUsuario = computed(() => authStore.user?.department?.[0] || '');

/** Classe do link: o item da rota atual (ou de uma sub-rota dela) fica destacado. */
const classeDoLink = (rota: string) => {
  const ativo = route.path === rota || route.path.startsWith(`${rota}/`);
  return [
    'flex items-center gap-3 rounded transition duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-white/60',
    ativo ? 'bg-paper-active-link font-bold text-white' : 'text-gray-200 hover:bg-paper-active-link hover:text-white',
  ];
};

const toggleSidebar = () => {
  isCollapsed.value = !isCollapsed.value;
  localStorage.setItem(CHAVE_MENU_RECOLHIDO, isCollapsed.value ? '1' : '0');
};

// Fecha o menu do celular ao navegar.
watch(
  () => route.path,
  () => {
    sidebarOpen.value = false;
  },
);
</script>
