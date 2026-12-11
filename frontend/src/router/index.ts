import { createRouter, createWebHistory } from 'vue-router';
import { rotaInicialPorPermissoes } from '../helpers/rotas';
import { useAuthStore } from '../stores/auth';
import Home from '../views/Home.vue';
import Login from '../views/Login.vue';
import Configuracoes from '../views/Configuracoes.vue';

import Exemplos from '../views/Exemplos.vue';
import Pacientes from '../views/Pacientes.vue';
// Temporária: vitrine das mudanças do change evolve-base-components.
import NovidadesComponentes from '../views/NovidadesComponentes.vue';

// Fluxo de recepção (Sistema AP)
import RecepcaoAmostras from '../views/ap/RecepcaoAmostras.vue';
import ConsultaCasos from '../views/ap/ConsultaCasos.vue';
import DetalheCaso from '../views/ap/DetalheCaso.vue';
import RejeicoesDevolucoes from '../views/ap/RejeicoesDevolucoes.vue';
// Bancada de Macroscopia (change add-macroscopy-worklist)
import MacroscopiaFila from '../views/ap/MacroscopiaFila.vue';
import MacroscopiaCaso from '../views/ap/MacroscopiaCaso.vue';
// Processamento técnico (change add-technical-processing)
import MascarasTexto from '../views/ap/MascarasTexto.vue';
import ProcessamentoFila from '../views/ap/ProcessamentoFila.vue';
import ProcessamentoCaso from '../views/ap/ProcessamentoCaso.vue';
import IhqFila from '../views/ap/IhqFila.vue';
import IhqCaso from '../views/ap/IhqCaso.vue';
import FilaMicroscopia from '../views/ap/FilaMicroscopia.vue';
import FilaAprovacao from '../views/ap/FilaAprovacao.vue';
import MicroscopiaCaso from '../views/ap/MicroscopiaCaso.vue';
import RevisaoParecer from '../views/ap/RevisaoParecer.vue';
import PainelCoordenacao from '../views/ap/PainelCoordenacao.vue';

