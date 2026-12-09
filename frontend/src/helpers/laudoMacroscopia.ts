/**
 * Texto do laudo da macroscopia e resumo da clivagem; espelha `src/helpers/laudo_macroscopia_helper.py`
 * e `src/helpers/clivagem_helper.py` para a pré-visualização na bancada (o backend continua sendo a referência).
 */
import type { AmostraMacroscopia, CasseteMacroscopia, JustificativaSemCassete } from '../types/ap';

type CasseteResumo = Pick<CasseteMacroscopia, 'rotulo' | 'quantidadeFragmentos' | 'fragmentosVarios' | 'coloracoesEspeciais'>;

export const JUSTIFICATIVAS_SEM_CASSETE: Record<JustificativaSemCassete, string> = {
  MATERIAL_EM_FIXADOR: 'material todo em fixador',
  MATERIAL_INSUFICIENTE: 'material insuficiente',
};

/** `Amostra 2 (LESÃO DE PELE – DORSO)`: número e descrição do AGHU, para evitar troca de amostras. */
export function rotuloAmostra(amostra: AmostraMacroscopia): string {
  const descricao = amostra.descricaoMaterial.trim();
  return `Amostra ${amostra.numeroAmostra}${descricao ? ` (${descricao})` : ''}`;
}

/** `1 fragmento`, `3 fragmentos` ou `Vários`; null quando ainda não informado. */
export function textoFragmentos(cassete: { quantidadeFragmentos?: number | null; fragmentosVarios?: boolean }): string | null {
  if (cassete.fragmentosVarios) return 'Vários';
  const quantidade = cassete.quantidadeFragmentos;
  if (!quantidade) return null;
  return `${quantidade} fragmento${quantidade > 1 ? 's' : ''}`;
}

/** `A (2 fragmentos; Giemsa)`. */
export function resumoCassete(cassete: CasseteResumo, nomesColoracoes: Record<string, string>): string {
  const partes = [textoFragmentos(cassete) ?? 'fragmentos não informados', ...cassete.coloracoesEspeciais.map((c) => nomesColoracoes[c] ?? c)];
  return `${cassete.rotulo} (${partes.join('; ')})`;
}

/** Linha da clivagem de uma amostra no laudo: cassetes ou a justificativa da ausência. */
export function resumoClivagemAmostra(
  cassetes: CasseteResumo[],
  justificativa: JustificativaSemCassete | null | undefined,
  nomesColoracoes: Record<string, string>,
): string | null {
  if (cassetes.length) return `Cassetes: ${cassetes.map((c) => resumoCassete(c, nomesColoracoes)).join(', ')}.`;
  return justificativa ? `Sem cassete: ${JUSTIFICATIVAS_SEM_CASSETE[justificativa]}.` : null;
}

/** `3 cassetes · 5 fragmentos`, ou `5 fragmentos + vários` quando algum cassete tem “Vários” (nunca inventa número). */
export function totaisClivagem(cassetes: Pick<CasseteResumo, 'quantidadeFragmentos' | 'fragmentosVarios'>[]): string {
  const contados = cassetes.filter((c) => !c.fragmentosVarios).reduce((soma, c) => soma + (c.quantidadeFragmentos ?? 0), 0);
  const varios = cassetes.some((c) => c.fragmentosVarios);
  const fragmentos = varios ? (contados ? `${contados} fragmento${contados !== 1 ? 's' : ''} + vários` : 'vários') : `${contados} fragmento${contados !== 1 ? 's' : ''}`;
  return `${cassetes.length} cassete${cassetes.length !== 1 ? 's' : ''} · ${fragmentos}`;
}

/** Número interno no topo e um parágrafo por amostra (laudo guardado no sistema, decisão D1 de 08/12), com a clivagem ao fim. */
export function textoConsolidado(
  numeroInterno: string,
  descricoes: (AmostraMacroscopia & { texto: string; clivagem?: string | null })[],
): string {
  const paragrafos = descricoes.map((item) => {
    const paragrafo = `${rotuloAmostra(item)}: ${item.texto.trim()}`;
    return item.clivagem ? `${paragrafo}\n${item.clivagem}` : paragrafo;
  });
  return [numeroInterno, ...paragrafos].join('\n\n');
}
