import api from './api';

// ---------------------------------------------------------------------------
// API da relação de rejeitadas e não conformidades (RF011, RF019, UC013). Só leitura.
// ---------------------------------------------------------------------------

export type FiltroSituacaoNc = '' | 'PENDENTE' | 'RESOLVIDA';

export interface FiltrosDaRelacao {
  de: string;
  ate: string;
  motivo_id: number | null;
  origem: string;
  situacao: FiltroSituacaoNc;
}

export interface LinhaNaoConformidade {
  id: number;
  registrado_em: string | null;
  codigo_solicitacao: string | null;
  tipo_exame: string | null;
  numero_interno: string | null;
  exame_id: number | null;
  prontuario: string | null;
  identificacao_material: string | null;
  motivo_id: number;
  motivo: string;
  detalhamento: string | null;
  origem: string | null;
  acao: 'DEVOLUCAO' | 'ESTORNO' | 'CANCELAMENTO';
  acao_rotulo: string;
  situacao: 'AGUARDANDO_NOVA_AMOSTRA' | 'RECEBIDA_DEPOIS' | 'NOVA_SOLICITACAO';
  situacao_rotulo: string;
  pendente: boolean;
  resolvida_em: string | null;
  registrado_por: string;
}

export interface RelacaoNaoConformidades {
  de: string;
  ate: string;
  resumo: {
    total: number;
    motivo_mais_frequente: { motivo: string; quantidade: number } | null;
    pendentes: number;
  };
  origens: string[];
  nao_conformidades: LinhaNaoConformidade[];
}

/** Parâmetros da API: filtros vazios não são enviados. */
function parametros(filtros: FiltrosDaRelacao): Record<string, string | number> {
  const saida: Record<string, string | number> = {};
  if (filtros.de) saida.de = filtros.de;
  if (filtros.ate) saida.ate = filtros.ate;
  if (filtros.motivo_id) saida.motivo_id = filtros.motivo_id;
  if (filtros.origem) saida.origem = filtros.origem;
  if (filtros.situacao) saida.situacao = filtros.situacao;
  return saida;
}

export const naoConformidadeService = {
  async listar(filtros: FiltrosDaRelacao): Promise<RelacaoNaoConformidades> {
    const { data } = await api.get<RelacaoNaoConformidades>('/api/nao-conformidades', {
      params: parametros(filtros),
    });
    return data;
  },

  /** Baixa o CSV com os mesmos filtros da tela. */
  async exportarCsv(filtros: FiltrosDaRelacao): Promise<void> {
    const resposta = await api.get<Blob>('/api/nao-conformidades/exportar', {
      params: parametros(filtros),
      responseType: 'blob',
    });
    const disposicao = String(resposta.headers['content-disposition'] ?? '');
    const nome = /filename="([^"]+)"/.exec(disposicao)?.[1] ?? 'nao_conformidades.csv';
    const url = URL.createObjectURL(resposta.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = nome;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
};

/** Dia de hoje (AAAA-MM-DD) no fuso do hospital, deslocado em `dias`. */
export function diaNoHospital(dias = 0): string {
  const momento = new Date(Date.now() + dias * 86_400_000);
  return momento.toLocaleDateString('en-CA', { timeZone: 'America/Recife' });
}
