import api from './api';

// ---------------------------------------------------------------------------
// API dos Indicadores e urgências (RF019, RF020, RF030). Só leitura.
// ---------------------------------------------------------------------------

export interface AlertaDeCongelacao {
  codigo_solicitacao: string;
  origem: string | null;
  residente_plantao: string | null;
}

export interface CardDoIndicador {
  valor: number | null;
  detalhe: string;
}

export interface UrgenciaDoPainel {
  exame_id: number | null;
  numero: string;
  tipo: string;
  etapa: string;
  tempo_decorrido: string;
  minutos: number;
  critico: boolean;
}

export interface QuantidadePorEtapa {
  etapa: string;
  rotulo: string;
  quantidade: number;
}

export interface PainelDeIndicadores {
  mes: string;
  alertas: AlertaDeCongelacao[];
  aviso_aghu: string | null;
  cards: {
    amostras_em_analise: CardDoIndicador;
    liberados_no_prazo: CardDoIndicador;
    fora_do_prazo: CardDoIndicador;
    rejeitadas_ou_canceladas: CardDoIndicador;
  };
  urgencias: UrgenciaDoPainel[];
  exames_por_etapa: QuantidadePorEtapa[];
}

export const indicadoresService = {
  async obterPainel(): Promise<PainelDeIndicadores> {
    const { data } = await api.get<PainelDeIndicadores>('/api/indicadores');
    return data;
  },
};
