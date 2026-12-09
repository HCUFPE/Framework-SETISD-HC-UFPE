import { createRouter, createWebHistory, NavigationGuardNext } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import Home from '../views/Home.vue';
import Login from '../views/Login.vue';
import Configuracoes from '../views/Configuracoes.vue';

import Exemplos from '../views/Exemplos.vue';
import Pacientes from '../views/Pacientes.vue';
import RecebimentoAmostras from '../views/RecebimentoAmostras.vue';
import FilaMacroscopia from '../views/FilaMacroscopia.vue';
import FilaProcessamento from '../views/FilaProcessamento.vue';
import MacroscopiaDetalhe from '../views/MacroscopiaDetalhe.vue';
import ProcessamentoDetalhe from '../views/ProcessamentoDetalhe.vue';

const routes = [
  {
    path: '/',
    name: 'Início',
    component: Home,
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
    meta: { requiresAuth: true },
  },
  {
    path: '/filas/macroscopia',
    name: 'FilaMacroscopia',
    component: FilaMacroscopia,
    meta: { requiresAuth: true },
  },
  {
    path: '/filas/processamento',
    name: 'FilaProcessamento',
    component: FilaProcessamento,
    meta: { requiresAuth: true },
  },
  {
    path: '/macroscopia/:id',
    name: 'MacroscopiaDetalhe',
    component: MacroscopiaDetalhe,
    meta: { requiresAuth: true },
  },
  {
    path: '/processamento/:id',
    name: 'ProcessamentoDetalhe',
    component: ProcessamentoDetalhe,
    meta: { requiresAuth: true },
  },
  {
    path: '/configuracoes',
    name: 'Configuracoes',
    component: Configuracoes,
    meta: { requiresAuth: true },
  },
];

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