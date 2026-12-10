/**
 * Ponto único de seleção das implementações dos serviços do Sistema AP.
 *
 * A API HTTP é a fonte principal. O mock só é selecionado explicitamente em desenvolvimento
 * (`VITE_AP_SERVICE_MODE=mock`) e implementa os mesmos contratos de `./types`.
 */
import { db, definirAghuDisponivel, reiniciarDb } from '../../mocks/ap/db';
import { aghuServiceMock } from './mock/aghuServiceMock';
import { casoServiceMock } from './mock/casoServiceMock';
import { ihqServiceMock } from './mock/ihqServiceMock';
import { macroscopiaServiceMock } from './mock/macroscopiaServiceMock';
import { mascaraServiceMock } from './mock/mascaraServiceMock';
import { microscopiaServiceMock } from './mock/microscopiaServiceMock';
import { naoConformidadeServiceMock } from './mock/naoConformidadeServiceMock';
import { processamentoServiceMock } from './mock/processamentoServiceMock';
import { copia, latencia } from './mock/util';
import { aghuServiceHttp, auditoriaServiceHttp, casoServiceHttp, ihqServiceHttp, macroscopiaServiceHttp, mascaraServiceHttp, microscopiaServiceHttp, naoConformidadeServiceHttp, painelServiceHttp, processamentoServiceHttp } from './http';
import type { AghuService, AuditoriaService, CasoService, IhqService, MacroscopiaService, MascaraService, MicroscopiaService, NaoConformidadeService, PainelService, ProcessamentoService } from './types';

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
export const macroscopiaService: MacroscopiaService = usarMockLocal ? macroscopiaServiceMock : macroscopiaServiceHttp;
export const mascaraService: MascaraService = usarMockLocal ? mascaraServiceMock : mascaraServiceHttp;
/** O painel usa sempre a API, mesmo no modo mock: indicadores simulados não são exibidos à gestão. */
export const painelService: PainelService = painelServiceHttp;
export const processamentoService: ProcessamentoService = usarMockLocal ? processamentoServiceMock : processamentoServiceHttp;
export const ihqService: IhqService = usarMockLocal ? ihqServiceMock : ihqServiceHttp;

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
    macroscopiaService,
    processamentoService,
    ihqService,
    aghuDisponivel: definirAghuDisponivel,
    reiniciar: reiniciarDb,
  };
}
