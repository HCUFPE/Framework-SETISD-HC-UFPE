import { defineStore } from 'pinia';
import { ref } from 'vue';
import { useResponsavel } from '../composables/useResponsavel';
import { macroscopiaService } from '../services/ap';
import type {
  AlterarCasseteInput,
  BancadaMacroscopia,
  ClivagemMacroscopia,
  ConcluirMacroscopiaInput,
  CorrecaoLaudoInput,
  ItemFilaMacroscopia,
  NaoConformidadeMacroscopiaInput,
  NovoCasseteInput,
  RegistroMacroscopia,
  RegistroMacroscopiaInput,
  ResultadoChegadaMacroscopia,
  ResultadoNaoConformidadeMacroscopia,
  SituacaoFilaMacroscopia,
} from '../types/ap';

/**
 * Bancada de Macroscopia: fila, chegada, registro, clivagem em cassetes e conclusão.
 */
export const useMacroscopiaStore = defineStore('macroscopia', () => {
  const responsavel = useResponsavel();

  const fila = ref<ItemFilaMacroscopia[]>([]);
  const situacao = ref<SituacaoFilaMacroscopia>('TODAS');
  const carregando = ref(false);

  async function carregarFila(): Promise<void> {
    carregando.value = true;
    try {
      fila.value = await macroscopiaService.listarFila(situacao.value);
    } finally {
      carregando.value = false;
    }
  }

  /** Assume o caso na bancada e recarrega a fila para refletir a nova situação. */
  async function registrarChegada(codigo: string): Promise<ResultadoChegadaMacroscopia> {
    const resultado = await macroscopiaService.registrarChegada(codigo, responsavel.value);
    await carregarFila();
    return resultado;
  }

  /** Bancada aberta (caso, amostras e registro). */
  const bancada = ref<BancadaMacroscopia | null>(null);

  async function abrirBancada(numeroInterno: string): Promise<BancadaMacroscopia> {
    bancada.value = await macroscopiaService.obterBancada(numeroInterno);
    return bancada.value;
  }

  async function salvarRascunho(input: RegistroMacroscopiaInput): Promise<RegistroMacroscopia> {
    const registro = await macroscopiaService.salvarRascunho(input, responsavel.value);
    if (bancada.value) bancada.value = { ...bancada.value, registro };
    return registro;
  }

  async function concluir(input: ConcluirMacroscopiaInput): Promise<BancadaMacroscopia> {
    bancada.value = await macroscopiaService.concluir(input, responsavel.value);
    return bancada.value;
  }

  /** Clivagem: cada operação devolve a lista inteira, que substitui a da bancada. */
  function aplicarClivagem(clivagem: ClivagemMacroscopia): ClivagemMacroscopia {
    if (bancada.value) bancada.value = { ...bancada.value, cassetes: clivagem.cassetes };
    return clivagem;
  }

  async function criarCassete(input: NovoCasseteInput): Promise<ClivagemMacroscopia> {
    return aplicarClivagem(await macroscopiaService.criarCassete(input, responsavel.value));
  }

  async function alterarCassete(input: AlterarCasseteInput): Promise<ClivagemMacroscopia> {
    return aplicarClivagem(await macroscopiaService.alterarCassete(input, responsavel.value));
  }

  async function removerCassete(numeroInterno: string, codigo: string): Promise<ClivagemMacroscopia> {
    return aplicarClivagem(await macroscopiaService.removerCassete(numeroInterno, codigo, responsavel.value));
  }

  async function umCassetePorAmostra(numeroInterno: string): Promise<ClivagemMacroscopia> {
    return aplicarClivagem(await macroscopiaService.umCassetePorAmostra(numeroInterno, responsavel.value));
  }

  /** Não conformidade: o caso sai da bancada (devolvido ou cancelado); a tela volta à fila. */
  async function registrarNaoConformidade(input: NaoConformidadeMacroscopiaInput): Promise<ResultadoNaoConformidadeMacroscopia> {
    return macroscopiaService.registrarNaoConformidade(input, responsavel.value);
  }

  /** Correção do laudo: atualiza as versões da bancada aberta. */
  async function corrigirLaudo(input: CorrecaoLaudoInput): Promise<void> {
    const { versoes } = await macroscopiaService.corrigirLaudo(input, responsavel.value);
    if (bancada.value?.caso.numeroInterno === input.numeroInterno) bancada.value = { ...bancada.value, laudos: versoes };
  }

  return {
    fila, situacao, carregando, carregarFila, registrarChegada, registrarNaoConformidade, corrigirLaudo,
    bancada, abrirBancada, salvarRascunho, concluir,
    criarCassete, alterarCassete, removerCassete, umCassetePorAmostra,
  };
});
