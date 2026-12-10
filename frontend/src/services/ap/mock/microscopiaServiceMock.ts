/**
 * Mock local da fila da Microscopia, usado somente quando selecionado explicitamente em
 * desenvolvimento (`VITE_AP_SERVICE_MODE=mock`). Aplica o mesmo critério e a mesma ordem da API.
 */
import { resumoMaterial } from '../../../helpers/aghu';
import { db } from '../../../mocks/ap/db';
import type { ItemFilaMicroscopia } from '../../../types/ap';
import { ServiceError, type MicroscopiaService } from '../types';
import { latencia, montarCaso } from './util';

export const microscopiaServiceMock: MicroscopiaService = {
  async listarFila(): Promise<ItemFilaMicroscopia[]> {
    await latencia();
    return db.casos
      .map(montarCaso)
      .filter((c) => c.tipoExame === 'HP' && c.status === 'EM_MICROSCOPIA' && c.etapaAtual === 'MICROSCOPIA')
      .map((c) => ({
        numeroInterno: c.numeroInterno,
        tipoExame: c.tipoExame,
        codigoSolicitacao: c.solicitacao.codigoSolicitacao,
        nomePaciente: c.solicitacao.nomePaciente,
        prontuario: c.solicitacao.prontuario,
        material: resumoMaterial(c.solicitacao),
        urgente: c.urgente,
        etapaAtualDesde: c.etapaAtualDesde,
      }))
      .sort(
        (a, b) =>
          Number(b.urgente) - Number(a.urgente) || a.etapaAtualDesde.localeCompare(b.etapaAtualDesde),
      );
  },
  // Parecer e revisão só existem com a API: erro explícito, sem dados simulados.
  obterParecer: semParecerNoMock,
  salvarRascunho: semParecerNoMock,
  enviarParecer: semParecerNoMock,
  listarFilaAprovacao: semParecerNoMock,
  devolverParecer: semParecerNoMock,
  aprovarParecer: semParecerNoMock,
};

async function semParecerNoMock(): Promise<never> {
  throw new ServiceError(503, 'O parecer e a revisão só funcionam com a API (VITE_AP_SERVICE_MODE diferente de mock).');
}
