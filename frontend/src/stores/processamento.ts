import { defineStore } from 'pinia';
import { ref } from 'vue';
import { useResponsavel } from '../composables/useResponsavel';
import { processamentoService } from '../services/ap';
import type {
  BancadaProcessamento,
  ItemFilaMacroscopia,
  LaminasProcessamento,
  NovaLaminaInput,
  ResultadoChegadaMacroscopia,
  SituacaoFilaMacroscopia,
} from '../types/ap';

/**
 * Bancada do Processamento técnico: fila, chegada, lâminas por cassete e conclusão.
 */
export const useProcessamentoStore = defineStore('processamento', () => {
  const responsavel = useResponsavel();

  const fila = ref<ItemFilaMacroscopia[]>([]);
  const situacao = ref<SituacaoFilaMacroscopia>('TODAS');
  const carregando = ref(false);

  async function carregarFila(): Promise<void> {
    carregando.value = true;
    try {
      fila.value = await processamentoService.listarFila(situacao.value);
    } finally {
      carregando.value = false;
    }
  }

  /** Assume o caso na bancada e recarrega a fila para refletir a nova situação. */
  async function registrarChegada(codigo: string): Promise<ResultadoChegadaMacroscopia> {
    const resultado = await processamentoService.registrarChegada(codigo, responsavel.value);
    await carregarFila();
    return resultado;
  }

  const bancada = ref<BancadaProcessamento | null>(null);

  async function abrirBancada(numeroInterno: string): Promise<BancadaProcessamento> {
    bancada.value = await processamentoService.obterBancada(numeroInterno);
    return bancada.value;
  }

  /** Cada operação de lâmina devolve a lista inteira, que substitui a da bancada. */
  function aplicarLaminas(resultado: LaminasProcessamento): LaminasProcessamento {
    if (bancada.value) bancada.value = { ...bancada.value, laminas: resultado.laminas };
    return resultado;
  }

  async function gerarLaminasSugeridas(numeroInterno: string): Promise<LaminasProcessamento> {
    return aplicarLaminas(await processamentoService.gerarLaminasSugeridas(numeroInterno, responsavel.value));
  }

  async function criarLamina(input: NovaLaminaInput): Promise<LaminasProcessamento> {
    return aplicarLaminas(await processamentoService.criarLamina(input, responsavel.value));
  }

  async function removerLamina(numeroInterno: string, codigo: string): Promise<LaminasProcessamento> {
    return aplicarLaminas(await processamentoService.removerLamina(numeroInterno, codigo, responsavel.value));
  }

  async function concluir(numeroInterno: string): Promise<BancadaProcessamento> {
    bancada.value = await processamentoService.concluir(numeroInterno, responsavel.value);
    return bancada.value;
  }

  return {
    fila, situacao, carregando, carregarFila, registrarChegada,
    bancada, abrirBancada, gerarLaminasSugeridas, criarLamina, removerLamina, concluir,
  };
});
