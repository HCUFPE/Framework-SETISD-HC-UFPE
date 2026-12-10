import { defineStore } from 'pinia';
import { ref } from 'vue';
import { useResponsavel } from '../composables/useResponsavel';
import { ihqService } from '../services/ap';
import type {
  AtualizarRodadaIhqInput,
  BancadaIhq,
  ConcluirExameIhqInput,
  ConcluirRodadaIhqInput,
  CriarRodadaIhqInput,
  ItemFilaIhq,
  ResultadoChegadaIhq,
  ResultadoConclusaoIhq,
  ResultadoRodadaIhq,
  SituacaoFilaIhq,
} from '../types/ap';

/**
 * Fila, chegada e bancada de Imuno-histoquímica (IHQ).
 */
export const useIhqStore = defineStore('ihq', () => {
  const responsavel = useResponsavel();

  const fila = ref<ItemFilaIhq[]>([]);
  const situacao = ref<SituacaoFilaIhq>('TODAS');
  const somenteUrgentes = ref(false);
  const busca = ref('');
  const carregando = ref(false);

  async function carregarFila(): Promise<void> {
    carregando.value = true;
    try {
      fila.value = await ihqService.listarFila({
        situacao: situacao.value,
        somenteUrgentes: somenteUrgentes.value,
        busca: busca.value,
      });
    } finally {
      carregando.value = false;
    }
  }

  /** Registra chegada do exame na bancada e recarrega a fila para refletir a nova situação. */
  async function registrarChegada(codigo: string): Promise<ResultadoChegadaIhq> {
    const resultado = await ihqService.registrarChegada(codigo, responsavel.value);
    await carregarFila();
    return resultado;
  }

  const bancada = ref<BancadaIhq | null>(null);

  async function abrirBancada(codigoInternoIhq: string): Promise<BancadaIhq> {
    bancada.value = await ihqService.obterBancada(codigoInternoIhq);
    return bancada.value;
  }

  async function criarRodada(input: CriarRodadaIhqInput): Promise<ResultadoRodadaIhq> {
    const resultado = await ihqService.criarRodada(input, responsavel.value);
    bancada.value = resultado.bancada;
    return resultado;
  }

  async function atualizarRodada(input: AtualizarRodadaIhqInput): Promise<ResultadoRodadaIhq> {
    const resultado = await ihqService.atualizarRodada(input, responsavel.value);
    bancada.value = resultado.bancada;
    return resultado;
  }

  async function concluirRodada(input: ConcluirRodadaIhqInput): Promise<ResultadoRodadaIhq> {
    const resultado = await ihqService.concluirRodada(input, responsavel.value);
    bancada.value = resultado.bancada;
    return resultado;
  }

  async function concluirExame(input: ConcluirExameIhqInput): Promise<ResultadoConclusaoIhq> {
    const resultado = await ihqService.concluirExame(input, responsavel.value);
    bancada.value = resultado.bancada;
    return resultado;
  }

  return {
    fila,
    situacao,
    somenteUrgentes,
    busca,
    carregando,
    carregarFila,
    registrarChegada,
    bancada,
    abrirBancada,
    criarRodada,
    atualizarRodada,
    concluirRodada,
    concluirExame,
  };
});
