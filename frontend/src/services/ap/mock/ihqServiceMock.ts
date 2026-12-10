/**
 * Implementação mock da fila e chegada da Imuno-histoquímica, espelhando
 * `src/controllers/ihq_controller.py` para `VITE_AP_SERVICE_MODE=mock`.
 */
import { db } from '../../../mocks/ap/db';
import type {
  AnticorpoCatalogo,
  AnticorpoRodadaResumo,
  BancadaIhq,
  BlocoDisponivelIhq,
  CasoAp,
  CasoEtapa,
  ExameIhq,
  FiltrosFilaIhq,
  ItemFilaIhq,
  ItemMaterial,
  Responsavel,
  ResultadoChegadaIhq,
  ResultadoConclusaoIhq,
  ResultadoRodadaIhq,
  RodadaIhqResumo,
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

const CATALOGO_ANTICORPOS_MOCK: AnticorpoCatalogo[] = [
  'HER2',
  'PMS2',
  'MLH1',
  'MSH6',
  'MSH2',
  'P63',
  'Ki-67',
  'RE',
  'RP',
  'CD20',
  'CD3',
  'CD30',
  'CDX2',
  'CK7',
  'CK20',
  'TTF-1',
  'S100',
].map((nome, indice) => ({
  id: indice + 1,
  nome,
  sigla: nome,
  descricao: null,
  disponivelInternamentePadrao: true,
  ativo: true,
}));

let proximoIdRodadaMock = 100;
let proximoIdAnticorpoRodadaMock = 1000;

const RODADAS_ABERTAS = new Set<RodadaIhqResumo['status']>(['PLANEJADA', 'EM_EXECUCAO', 'AGUARDANDO_RESULTADO']);

function blocosAtivosDoCaso(caso: CasoAp): BlocoDisponivelIhq[] {
  return achatarMateriais(caso.materiais)
    .filter(
      (item) =>
        (item.tipoItem === 'BLOCO' || item.tipoItem === 'CELL_BLOCK') &&
        item.status !== 'DESCARTADO_CONFORME_REGRA',
    )
    .map((item) => ({
      codigo: item.codigo,
      casoNumero: caso.numeroInterno,
      codigoAmostra: null,
      tipoItem: item.tipoItem as 'BLOCO' | 'CELL_BLOCK',
      rotulo: item.rotulo.replace(/^BLOCO\s+/i, ''),
      origem: item.origem,
      status: item.status,
      descricao: item.descricao ?? null,
      criadoEm: item.criadoEm,
    }));
}

function sincronizarResumoAnticorpos(ihq: ExameIhq): void {
  const vistos = new Set<string>();
  const nomes: string[] = [];
  for (const rodada of ihq.rodadas ?? []) {
    if (rodada.status === 'CANCELADA') continue;
    for (const item of rodada.anticorpos) {
      if (item.status === 'CANCELADO') continue;
      if (!vistos.has(item.nome)) {
        vistos.add(item.nome);
        nomes.push(item.nome);
      }
    }
  }
  ihq.anticorpos = nomes;
}

function montarBancadaMock(caso: CasoAp, ihq: ExameIhq): BancadaIhq {
  const ocorrencia = ocorrenciaAtivaIhq(caso, ihq.codigoInternoIhq) ?? null;
  const editavel =
    !STATUS_EXAME_ENCERRADOS.has(ihq.status) &&
    !STATUS_CASO_EXCLUIDOS.has(caso.status) &&
    ihq.status !== 'SOLICITADA';
  return copia({
    exame: { ...ihq, rodadas: ihq.rodadas ?? [] },
    caso: {
      numeroInterno: caso.numeroInterno,
      tipoExame: caso.tipoExame,
      status: caso.status,
      etapaAtual: caso.etapaAtual,
      urgente: caso.urgente,
      procedimento: caso.procedimento,
      quantidade: caso.quantidade,
      dataEntradaSap: caso.dataEntradaSap,
      solicitacao: caso.solicitacao,
    },
    ocorrencia,
    editavel,
    blocosDisponiveis: blocosAtivosDoCaso(caso),
    catalogoAnticorpos: CATALOGO_ANTICORPOS_MOCK,
    rodadas: ihq.rodadas ?? [],
  });
}

function localizarExameExato(codigoBruto: string): { caso: CasoAp; ihq: ExameIhq } {
  const codigo = normalizarCodigo(codigoBruto);
  for (const caso of db.casos) {
    const ihq = caso.ihqs.find((item) => item.codigoInternoIhq === codigo);
    if (ihq) return { caso, ihq };
  }
  throw new ServiceError(404, `Exame IHQ ${codigo} não encontrado.`);
}

function exigirEditavelMock(caso: CasoAp, ihq: ExameIhq): void {
  if (STATUS_CASO_EXCLUIDOS.has(caso.status)) {
    throw new ServiceError(409, `O caso de origem ${caso.numeroInterno} não permite alterações.`);
  }
  if (STATUS_EXAME_ENCERRADOS.has(ihq.status)) {
    throw new ServiceError(409, `O exame ${ihq.codigoInternoIhq} está em status ${ihq.status} e é somente leitura.`);
  }
  if (ihq.status === 'SOLICITADA') {
    throw new ServiceError(409, `Registre a chegada do exame ${ihq.codigoInternoIhq} na bancada antes de operar rodadas.`);
  }
}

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

/** Dias desde o envio da rodada externa aberta (espelha `diasAguardandoExterno` do backend). */
function diasAguardandoExterno(ihq: ExameIhq): number | null {
  if (ihq.status !== 'AGUARDANDO_EXTERNO') return null;
  const rodada = [...(ihq.rodadas ?? [])]
    .reverse()
    .find((r) => r.viaExecucao === 'EXTERNA' && r.status === 'AGUARDANDO_RESULTADO');
  const envio = rodada?.enviadaEm ?? rodada?.iniciadaEm;
  if (!envio) return null;
  return Math.max(0, Math.floor((Date.now() - new Date(envio).getTime()) / 86_400_000));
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
          statusCasoOrigem: caso.status,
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
          quantidadeAnticorpos: ihq.anticorpos?.length ?? 0,
          laboratorioExterno: ihq.laboratorioExterno ?? null,
          diasAguardandoExterno: diasAguardandoExterno(ihq),
          retorno: null,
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

    if (ihq.status === 'SOLICITADA' && contarBlocosAtivos(caso) === 0) {
      throw new ServiceError(
        409,
        `O exame ${ihq.codigoInternoIhq} está aguardando blocos do HP: o caso ${caso.numeroInterno} ainda não possui bloco ativo. Registre a chegada após o Processamento.`,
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

  async obterBancada(codigoInternoIhq: string): Promise<BancadaIhq> {
    await latencia();
    const { caso, ihq } = localizarExameExato(codigoInternoIhq);
    return montarBancadaMock(caso, ihq);
  },

  async criarRodada(input, usuario): Promise<ResultadoRodadaIhq> {
    await latencia();
    const { caso, ihq } = localizarExameExato(input.codigoInternoIhq);
    exigirEditavelMock(caso, ihq);
    const blocosAtivos = new Set(blocosAtivosDoCaso(caso).map((b) => b.codigo));
    const blocos = [...new Set(input.blocosSelecionados.map(normalizarCodigo))];
    if (!blocos.length || blocos.some((b) => !blocosAtivos.has(b))) {
      throw new ServiceError(422, 'Selecione ao menos um bloco ativo válido do caso de origem.');
    }
    const anticorposSelecionados = [...new Set(input.anticorpoIds)]
      .map((id) => CATALOGO_ANTICORPOS_MOCK.find((a) => a.id === id && a.ativo))
      .filter((a): a is AnticorpoCatalogo => Boolean(a));
    if (!anticorposSelecionados.length || anticorposSelecionados.length !== new Set(input.anticorpoIds).size) {
      throw new ServiceError(422, 'Selecione apenas anticorpos ativos do catálogo.');
    }
    const rodadas = (ihq.rodadas ??= []);
    const abertas = rodadas.filter((r) => RODADAS_ABERTAS.has(r.status));
    if (abertas.length) {
      throw new ServiceError(
        422,
        `Conclua a rodada ${abertas.map((r) => r.numeroRodada).join(', ')} do exame ${ihq.codigoInternoIhq} antes de iniciar outra rodada.`,
      );
    }
    const agora = agoraIso();
    const rodadaId = ++proximoIdRodadaMock;
    const rodada: RodadaIhqResumo = {
      id: rodadaId,
      codigoInternoIhq: ihq.codigoInternoIhq,
      numeroRodada: Math.max(0, ...rodadas.map((r) => r.numeroRodada)) + 1,
      viaExecucao: 'INTERNA',
      laboratorioExternoId: null,
      laboratorioExternoNome: null,
      blocosSelecionados: blocos,
      status: 'EM_EXECUCAO',
      responsavel: usuario,
      iniciadaEm: agora,
      enviadaEm: null,
      recebidaEm: null,
      concluidaEm: null,
      observacao: input.observacao?.trim() || null,
      criadoEm: agora,
      atualizadoEm: agora,
      anticorpos: anticorposSelecionados.map((a): AnticorpoRodadaResumo => ({
        id: ++proximoIdAnticorpoRodadaMock,
        rodadaIhqId: rodadaId,
        anticorpoId: a.id,
        nome: a.nome,
        sigla: a.sigla,
        disponibilidadeVerificada: 'INTERNO',
        observacaoTecnica: null,
        status: 'SOLICITADO',
      })),
    };
    rodadas.push(rodada);
    sincronizarResumoAnticorpos(ihq);
    registrarHistorico(caso, usuario, 'IHQ', 'IHQ_RODADA_CRIADA', `Rodada ${rodada.numeroRodada} da IHQ ${ihq.codigoInternoIhq} iniciada`);
    registrarAuditoria(usuario, 'IHQ_RODADA_CRIADA', `rodada_ihq:${rodada.id}`, null, { rodada: copia(rodada) });
    return { rodada: copia(rodada), bancada: montarBancadaMock(caso, ihq) };
  },

  async atualizarRodada(input, usuario): Promise<ResultadoRodadaIhq> {
    await latencia();
    const { caso, ihq } = localizarExameExato(input.codigoInternoIhq);
    exigirEditavelMock(caso, ihq);
    const rodada = (ihq.rodadas ?? []).find((r) => r.id === input.rodadaId);
    if (!rodada) throw new ServiceError(404, 'Rodada não encontrada.');
    if (rodada.status !== 'EM_EXECUCAO') throw new ServiceError(409, 'Somente rodadas em execução podem ser editadas.');
    const anterior = copia(rodada);
    if (input.blocosSelecionados) rodada.blocosSelecionados = [...new Set(input.blocosSelecionados.map(normalizarCodigo))];
    if (input.observacao !== undefined) rodada.observacao = input.observacao?.trim() || null;
    if (input.anticorpos) {
      const remover = new Set(input.removerAnticorpoIds ?? []);
      const novos: AnticorpoRodadaResumo[] = [];
      for (const item of input.anticorpos) {
        if (remover.has(item.anticorpoId)) continue;
        const existente = rodada.anticorpos.find((a) => a.anticorpoId === item.anticorpoId);
        const cat = CATALOGO_ANTICORPOS_MOCK.find((a) => a.id === item.anticorpoId && a.ativo);
        if (!existente && !cat) throw new ServiceError(422, 'Anticorpo inválido.');
        novos.push({
          id: existente?.id ?? ++proximoIdAnticorpoRodadaMock,
          rodadaIhqId: rodada.id,
          anticorpoId: item.anticorpoId,
          nome: existente?.nome ?? cat!.nome,
          sigla: existente?.sigla ?? cat!.sigla,
          disponibilidadeVerificada: existente?.disponibilidadeVerificada ?? 'INTERNO',
          observacaoTecnica: item.observacaoTecnica?.trim() || null,
          status: item.status,
        });
      }
      if (!novos.length) throw new ServiceError(422, 'A rodada deve manter ao menos um anticorpo ativo.');
      rodada.anticorpos = novos;
    }
    rodada.atualizadoEm = agoraIso();
    sincronizarResumoAnticorpos(ihq);
    registrarAuditoria(usuario, 'IHQ_RODADA_ATUALIZADA', `rodada_ihq:${rodada.id}`, { rodada: anterior }, { rodada: copia(rodada) });
    return { rodada: copia(rodada), bancada: montarBancadaMock(caso, ihq) };
  },

  async concluirRodada(input, usuario): Promise<ResultadoRodadaIhq> {
    await latencia();
    const { caso, ihq } = localizarExameExato(input.codigoInternoIhq);
    exigirEditavelMock(caso, ihq);
    const rodada = (ihq.rodadas ?? []).find((r) => r.id === input.rodadaId);
    if (!rodada) throw new ServiceError(404, 'Rodada não encontrada.');
    if (rodada.status !== 'EM_EXECUCAO') throw new ServiceError(409, 'A rodada já foi encerrada.');
    if (rodada.anticorpos.some((a) => a.status === 'SOLICITADO' || a.status === 'PENDENTE')) {
      throw new ServiceError(422, 'Existem anticorpos pendentes na rodada.');
    }
    if (!rodada.anticorpos.some((a) => a.status === 'EXECUTADO')) {
      throw new ServiceError(422, 'A rodada exige ao menos um anticorpo EXECUTADO.');
    }
    const anterior = copia(rodada);
    const agora = agoraIso();
    rodada.status = 'CONCLUIDA';
    rodada.concluidaEm = agora;
    rodada.atualizadoEm = agora;
    if (input.observacao !== undefined) rodada.observacao = input.observacao?.trim() || null;
    sincronizarResumoAnticorpos(ihq);
    registrarHistorico(caso, usuario, 'IHQ', 'IHQ_RODADA_CONCLUIDA', `Rodada ${rodada.numeroRodada} da IHQ ${ihq.codigoInternoIhq} concluída`);
    registrarAuditoria(usuario, 'IHQ_RODADA_CONCLUIDA', `rodada_ihq:${rodada.id}`, { rodada: anterior }, { rodada: copia(rodada) });
    return { rodada: copia(rodada), bancada: montarBancadaMock(caso, ihq) };
  },

  async concluirExame(input, usuario): Promise<ResultadoConclusaoIhq> {
    await latencia();
    const { caso, ihq } = localizarExameExato(input.codigoInternoIhq);
    exigirEditavelMock(caso, ihq);
    const rodadas = ihq.rodadas ?? [];
    if (rodadas.some((r) => ['PLANEJADA', 'EM_EXECUCAO', 'AGUARDANDO_RESULTADO'].includes(r.status))) {
      throw new ServiceError(422, 'Conclua as rodadas em aberto antes de concluir tecnicamente a IHQ.');
    }
    if (!rodadas.some((r) => r.status === 'CONCLUIDA')) {
      throw new ServiceError(422, 'É necessário concluir ao menos uma rodada antes de encerrar tecnicamente a IHQ.');
    }
    const agora = agoraIso();
    const statusAnterior = ihq.status;
    ihq.status = 'RETORNADA_MICROSCOPIA';
    ihq.concluidaTecnicamenteEm = agora;
    ihq.observacaoTecnica = input.observacaoTecnica?.trim() || ihq.observacaoTecnica || null;
    const ocorrencia = ocorrenciaAtivaIhq(caso, ihq.codigoInternoIhq) ?? null;
    if (ocorrencia) {
      Object.assign(ocorrencia, { status: 'CONCLUIDA', concluidaEm: agora, responsavelFim: usuario });
    }
    registrarHistorico(caso, usuario, 'IHQ', 'IHQ_CONCLUIDA', `IHQ ${ihq.codigoInternoIhq} concluída tecnicamente`, ihq.observacaoTecnica ?? undefined);
    registrarAuditoria(usuario, 'IHQ_CONCLUIDA', `exame_ihq:${ihq.codigoInternoIhq}`, { status: statusAnterior }, { status: ihq.status });
    return { exame: copia(ihq), ocorrencia: copia(ocorrencia), bancada: montarBancadaMock(caso, ihq) };
  },
};
