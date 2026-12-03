/**
 * Ponto único de seleção das implementações dos serviços do Sistema AP.
 *
 * A API HTTP é a fonte principal. O mock só é selecionado explicitamente em desenvolvimento
 * (`VITE_AP_SERVICE_MODE=mock`) e implementa os mesmos contratos de `./types`.
 */
import { db, definirAghuDisponivel, reiniciarDb } from '../../mocks/ap/db';
import { aghuServiceMock } from './mock/aghuServiceMock';
import { casoServiceMock } from './mock/casoServiceMock';
import { microscopiaServiceMock } from './mock/microscopiaServiceMock';
import { naoConformidadeServiceMock } from './mock/naoConformidadeServiceMock';
import { copia, latencia } from './mock/util';
import { aghuServiceHttp, auditoriaServiceHttp, casoServiceHttp, microscopiaServiceHttp, naoConformidadeServiceHttp } from './http';
import type { AghuService, AuditoriaService, CasoService, MicroscopiaService, NaoConformidadeService } from './types';

export * from './types';

const usarMockLocal = import.meta.env.DEV && import.meta.env.VITE_AP_SERVICE_MODE === 'mock';

const auditoriaServiceMock: AuditoriaService = {
  async listar() {
    await latencia(100);
    return copia(db.auditoria);
  },
};

export const aghuService: AghuService = usarMockLocal ? aghuServiceMock : aghuServiceHttp;
export const casoService: CasoService = usarMockLocal ? casoServiceMock : casoServiceHttp;
export const naoConformidadeService: NaoConformidadeService = usarMockLocal ? naoConformidadeServiceMock : naoConformidadeServiceHttp;
export const microscopiaService: MicroscopiaService = usarMockLocal ? microscopiaServiceMock : microscopiaServiceHttp;
export const auditoriaService: AuditoriaService = usarMockLocal ? auditoriaServiceMock : auditoriaServiceHttp;

/**
 * Em desenvolvimento, expõe os serviços e controles do mock no console do navegador
 * (`window.apMock`), para verificação manual: ex. `apMock.aghuDisponivel(false)`.
 */
if (usarMockLocal && typeof window !== 'undefined') {
  (window as unknown as Record<string, unknown>).apMock = {
    aghuService,
    casoService,
    naoConformidadeService,
    auditoriaService,
    aghuDisponivel: definirAghuDisponivel,
    reiniciar: reiniciarDb,
  };
}