declare module 'vue-router' {
  interface RouteMeta {
    layout?: string;
    requiresAuth?: boolean;
    requiresPermission?: string;
    /** Item do menu lateral destacado nesta rota. */
    menu?: string;
  }
}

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
  ...(import.meta.env.DEV
    ? [
        {
          path: '/componentes',
          name: 'Componentes',
          component: Exemplos,
        },
        {
          path: '/novidades-componentes',
          name: 'Novidades dos Componentes',
          component: NovidadesComponentes,
        },
        {
          path: '/exemplo',
          name: 'Exemplo',
          component: Pacientes,
          meta: { requiresAuth: true, requiresPermission: 'casos:consultar' },
        },
      ]
    : []),
  {
    path: '/configuracoes',
    name: 'Configurações',
    component: Configuracoes,
    meta: { requiresAuth: true, requiresPermission: 'seguranca:gerenciar', menu: 'configuracoes' },
  },
  {
    path: '/recepcao',
    name: 'Recepção de amostras',
    component: RecepcaoAmostras,
    meta: { requiresAuth: true, requiresPermission: 'recepcao:receber', menu: 'recepcao' },
  },
  {
    path: '/casos',
    name: 'Consulta de casos',
    component: ConsultaCasos,
    meta: { requiresAuth: true, requiresPermission: 'casos:consultar', menu: 'consulta' },
  },
  {
    // O número interno contém barra (ex.: /casos/HP-0003/26).
    path: '/casos/:numero(.*)',
    name: 'Detalhe do caso',
    component: DetalheCaso,
    props: true,
    meta: { requiresAuth: true, requiresPermission: 'casos:consultar', menu: 'consulta' },
  },
  {
    path: '/microscopia',
    name: 'Fila da Microscopia',
    component: FilaMicroscopia,
    meta: { requiresAuth: true, requiresPermission: 'microscopia:consultar', menu: 'microscopia' },
  },
  {
    // O número interno contém barra (ex.: /microscopia/HP-0003/26).
    path: '/microscopia/:numero(.*)',
    name: 'Caso na Microscopia',
    component: MicroscopiaCaso,
    props: true,
    meta: { requiresAuth: true, requiresPermission: 'microscopia:consultar', menu: 'microscopia' },
  },
  {
    path: '/aprovacao',
    name: 'Fila de aprovação',
    component: FilaAprovacao,
    meta: { requiresAuth: true, requiresPermission: 'microscopia:revisar_parecer', menu: 'aprovacao' },
  },
  {
    // O número interno contém barra (ex.: /aprovacao/HP-0003/26).
    path: '/aprovacao/:numero(.*)',
    name: 'Revisão do parecer',
    component: RevisaoParecer,
    props: true,
    meta: { requiresAuth: true, requiresPermission: 'microscopia:revisar_parecer', menu: 'aprovacao' },
  },
  {
    path: '/painel',
    name: 'Painel da Coordenação',
    component: PainelCoordenacao,
    meta: { requiresAuth: true, requiresPermission: 'painel:consultar', menu: 'painel' },
  },
  {
    path: '/rejeicoes-devolucoes',
    name: 'Rejeições e devoluções',
    component: RejeicoesDevolucoes,
    meta: { requiresAuth: true, requiresPermission: 'devolucoes:consultar', menu: 'devolucoes' },
  },
  {
    path: '/macroscopia',
    name: 'Fila da Macroscopia',
    component: MacroscopiaFila,
    meta: { requiresAuth: true, requiresPermission: 'macroscopia:registrar', menu: 'macroscopia' },
  },
  {
    // Bancada do caso; o número interno contém barra (ex.: /macroscopia/HP-0010/26).
    path: '/macroscopia/:numero(.*)',
    name: 'Bancada da Macroscopia',
    component: MacroscopiaCaso,
    props: true,
    meta: { requiresAuth: true, requiresPermission: 'macroscopia:registrar', menu: 'macroscopia' },
  },
  {
    path: '/configuracoes/mascaras',
    name: 'Máscaras de texto',
    component: MascarasTexto,
    meta: { requiresAuth: true, requiresPermission: 'mascaras:gerenciar', menu: 'mascaras' },
  },
  {
    path: '/processamento',
    name: 'Fila do Processamento',
    component: ProcessamentoFila,
    meta: { requiresAuth: true, requiresPermission: 'processamento:registrar', menu: 'processamento' },
  },
  {
    path: '/processamento/:numero(.*)',
    name: 'Bancada do Processamento',
    component: ProcessamentoCaso,
    props: true,
    meta: { requiresAuth: true, requiresPermission: 'processamento:registrar', menu: 'processamento' },
  },
  {
    path: '/ihq',
    name: 'Fila da IHQ',
    component: IhqFila,
    meta: { requiresAuth: true, requiresPermission: 'ihq:registrar', menu: 'ihq' },
  },
  {
    // Código interno da IHQ contém barra (ex.: /ihq/IH-0003/26).
    path: '/ihq/:numero(.*)',
    name: 'Bancada da IHQ',
    component: IhqCaso,
    props: true,
    meta: { requiresAuth: true, requiresPermission: 'ihq:registrar', menu: 'ihq' },
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
  linkActiveClass: 'bg-paper-active-link',
  linkExactActiveClass: 'bg-paper-active-link',
});

router.beforeEach(async (to) => {
  const authStore = useAuthStore();
  await authStore.initializeAuth();

  if (to.path === '/') {
    if (!authStore.isAuthenticated) {
      return { name: 'Login' };
    }
    const destino = rotaInicialPorPermissoes(authStore.hasPermission);
    if (destino !== '/') {
      return destino;
    }
    return true;
  }

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: 'Login' };
  }

  if (to.meta.requiresPermission && !authStore.hasPermission(to.meta.requiresPermission)) {
    const destino = rotaInicialPorPermissoes(authStore.hasPermission);
    return destino !== to.path ? destino : '/';
  }

  return true;
});

export default router;
