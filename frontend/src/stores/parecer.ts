import { defineStore } from 'pinia';
import { ref } from 'vue';
import { casoService, mensagemDeErro, microscopiaService, ServiceError } from '../services/ap';
import type { CasoAp, ParecerCaso } from '../types/ap';

/** Falha ao abrir o caso: `negado` (403), `nao_encontrado` (404), `indisponivel` (rede/5xx) ou `erro`. */
export interface ErroParecer {
  tipo: 'negado' | 'nao_encontrado' | 'indisponivel' | 'erro';
  mensagem: string;
}

function classificarErro(erro: unknown): ErroParecer {
  if (erro instanceof ServiceError) {
    if (erro.status === 403) return { tipo: 'negado', mensagem: 'Você não tem acesso a este parecer.' };
    if (erro.status === 404) return { tipo: 'nao_encontrado', mensagem: erro.detail };
    if (erro.status >= 500) return { tipo: 'indisponivel', mensagem: 'O servidor está indisponível no momento. Tente novamente em instantes.' };
  }
  return { tipo: 'erro', mensagem: mensagemDeErro(erro, 'Não foi possível abrir o caso.') };
}

/**
 * Parecer preliminar de um caso (residente) e revisão (patologista).
 * As ações devolvem o parecer atualizado; os erros (409/422) sobem para a tela exibir a mensagem do servidor.
 */
export const useParecerStore = defineStore('parecer', () => {
  const parecer = ref<ParecerCaso | null>(null);
  /** Caso completo, para o contexto (solicitação, macroscopia, processamento e materiais). */
  const caso = ref<CasoAp | null>(null);
  const carregando = ref(false);
  const erro = ref<ErroParecer | null>(null);

  async function abrir(numeroInterno: string): Promise<void> {
    carregando.value = true;
    erro.value = null;
    try {
      const [resposta, completo] = await Promise.all([
        microscopiaService.obterParecer(numeroInterno),
        casoService.obter(numeroInterno),
      ]);
      parecer.value = resposta;
      caso.value = completo;
    } catch (falha) {
      parecer.value = null;
      caso.value = null;
      erro.value = classificarErro(falha);
    } finally {
      carregando.value = false;
    }
  }

  /** Recarrega só o caso completo (status e histórico mudam depois de cada ação). */
  async function recarregarCaso(numeroInterno: string): Promise<void> {
    try {
      caso.value = await casoService.obter(numeroInterno);
    } catch {
      // O parecer já foi atualizado; uma falha aqui só deixa o contexto desatualizado até recarregar.
    }
  }

  async function aplicar(numeroInterno: string, acao: Promise<ParecerCaso>): Promise<ParecerCaso> {
    parecer.value = await acao;
    await recarregarCaso(numeroInterno);
    return parecer.value;
  }

  const salvar = (numero: string, texto: string) => aplicar(numero, microscopiaService.salvarRascunho(numero, texto));
  const enviar = (numero: string, texto: string) => aplicar(numero, microscopiaService.enviarParecer(numero, texto));
  const devolver = (numero: string, motivo: string) => aplicar(numero, microscopiaService.devolverParecer(numero, motivo));
  const aprovar = (numero: string) => aplicar(numero, microscopiaService.aprovarParecer(numero));

  return { parecer, caso, carregando, erro, abrir, salvar, enviar, devolver, aprovar };
});
