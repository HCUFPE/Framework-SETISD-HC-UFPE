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
import FilaMacroscopia from '../views/FilaMacroscopia.vue';
import FilaProcessamento from '../views/FilaProcessamento.vue';
import MacroscopiaDetalhe from '../views/MacroscopiaDetalhe.vue';
import ProcessamentoDetalhe from '../views/ProcessamentoDetalhe.vue';
import RedeTerceirizada from '../views/RedeTerceirizada.vue';
import RegistrarEnvio from '../views/RegistrarEnvio.vue';
import Processamento from '../views/Processamento.vue';
import FilaCitopatologia from '../views/FilaCitopatologia.vue';
import FilaArquivo from '../views/FilaArquivo.vue';
import ArquivoDetalhe from '../views/ArquivoDetalhe.vue';
import CitopatologiaDetalhe from '../views/CitopatologiaDetalhe.vue';
import Consulta from '../views/Consulta.vue';
import Indicadores from '../views/Indicadores.vue';
import EstornarCancelarExame from '../views/EstornarCancelarExame.vue';
import NaoConformidades from '../views/NaoConformidades.vue';
import FilaIhq from '../views/FilaIhq.vue';
import IhqDetalhe from '../views/IhqDetalhe.vue';
import FilaMicroscopia from '../views/FilaMicroscopia.vue';
import MicroscopiaDetalhe from '../views/MicroscopiaDetalhe.vue';
import LaudoIhqDetalhe from '../views/LaudoIhqDetalhe.vue';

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
    path: '/consulta',
    name: 'Consulta',
    component: Consulta,
    meta: { requiresAuth: true, titulo: 'Consulta' },
  },
  {
    path: '/recebimento/nao-conformidades',
    name: 'Rejeitadas e não conformidades',
    component: NaoConformidades,
    meta: { requiresAuth: true, titulo: 'Rejeitadas e não conformidades' },
  },
  {
    path: '/recebimento/exames/:id(\\d+)/estornar-cancelar',
    name: 'EstornarCancelarExame',
    component: EstornarCancelarExame,
    meta: { requiresAuth: true, titulo: 'Estornar ou cancelar exame' },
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
    path: '/filas/macroscopia',
    name: 'FilaMacroscopia',
    component: FilaMacroscopia,
    meta: { requiresAuth: true, titulo: 'Fila – Macroscopia' },
  },
  {
    path: '/filas/processamento',
    name: 'FilaProcessamento',
    component: FilaProcessamento,
    meta: { requiresAuth: true, titulo: 'Fila – Processamento' },
  },
  {
    path: '/macroscopia/:id',
    name: 'MacroscopiaDetalhe',
    component: MacroscopiaDetalhe,
    meta: { requiresAuth: true, titulo: 'Macroscopia' },
  },
  {
    path: '/processamento/:id',
    name: 'ProcessamentoDetalhe',
    component: ProcessamentoDetalhe,
    meta: { requiresAuth: true, titulo: 'Processamento' },
  },
  {
    path: '/indicadores',
    name: 'Indicadores',
    component: Indicadores,
    meta: { requiresAuth: true, titulo: 'Indicadores e urgências' },
  },
  {
    path: '/configuracoes',
    name: 'Configuracoes',
    component: Configuracoes,
    meta: { requiresAuth: true, titulo: 'Administração' },
  },
  {
    path: '/filas/citopatologia',
    name: 'FilaCitopatologia',
    component: FilaCitopatologia,
    meta: { requiresAuth: true, titulo: 'Fila da Citopatologia' },
  },
  {
    path: '/filas/arquivo',
    name: 'FilaArquivo',
    component: FilaArquivo,
    meta: { requiresAuth: true, titulo: 'Fila do Arquivo' },
  },
  {
    path: '/filas/ihq',
    name: 'FilaIhq',
    component: FilaIhq,
    meta: { requiresAuth: true, titulo: 'Fila – Imuno-histoquímica' },
  },
  {
    path: '/filas/ihq/:id(\\d+)',
    name: 'IhqDetalhe',
    component: IhqDetalhe,
    meta: { requiresAuth: true, titulo: 'IHQ – Rotina técnica' },
  },
  {
    path: '/filas/microscopia',
    name: 'FilaMicroscopia',
    component: FilaMicroscopia,
    meta: { requiresAuth: true, titulo: 'Fila – Microscopia' },
  },
  {
    path: '/filas/microscopia/:id(\\d+)',
    name: 'MicroscopiaDetalhe',
    component: MicroscopiaDetalhe,
    meta: { requiresAuth: true, titulo: 'Microscopia e Laudo' },
  },
  {
    path: '/filas/microscopia/ihq/:id(\\d+)',
    name: 'LaudoIhqDetalhe',
    component: LaudoIhqDetalhe,
    meta: { requiresAuth: true, titulo: 'Laudo de IHQ' },
  },
  {
    path: '/processamento',
    name: 'Processamento',
    component: Processamento,
    meta: { requiresAuth: true, titulo: 'Processamento' },
  },
  {
    path: '/rede-terceirizada',
    name: 'RedeTerceirizada',
    component: RedeTerceirizada,
    meta: { requiresAuth: true, titulo: 'Rede terceirizada' },
  },
  {
    path: '/registrar-envio',
    name: 'RegistrarEnvio',
    component: RegistrarEnvio,
    meta: { requiresAuth: true, titulo: 'Registrar envio para a rede terceirizada' },
  },
  {
    path: '/arquivo/:id',
    name: 'ArquivoDetalhe',
    component: ArquivoDetalhe,
    meta: { requiresAuth: true, titulo: 'Detalhe do Arquivo' },
  },
  {
    path: '/citopatologia/:id',
    name: 'CitopatologiaDetalhe',
    component: CitopatologiaDetalhe,
    meta: { requiresAuth: true, titulo: 'Detalhe da Citopatologia' },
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