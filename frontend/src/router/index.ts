import { createRouter, createWebHistory, NavigationGuardNext, RouteRecordRaw } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import { ITENS_DO_MENU } from '../config/menu';
import Login from '../views/Login.vue';
import Configuracoes from '../views/Configuracoes.vue';

import Exemplos from '../views/Exemplos.vue';
import Pacientes from '../views/Pacientes.vue';
import RecebimentoAmostras from '../views/RecebimentoAmostras.vue';
import RecebimentoConcluido from '../views/RecebimentoConcluido.vue';
import EmConstrucao from '../views/EmConstrucao.vue';
import FilaCongelacao from '../views/FilaCongelacao.vue';
import CongelacaoExame from '../views/CongelacaoExame.vue';

const rotasImplementadas: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: '/recebimento',
  },
  {
    path: '/login',
    name: 'Login',
    component: Login,
    meta: { layout: 'LoginLayout' },
  },
  {
    path: '/componentes',
    name: 'Componentes',
    component: Exemplos,
  },
  {
    path: '/exemplo',
    name: 'Exemplo',
    component: Pacientes,
    meta: { requiresAuth: true },
  },
  {
    path: '/recebimento',
    name: 'Recebimento de Amostras',
    component: RecebimentoAmostras,
    meta: { requiresAuth: true, titulo: 'Recebimento de Amostras' },
  },
  {
    path: '/recebimento/concluido',
    name: 'Recebimento concluído',
    component: RecebimentoConcluido,
    meta: { requiresAuth: true, titulo: 'Recebimento concluído' },
  },
  {
    path: '/filas/congelacao',
    name: 'Fila – Congelação',
    component: FilaCongelacao,
    meta: { requiresAuth: true, titulo: 'Fila – Congelação' },
  },
  {
    path: '/filas/congelacao/:id(\\d+)',
    name: 'Congelação',
    component: CongelacaoExame,
    meta: { requiresAuth: true, titulo: 'Congelação' },
  },
  {
    path: '/configuracoes',
    name: 'Configuracoes',
    component: Configuracoes,
    meta: { requiresAuth: true, titulo: 'Administração' },
  },
];

// Itens do menu que ainda não têm tela abrem a página "Em construção" (ver config/menu.ts).
const caminhosImplementados = new Set(rotasImplementadas.map((rota) => rota.path));
const rotasProvisorias: RouteRecordRaw[] = ITENS_DO_MENU.filter(
  (item) => !caminhosImplementados.has(item.rota),
).map((item) => ({
  path: item.rota,
  name: item.titulo,
  component: EmConstrucao,
  meta: { requiresAuth: true, titulo: item.titulo },
}));

const routes: RouteRecordRaw[] = [...rotasImplementadas, ...rotasProvisorias];

const router = createRouter({
  history: createWebHistory(),
  routes,
  linkActiveClass: 'bg-paper-active-link',
  linkExactActiveClass: 'bg-paper-active-link',
});

router.beforeEach((to, _from, next: NavigationGuardNext) => {
  // Pinia store must be used inside a function to ensure it's initialized
  const authStore = useAuthStore();

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    next({ name: 'Login' });
  } else {
    next();
  }
});

export default router;
