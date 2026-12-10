/**
 * Implementação mock da fila e chegada da Imuno-histoquímica, espelhando
 * `src/controllers/ihq_controller.py` para `VITE_AP_SERVICE_MODE=mock`.
 */
import { db } from '../../../mocks/ap/db';
import type {
  CasoAp,
  CasoEtapa,
  ExameIhq,
  FiltrosFilaIhq,
  ItemFilaIhq,
  ItemMaterial,
  Responsavel,
  ResultadoChegadaIhq,
  StatusExameIhq,
} from '../../../types/ap';
import { ServiceError, type IhqService } from '../types';
import {
  agoraIso,
  copia,
  latencia,
  montarCaso,
  normalizarCodigo,
  normalizarTexto,
  registrarAuditoria,
  registrarHistorico,
} from './util';

const STATUS_EXAME_ENCERRADOS = new Set<StatusExameIhq>([
  'CANCELADA',
  'RETORNADA_MICROSCOPIA',
  'RESULTADO_REGISTRADO',
]);
const STATUS_CASO_EXCLUIDOS = new Set(['DEVOLVIDO', 'CANCELADO']);

function achatarMateriais(itens: ItemMaterial[]): ItemMaterial[] {
  return itens.flatMap((item) => [item, ...achatarMateriais(item.filhos ?? [])]);
}

function contarBlocosAtivos(caso: CasoAp): number {
  return achatarMateriais(caso.materiais).filter(
    (item) =>
      (item.tipoItem === 'BLOCO' || item.tipoItem === 'CELL_BLOCK') &&
      item.status !== 'DESCARTADO_CONFORME_REGRA',
  ).length;
}

function extrairCodigoAghu(leitura: string): string {
  if (leitura.includes(':')) return leitura.split(':', 1)[0];
  const idx = leitura.lastIndexOf('-');
  if (idx > 0 && /^\d+$/.test(leitura.slice(idx + 1))) return leitura.slice(0, idx);
  if (/^\d{9,10}$/.test(leitura)) {
    const prefixo = leitura.slice(0, -3);
    return prefixo.replace(/^0+/, '') || prefixo;
  }
  return leitura;
}

function ocorrenciaAtivaIhq(caso: CasoAp, codigoIhq: string): CasoEtapa | undefined {
  const ativas = caso.etapas.filter(
    (etapa) =>
      etapa.etapa === 'IHQ' &&
      (etapa.status === 'PENDENTE' || etapa.status === 'EM_ANDAMENTO') &&
      (!etapa.codigoInternoIhq || etapa.codigoInternoIhq === codigoIhq),
  );
  return ativas[ativas.length - 1];
}

function selecionarExameDaLista(
  exames: Array<{ caso: CasoAp; ihq: ExameIhq }>,
  contexto: string,
): { caso: CasoAp; ihq: ExameIhq } {
  const ativos = exames.filter((par) => !STATUS_EXAME_ENCERRADOS.has(par.ihq.status));
  if (ativos.length === 1) return ativos[0];
  if (ativos.length > 1) {
    const codigos = ativos
      .map((par) => par.ihq.codigoInternoIhq)
      .sort()
      .join(', ');
    throw new ServiceError(
      409,
      `${contexto} possui mais de uma IHQ ativa (${codigos}). Informe o código interno da IHQ desejada.`,
    );
  }
  return exames[exames.length - 1];
}

