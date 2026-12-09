/**
 * Menu lateral do PATLOG (fonte única para o layout e para as rotas provisórias).
 *
 * Cada item aponta para uma rota. Enquanto a tela de um módulo não existe, o router registra a
 * rota com a página "Em construção" (views/EmConstrucao.vue). Para entregar uma tela, declare a
 * rota com o componente real em router/index.ts: a rota declarada lá tem prioridade e a
 * provisória deixa de ser criada.
 */
import type { Component } from 'vue';
import {
  ArchiveBoxIcon,
  BeakerIcon,
  BuildingOffice2Icon,
  ChartBarIcon,
  Cog6ToothIcon,
  FireIcon,
  InboxArrowDownIcon,
  MagnifyingGlassIcon,
  QueueListIcon,
  Squares2X2Icon,
  TruckIcon,
  ViewfinderCircleIcon,
} from '@heroicons/vue/24/outline';

export interface ItemDoMenu {
  rotulo: string;
  rota: string;
  /** Título da página, mostrado no cabeçalho. */
  titulo: string;
  icone: Component;
}

export interface GrupoDoMenu {
  rotulo: string;
  icone: Component;
  itens: ItemDoMenu[];
}

export type EntradaDoMenu = ItemDoMenu | GrupoDoMenu;

export const ehGrupo = (entrada: EntradaDoMenu): entrada is GrupoDoMenu => 'itens' in entrada;

export const MENU: EntradaDoMenu[] = [
  { rotulo: 'Consulta', rota: '/consulta', titulo: 'Consulta e histórico', icone: MagnifyingGlassIcon },
  { rotulo: 'Recebimento', rota: '/recebimento', titulo: 'Recebimento de Amostras', icone: InboxArrowDownIcon },
  {
    rotulo: 'Filas de trabalho',
    icone: QueueListIcon,
    itens: [
      { rotulo: 'Congelação', rota: '/filas/congelacao', titulo: 'Fila – Congelação', icone: FireIcon },
      { rotulo: 'Macroscopia', rota: '/filas/macroscopia', titulo: 'Fila – Macroscopia', icone: ViewfinderCircleIcon },
      { rotulo: 'Processamento', rota: '/filas/processamento', titulo: 'Fila – Processamento', icone: BeakerIcon },
      { rotulo: 'IHQ', rota: '/filas/ihq', titulo: 'Fila – Imuno-histoquímica', icone: Squares2X2Icon },
      { rotulo: 'Microscopia', rota: '/filas/microscopia', titulo: 'Fila – Microscopia', icone: ViewfinderCircleIcon },
      { rotulo: 'Citopatologia', rota: '/filas/citopatologia', titulo: 'Fila – Citopatologia', icone: BeakerIcon },
      { rotulo: 'Arquivo', rota: '/filas/arquivo', titulo: 'Fila – Arquivo', icone: ArchiveBoxIcon },
    ],
  },
  { rotulo: 'Rede terceirizada', rota: '/rede-terceirizada', titulo: 'Rede terceirizada', icone: TruckIcon },
  { rotulo: 'Indicadores e urgências', rota: '/indicadores', titulo: 'Indicadores e urgências', icone: ChartBarIcon },
  { rotulo: 'Administração', rota: '/configuracoes', titulo: 'Administração', icone: Cog6ToothIcon },
];

/** Todos os itens, com os dos grupos, na ordem do menu. */
export const ITENS_DO_MENU: ItemDoMenu[] = MENU.flatMap((entrada) =>
  ehGrupo(entrada) ? entrada.itens : [entrada],
);

export const ICONE_DO_SISTEMA = BuildingOffice2Icon;
