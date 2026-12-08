/** Lacunas das máscaras: `{{nome}}` para digitar e `{{nome: opção 1 | opção 2}}` para escolher (espelha o backend). */
import type { LacunaMascara } from '../types/ap';

const LACUNA = /\{\{\s*([^{}:|]+?)\s*(?::([^{}]*))?\}\}/g;

export function lacunas(texto: string): LacunaMascara[] {
  const vistas = new Map<string, LacunaMascara>();
  for (const [, bruto, opcoesBrutas] of texto.matchAll(LACUNA)) {
    const nome = bruto.trim();
    const opcoes = (opcoesBrutas ?? '').split('|').map((item) => item.trim()).filter(Boolean);
    const atual = vistas.get(nome);
    if (!atual) vistas.set(nome, { nome, opcoes });
    else if (opcoes.length && !atual.opcoes.length) atual.opcoes = opcoes;
  }
  return [...vistas.values()];
}

export function errosMarcacao(texto: string): string[] {
  const erros: string[] = [];
  const semLacunas = texto.replace(LACUNA, '');
  if (semLacunas.includes('{{') || semLacunas.includes('}}')) {
    erros.push('Há uma lacuna mal escrita: use {{nome}} ou {{nome: opção 1 | opção 2}}.');
  }
  for (const [, nome, opcoes] of texto.matchAll(LACUNA)) {
    if (opcoes !== undefined && !opcoes.split('|').some((item) => item.trim())) {
      erros.push(`A lacuna “${nome.trim()}” tem “:” mas nenhuma opção.`);
    }
  }
  return erros;
}

/** Substitui cada lacuna preenchida; as vazias continuam marcadas e impedem a conclusão. */
export function montarTexto(texto: string, valores: Record<string, string>): string {
  return texto.replace(LACUNA, (marca, bruto: string) => valores[bruto.trim()]?.trim() || marca);
}

export function temLacunaPendente(texto: string): boolean {
  return new RegExp(LACUNA.source).test(texto);
}