function resolverExame(codigoBruto: string): { caso: CasoAp; ihq: ExameIhq } {
  const leitura = normalizarCodigo(codigoBruto);
  if (!leitura) {
    throw new ServiceError(422, 'Informe o código lido ou o código interno da IHQ.');
  }

  // 1. Código interno da própria IHQ
  for (const caso of db.casos) {
    const ihq = caso.ihqs.find((item) => item.codigoInternoIhq === leitura);
    if (ihq) return { caso, ihq };
  }

  // 2. Número interno do caso de origem
  const casoDireto = db.casos.find((caso) => caso.numeroInterno === leitura);
  if (casoDireto) {
    if (!casoDireto.ihqs.length) {
      throw new ServiceError(404, `O caso ${casoDireto.numeroInterno} não possui exame de IHQ vinculado.`);
    }
    return selecionarExameDaLista(
      casoDireto.ihqs.map((ihq) => ({ caso: casoDireto, ihq })),
      `O caso ${casoDireto.numeroInterno}`,
    );
  }

  // 3. Item de material do caso
  const casoPorMaterial = db.casos.find((caso) =>
    achatarMateriais(caso.materiais).some((item) => item.codigo === leitura),
  );
  if (casoPorMaterial) {
    if (!casoPorMaterial.ihqs.length) {
      throw new ServiceError(404, `O caso ${casoPorMaterial.numeroInterno} não possui exame de IHQ vinculado.`);
    }
    return selecionarExameDaLista(
      casoPorMaterial.ihqs.map((ihq) => ({ caso: casoPorMaterial, ihq })),
      `O caso ${casoPorMaterial.numeroInterno}`,
    );
  }

  // 4. Etiqueta AGHU
  const codigoAghu = extrairCodigoAghu(leitura);
  const porSolicitacaoIhq = db.casos.flatMap((caso) =>
    caso.ihqs
      .filter((ihq) => ihq.solicitacaoAghuCodigo === codigoAghu)
      .map((ihq) => ({ caso, ihq })),
  );
  if (porSolicitacaoIhq.length) {
    return selecionarExameDaLista(porSolicitacaoIhq, `A solicitação AGHU ${codigoAghu}`);
  }

  const casoPorAghu = db.casos.find((caso) => caso.solicitacao.codigoSolicitacao === codigoAghu);
  if (casoPorAghu && casoPorAghu.ihqs.length) {
    return selecionarExameDaLista(
      casoPorAghu.ihqs.map((ihq) => ({ caso: casoPorAghu, ihq })),
      `O caso ${casoPorAghu.numeroInterno}`,
    );
  }

  throw new ServiceError(404, `Nenhum exame de IHQ encontrado para o código ${leitura}.`);
}

