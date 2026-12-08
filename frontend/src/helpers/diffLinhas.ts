/** Diferença por linha entre duas versões de texto (LCS), para o histórico do laudo. */
export interface LinhaDiff {
  tipo: 'igual' | 'removida' | 'adicionada';
  texto: string;
}

export function diffLinhas(anterior: string, atual: string): LinhaDiff[] {
  const a = anterior.split('\n');
  const b = atual.split('\n');
  const lcs: number[][] = Array.from({ length: a.length + 1 }, () => new Array<number>(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
    }
  }
  const linhas: LinhaDiff[] = [];
  let i = 0;
  let j = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      linhas.push({ tipo: 'igual', texto: a[i] });
      i += 1;
      j += 1;
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) {
      linhas.push({ tipo: 'removida', texto: a[i] });
      i += 1;
    } else {
      linhas.push({ tipo: 'adicionada', texto: b[j] });
      j += 1;
    }
  }
  for (; i < a.length; i += 1) linhas.push({ tipo: 'removida', texto: a[i] });
  for (; j < b.length; j += 1) linhas.push({ tipo: 'adicionada', texto: b[j] });
  return linhas;
}
