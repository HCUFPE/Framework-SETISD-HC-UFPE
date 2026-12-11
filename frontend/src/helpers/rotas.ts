import type { RouteLocationRaw } from 'vue-router';

/**
 * Rota do detalhe de um caso com a barra do número interno legível na URL
 * (ex.: `/casos/HP-0003/26`, e não `/casos/HP-0003%2F26`).
 */
export function rotaDoCaso(
  numeroInterno: string,
  opcoes: { aba?: string; item?: string } = {},
): RouteLocationRaw {
  const query: Record<string, string> = {};
  if (opcoes.aba) query.aba = opcoes.aba;
  if (opcoes.item) query.item = opcoes.item;
  return { path: `/casos/${numeroInterno}`, query };
}

const ROTAS_INICIAIS_POR_PERMISSAO: ReadonlyArray<readonly [permissao: string, rota: string]> = [
  ['recepcao:receber', '/recepcao'],
  ['seguranca:gerenciar', '/casos'],
  // O patologista começa pelos pareceres aguardando revisão.
  ['microscopia:revisar_parecer', '/aprovacao'],
  ['microscopia:consultar', '/microscopia'],
  ['macroscopia:registrar', '/macroscopia'],
  ['processamento:registrar', '/processamento'],
  ['ihq:registrar', '/ihq'],
  ['casos:consultar', '/casos'],
];

/**
 * Determina a tela principal de trabalho do usuário autenticado conforme suas permissões,
 * recaindo em `/` apenas quando a conta não possui perfil com tela inicial atribuída.
 */
export function rotaInicialPorPermissoes(hasPermission: (permissao: string) => boolean): string {
  for (const [permissao, rota] of ROTAS_INICIAIS_POR_PERMISSAO) {
    if (hasPermission(permissao)) return rota;
  }
  return '/';
}