export const ihqServiceMock: IhqService = {
  async listarFila(filtros: FiltrosFilaIhq = {}): Promise<ItemFilaIhq[]> {
    await latencia();
    const termo = filtros.busca ? normalizarTexto(filtros.busca) : '';
    const itens: ItemFilaIhq[] = [];

    for (const caso of db.casos) {
      if (STATUS_CASO_EXCLUIDOS.has(caso.status)) continue;
      const quantidadeBlocos = contarBlocosAtivos(caso);

      for (const ihq of caso.ihqs) {
        if (STATUS_EXAME_ENCERRADOS.has(ihq.status)) continue;
        if (filtros.situacao && filtros.situacao !== 'TODAS' && ihq.status !== filtros.situacao) {
          continue;
        }
        if (filtros.somenteUrgentes && !caso.urgente) continue;

        const ocorrencia = ocorrenciaAtivaIhq(caso, ihq.codigoInternoIhq);
        const item: ItemFilaIhq = {
          codigoInternoIhq: ihq.codigoInternoIhq,
          casoNumero: caso.numeroInterno,
          tipoExameOrigem: caso.tipoExame,
          statusCaso: caso.status,
          status: ihq.status as ItemFilaIhq['status'],
          solicitacaoAghuCodigo: ihq.solicitacaoAghuCodigo,
          codigoSolicitacaoCaso: caso.solicitacao.codigoSolicitacao,
          nomePaciente: caso.solicitacao.nomePaciente,
          prontuario: caso.solicitacao.prontuario,
          procedimento: caso.procedimento,
          urgente: caso.urgente,
          recebidaEm: ihq.recebidaEm,
          quantidadeBlocos,
          possuiBlocos: quantidadeBlocos > 0,
          quantidadeRodadas: ihq.rodadas?.length ?? 0,
          anticorpos: [...(ihq.anticorpos ?? [])],
          laboratorioExterno: ihq.laboratorioExterno ?? null,
          iniciadaEm: ocorrencia?.iniciadaEm ?? null,
          responsavel: ocorrencia?.responsavelInicio ?? null,
        };

        if (termo) {
          const campos = [
            item.codigoInternoIhq,
            item.casoNumero,
            item.solicitacaoAghuCodigo,
            item.codigoSolicitacaoCaso,
            item.prontuario,
            item.nomePaciente,
            ...item.anticorpos,
          ];
          if (!campos.some((valor) => normalizarTexto(String(valor ?? '')).includes(termo))) {
            continue;
          }
        }
        itens.push(item);
      }
    }

    return copia(
      itens.sort(
        (a, b) =>
          Number(b.urgente) - Number(a.urgente) ||
          a.recebidaEm.localeCompare(b.recebidaEm) ||
          a.codigoInternoIhq.localeCompare(b.codigoInternoIhq),
      ),
    );
  },

  async registrarChegada(codigo: string, usuario: Responsavel): Promise<ResultadoChegadaIhq> {
    await latencia();
    const { caso, ihq } = resolverExame(codigo);
    if (STATUS_CASO_EXCLUIDOS.has(caso.status)) {
      throw new ServiceError(
        409,
        `O caso de origem ${caso.numeroInterno} está em status ${caso.status} e não permite registro de chegada na IHQ.`,
      );
    }
    if (STATUS_EXAME_ENCERRADOS.has(ihq.status)) {
      throw new ServiceError(
        409,
        `O exame ${ihq.codigoInternoIhq} está em status ${ihq.status} e não aceita registro de chegada.`,
      );
    }

    if (ihq.status !== 'SOLICITADA') {
      const ocorrencia = ocorrenciaAtivaIhq(caso, ihq.codigoInternoIhq) ?? null;
      return copia({
        registrada: false,
        exame: ihq,
        ocorrencia,
        assumidoPor: ocorrencia?.responsavelInicio ?? null,
        caso: montarCaso(caso),
      });
    }

    const agora = agoraIso();
    const statusAnterior = ihq.status;
    ihq.status = 'EM_EXECUCAO_INTERNA';

    let ocorrencia = ocorrenciaAtivaIhq(caso, ihq.codigoInternoIhq);
    const ocorrenciaAnterior = ocorrencia ? copia(ocorrencia) : null;
    if (!ocorrencia) {
      ocorrencia = {
        etapa: 'IHQ',
        sequencia: Math.max(0, ...caso.etapas.map((etapa) => etapa.sequencia)) + 1,
        status: 'EM_ANDAMENTO',
        codigoInternoIhq: ihq.codigoInternoIhq,
        iniciadaEm: agora,
        responsavelInicio: usuario,
      };
      caso.etapas.push(ocorrencia);
    } else if (ocorrencia.status === 'PENDENTE') {
      Object.assign(ocorrencia, {
        status: 'EM_ANDAMENTO',
        codigoInternoIhq: ihq.codigoInternoIhq,
        iniciadaEm: agora,
        responsavelInicio: usuario,
      });
    }

    registrarHistorico(
      caso,
      usuario,
      'IHQ',
      'ETAPA_RECEBIDA',
      `Chegada registrada na IHQ (${ihq.codigoInternoIhq})`,
      `Exame ${ihq.codigoInternoIhq} assumido na bancada por ${usuario.nome}.`,
    );
    registrarAuditoria(
      usuario,
      'IHQ_CHEGADA_REGISTRADA',
      `exame_ihq:${ihq.codigoInternoIhq}`,
      { status: statusAnterior, casoNumero: caso.numeroInterno, ocorrencia: ocorrenciaAnterior },
      { status: ihq.status, casoNumero: caso.numeroInterno, ocorrencia: copia(ocorrencia) },
    );

    return copia({
      registrada: true,
      exame: ihq,
      ocorrencia,
      assumidoPor: usuario,
      caso: montarCaso(caso),
    });
  },
};
