import { defineStore } from 'pinia';
import { ref } from 'vue';
import { mensagemDeErro, painelService, ServiceError } from '../services/ap';
import type { ResumoPainel } from '../types/ap';

/** Falha ao carregar o painel: `negado` (403), `indisponivel` (rede/5xx) ou `erro` (demais casos). */
export interface ErroPainel {
  tipo: 'negado' | 'indisponivel' | 'erro';
  mensagem: string;
}

function classificarErro(erro: unknown): ErroPainel {
  if (erro instanceof ServiceError) {
    if (erro.status === 403) {
      return { tipo: 'negado', mensagem: 'Você não tem acesso ao Painel da Coordenação.' };
    }
    if (erro.status >= 500) {
      return { tipo: 'indisponivel', mensagem: 'O painel está indisponível no momento. Tente novamente em instantes.' };
    }
  }
  return { tipo: 'erro', mensagem: mensagemDeErro(erro, 'Não foi possível carregar o Painel da Coordenação.') };
}

/** Painel da Coordenação: totais e andamento por etapa. Em falha, nunca recorre a dados simulados. */
export const usePainelStore = defineStore('painel', () => {
  const resumo = ref<ResumoPainel | null>(null);
  const carregando = ref(false);
  const erro = ref<ErroPainel | null>(null);

  async function carregar(): Promise<void> {
    carregando.value = true;
    erro.value = null;
    try {
      resumo.value = await painelService.obterResumo();
    } catch (falha) {
      resumo.value = null;
      erro.value = classificarErro(falha);
    } finally {
      carregando.value = false;
    }
  }

  return { resumo, carregando, erro, carregar };
});
