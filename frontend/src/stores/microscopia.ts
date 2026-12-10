import { defineStore } from 'pinia';
import { ref } from 'vue';
import { mensagemDeErro, microscopiaService, ServiceError } from '../services/ap';
import type { ItemFilaMicroscopia } from '../types/ap';

/** Filtros da fila da Microscopia (mantidos ao ir e voltar do detalhe do caso). */
export interface FiltrosFila {
  busca: string;
  somenteUrgentes: boolean;
}

export const filtrosFilaVazios = (): FiltrosFila => ({ busca: '', somenteUrgentes: false });

/** Falha ao carregar a fila: `negado` (403), `indisponivel` (rede/5xx) ou `erro` (demais casos). */
export interface ErroFila {
  tipo: 'negado' | 'indisponivel' | 'erro';
  mensagem: string;
}

/** Classifica o erro sem trocar a fonte de dados: a fila nunca recorre a mock em caso de falha. */
function classificarErro(erro: unknown, fila = 'fila da Microscopia'): ErroFila {
  if (erro instanceof ServiceError) {
    if (erro.status === 403) {
      return { tipo: 'negado', mensagem: `Você não tem acesso à ${fila}.` };
    }
    if (erro.status >= 500) {
      return { tipo: 'indisponivel', mensagem: `A ${fila} está indisponível no momento. Tente novamente em instantes.` };
    }
  }
  return { tipo: 'erro', mensagem: mensagemDeErro(erro, `Não foi possível carregar a ${fila}.`) };
}

/** Fila de trabalho da Microscopia: casos HP aguardando a análise microscópica. */
export const useMicroscopiaStore = defineStore('microscopia', () => {
  const itens = ref<ItemFilaMicroscopia[]>([]);
  const carregando = ref(false);
  const erro = ref<ErroFila | null>(null);
  const filtros = ref<FiltrosFila>(filtrosFilaVazios());

  /** Carrega a fila. Em falha, mantém a lista vazia e expõe o erro, sem dados de substituição. */
  async function carregar(): Promise<void> {
    carregando.value = true;
    erro.value = null;
    try {
      itens.value = await microscopiaService.listarFila();
    } catch (falha) {
      itens.value = [];
      erro.value = classificarErro(falha);
    } finally {
      carregando.value = false;
    }
  }

  // Fila de aprovação do patologista: mesmos itens, ordem e filtros da fila da Microscopia.
  const itensAprovacao = ref<ItemFilaMicroscopia[]>([]);
  const carregandoAprovacao = ref(false);
  const erroAprovacao = ref<ErroFila | null>(null);
  const filtrosAprovacao = ref<FiltrosFila>(filtrosFilaVazios());

  async function carregarAprovacao(): Promise<void> {
    carregandoAprovacao.value = true;
    erroAprovacao.value = null;
    try {
      itensAprovacao.value = await microscopiaService.listarFilaAprovacao();
    } catch (falha) {
      itensAprovacao.value = [];
      erroAprovacao.value = classificarErro(falha, 'fila de aprovação');
    } finally {
      carregandoAprovacao.value = false;
    }
  }

  return {
    itens, carregando, erro, filtros, carregar,
    itensAprovacao, carregandoAprovacao, erroAprovacao, filtrosAprovacao, carregarAprovacao,
  };
});
