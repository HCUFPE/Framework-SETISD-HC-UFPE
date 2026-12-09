/**
 * Implementação mock do Processamento técnico, com as mesmas regras de
 * `src/controllers/processamento_controller.py` (lâminas por cassete e conclusão).
 */
import { db } from '../../../mocks/ap/db';
import type { BancadaProcessamento, CasoAp, CasseteMacroscopia, ItemMaterial, LaminaProcessamento, Responsavel, SituacaoFilaMacroscopia } from '../../../types/ap';
import { ETAPAS, NOMES_COLORACOES_LAMINA } from '../../../constants/ap';
import { ServiceError, type ProcessamentoService } from '../types';
import {
  ROTULOS_ROTA,
  STATUS_BLOQUEADOS,
  STATUS_FORA_DA_FILA,
  amostrasDoCaso,
  casoExistente,
  cassetesAtivos,
  itemFila,
  localizarCaso,
  ocorrenciaAtiva,
  ultimoRegistroConcluido,
} from './macroscopiaServiceMock';
import { agoraIso, copia, latencia, montarCaso, registrarAuditoria, registrarHistorico } from './util';

const ETAPA = 'PROCESSAMENTO';
/** Citopatológico fica fora deste change (add-technical-processing). */
const TIPOS_EXAME = new Set(['HP']);

type LaminaMock = LaminaProcessamento & { removidoEm?: string };
/** Lâminas por número interno, inclusive as removidas (código e sequência nunca reaproveitados). */
const laminasPorCaso = new Map<string, LaminaMock[]>();

function laminasAtivas(numeroInterno: string, cassetes: CasseteMacroscopia[]): LaminaProcessamento[] {
  const posicao = new Map(cassetes.map((item, indice) => [item.codigo, indice]));
  return (laminasPorCaso.get(numeroInterno) ?? [])
    .filter((item) => !item.removidoEm)
    .map(({ removidoEm: _removido, ...item }) => copia(item))
    .sort((a, b) => (posicao.get(a.codigoCassete) ?? 999) - (posicao.get(b.codigoCassete) ?? 999) || a.sequencia - b.sequencia);
}

/** Reflete as lâminas ativas como filhas `LAMINA` dos cassetes na árvore do caso. */
function sincronizarArvore(caso: CasoAp): void {
  const laminas = laminasAtivas(caso.numeroInterno, cassetesAtivos(caso.numeroInterno));
  for (const cassete of caso.materiais.flatMap((raiz) => raiz.filhos).filter((item) => item.tipoItem === 'BLOCO')) {
    cassete.filhos = laminas.filter((item) => item.codigoCassete === cassete.codigo).map((item): ItemMaterial => ({
      codigo: item.codigo, tipoItem: 'LAMINA', rotulo: item.rotulo, coloracao: item.coloracao,
      origem: 'ROTINA', status: 'DISPONIVEL', criadoPor: item.criadoPor, criadoEm: item.criadoEm, filhos: [],
    }));
  }
}

function bancada(caso: CasoAp): BancadaProcessamento {
  const ocorrencia = ocorrenciaAtiva(caso, ETAPA);
  const macro = ultimoRegistroConcluido(caso.numeroInterno);
  const cassetes = cassetesAtivos(caso.numeroInterno);
  const concluidas = caso.etapas.filter((item) => item.etapa === ETAPA && item.status === 'CONCLUIDA');
  return {
    caso: copia({
      numeroInterno: caso.numeroInterno, tipoExame: caso.tipoExame, status: caso.status, etapaAtual: caso.etapaAtual,
      urgente: caso.urgente, procedimento: caso.procedimento, quantidade: caso.quantidade,
      dataEntradaSap: caso.dataEntradaSap, solicitacao: caso.solicitacao,
    }),
    amostras: amostrasDoCaso(caso),
    ocorrencia: ocorrencia ? { ...ocorrencia } : null,
    ultimaConclusao: concluidas.length ? { ...concluidas[concluidas.length - 1] } : null,
    editavel: ocorrencia?.status === 'EM_ANDAMENTO' && !STATUS_BLOQUEADOS[caso.status] && TIPOS_EXAME.has(caso.tipoExame),
    macroscopia: macro
      ? { tipoMaterial: macro.tipoMaterial, rotaProcessamento: macro.rotaProcessamento, sobraEmFixador: macro.sobraEmFixador,
          responsavel: macro.responsavel, registradoEm: macro.registradoEm }
      : null,
    cassetes,
    laminas: laminasAtivas(caso.numeroInterno, cassetes),
    catalogoColoracoes: Object.entries(NOMES_COLORACOES_LAMINA).map(([codigo, nome]) => ({ codigo, nome })),
  };
}

/** Mesmas guardas do backend: assumido, não concluído, não bloqueado e HP. */
function ocorrenciaEditavel(caso: CasoAp) {
  const numero = caso.numeroInterno;
  if (STATUS_BLOQUEADOS[caso.status]) throw new ServiceError(409, `O caso ${numero} está "${STATUS_BLOQUEADOS[caso.status]}" e não aceita registro no Processamento.`);
  const ocorrencia = ocorrenciaAtiva(caso, ETAPA);
  if (!ocorrencia) {
    if (caso.etapas.some((item) => item.etapa === ETAPA && item.status === 'CONCLUIDA')) {
      throw new ServiceError(409, `O processamento do caso ${numero} já foi concluído e não pode ser alterado.`);
    }
    throw new ServiceError(409, `O caso ${numero} não está no Processamento.`);
  }
  if (!TIPOS_EXAME.has(caso.tipoExame)) throw new ServiceError(409, `Exames ${caso.tipoExame} ainda não são atendidos no Processamento neste sistema.`);
  if (ocorrencia.status !== 'EM_ANDAMENTO') throw new ServiceError(409, `Assuma o caso ${numero} na bancada antes de registrar o processamento.`);
  return ocorrencia;
}

function novaLamina(caso: CasoAp, cassete: CasseteMacroscopia, coloracao: string, ocorrenciaId: number, usuario: Responsavel): LaminaMock {
  const todas = laminasPorCaso.get(caso.numeroInterno) ?? [];
  const sequencia = 1 + todas.filter((item) => item.codigoCassete === cassete.codigo).length;
  const lamina: LaminaMock = {
    codigo: `${caso.numeroInterno}-L${todas.length + 1}`, codigoCassete: cassete.codigo,
    rotulo: `${cassete.rotulo}.${sequencia}`, rotuloCassete: cassete.rotulo, sequencia, coloracao,
    ocorrenciaProcessamentoId: ocorrenciaId, criadoPor: usuario, criadoEm: agoraIso(),
  };
  laminasPorCaso.set(caso.numeroInterno, [...todas, lamina]);
  return lamina;
}

function resposta(caso: CasoAp, criadas?: number) {
  sincronizarArvore(caso);
  const laminas = laminasAtivas(caso.numeroInterno, cassetesAtivos(caso.numeroInterno));
  return criadas === undefined ? { laminas } : { laminas, criadas };
}

export const processamentoServiceMock: ProcessamentoService = {
  async listarFila(situacao: SituacaoFilaMacroscopia = 'TODAS') {
    await latencia();
    return db.casos
      .filter((caso) => !STATUS_FORA_DA_FILA.has(caso.status) && TIPOS_EXAME.has(caso.tipoExame))
      .flatMap((caso) => {
        const ocorrencia = ocorrenciaAtiva(caso, ETAPA);
        return ocorrencia ? [itemFila(caso, ocorrencia)] : [];
      })
      .filter((item) => situacao === 'TODAS' || item.situacao === situacao)
      .sort((a, b) => Number(b.urgente) - Number(a.urgente) || a.dataSolicitacao.localeCompare(b.dataSolicitacao) || a.numeroInterno.localeCompare(b.numeroInterno));
  },

  async registrarChegada(codigo, usuario) {
    await latencia();
    const caso = localizarCaso(codigo, ETAPA);
    const numero = caso.numeroInterno;
    if (STATUS_BLOQUEADOS[caso.status]) throw new ServiceError(409, `O caso ${numero} está "${STATUS_BLOQUEADOS[caso.status]}" e não pode ser assumido no Processamento.`);
    const ocorrencia = ocorrenciaAtiva(caso, ETAPA);
    if (!ocorrencia) {
      const etapaAtual = caso.etapaAtual ? ETAPAS[caso.etapaAtual] : 'nenhuma';
      throw new ServiceError(409, `O caso ${numero} não está no Processamento (etapa atual: ${etapaAtual}).`);
    }
    if (!TIPOS_EXAME.has(caso.tipoExame)) throw new ServiceError(409, `Exames ${caso.tipoExame} ainda não são atendidos no Processamento neste sistema.`);
    if (ocorrencia.status === 'EM_ANDAMENTO') {
      return { registrada: false, ocorrencia: { ...ocorrencia }, assumidoPor: ocorrencia.responsavelInicio ?? null, caso: montarCaso(caso) };
    }
    const anterior = { ...ocorrencia };
    Object.assign(ocorrencia, { status: 'EM_ANDAMENTO', iniciadaEm: agoraIso(), responsavelInicio: usuario });
    const statusAnterior = caso.status;
    caso.status = 'EM_PROCESSAMENTO';
    registrarHistorico(caso, usuario, 'Processamento', 'ETAPA_RECEBIDA', 'Recebido no Processamento', `Material assumido na bancada por ${usuario.nome}.`);
    registrarAuditoria(usuario, 'PROCESSAMENTO_CHEGADA', `caso_ap:${numero}`,
      { status: statusAnterior, ocorrencia: anterior }, { status: caso.status, ocorrencia: { ...ocorrencia } });
    return { registrada: true, ocorrencia: { ...ocorrencia }, assumidoPor: usuario, caso: montarCaso(caso) };
  },

  async obterBancada(numeroInterno) {
    await latencia();
    return bancada(casoExistente(numeroInterno));
  },

  async gerarLaminasSugeridas(numeroInterno, usuario) {
    await latencia();
    const caso = casoExistente(numeroInterno);
    const ocorrencia = ocorrenciaEditavel(caso);
    const cassetes = cassetesAtivos(caso.numeroInterno);
    const comLamina = new Set(laminasAtivas(caso.numeroInterno, cassetes).map((item) => item.codigoCassete));
    const criadas = cassetes
      .filter((cassete) => !comLamina.has(cassete.codigo))
      .flatMap((cassete) => ['HE', ...cassete.coloracoesEspeciais].map((coloracao) => novaLamina(caso, cassete, coloracao, ocorrencia.sequencia, usuario)));
    if (criadas.length) registrarAuditoria(usuario, 'PROCESSAMENTO_LAMINAS_SUGERIDAS', `caso_ap:${caso.numeroInterno}`, null, { laminas: criadas.length });
    return resposta(caso, criadas.length);
  },

  async criarLamina(input, usuario) {
    await latencia();
    const caso = casoExistente(input.numeroInterno);
    const ocorrencia = ocorrenciaEditavel(caso);
    const codigoCassete = input.codigoCassete.trim().toUpperCase();
    const cassete = cassetesAtivos(caso.numeroInterno).find((item) => item.codigo === codigoCassete);
    if (!cassete) throw new ServiceError(422, `O cassete ${codigoCassete} não pertence a este caso.`);
    const coloracao = input.coloracao.trim().toUpperCase();
    if (!NOMES_COLORACOES_LAMINA[coloracao]) throw new ServiceError(422, `A coloração ${input.coloracao} não está no catálogo.`);
    const criada = novaLamina(caso, cassete, coloracao, ocorrencia.sequencia, usuario);
    registrarAuditoria(usuario, 'PROCESSAMENTO_LAMINA_CRIADA', `item_material:${criada.codigo}`, null, { ...criada });
    return resposta(caso);
  },

  async removerLamina(numeroInterno, codigo, usuario) {
    await latencia();
    const caso = casoExistente(numeroInterno);
    const ocorrencia = ocorrenciaEditavel(caso);
    const lamina = (laminasPorCaso.get(caso.numeroInterno) ?? []).find((item) => item.codigo === codigo.trim().toUpperCase() && !item.removidoEm);
    if (!lamina) throw new ServiceError(404, `Lâmina ${codigo} não encontrada no caso ${caso.numeroInterno}.`);
    if (lamina.ocorrenciaProcessamentoId !== ocorrencia.sequencia) {
      throw new ServiceError(409, `A lâmina ${lamina.rotulo} é de um processamento já concluído e não pode ser removida.`);
    }
    lamina.removidoEm = agoraIso();
    registrarAuditoria(usuario, 'PROCESSAMENTO_LAMINA_REMOVIDA', `item_material:${lamina.codigo}`, { ...lamina, removidoEm: undefined }, { ...lamina });
    return resposta(caso);
  },

  async concluir(numeroInterno, usuario) {
    await latencia();
    const caso = casoExistente(numeroInterno);
    const ocorrencia = ocorrenciaEditavel(caso);
    const cassetes = cassetesAtivos(caso.numeroInterno);
    const laminas = laminasAtivas(caso.numeroInterno, cassetes);
    if (!cassetes.length) throw new ServiceError(422, 'O caso não tem cassetes registrados na Macroscopia; não há lâminas a gerar.');
    const pendencias = cassetes
      .filter((cassete) => !laminas.some((item) => item.codigoCassete === cassete.codigo))
      .map((cassete) => `Gere ao menos uma lâmina do cassete ${cassete.rotulo}.`);
    if (pendencias.length) throw new ServiceError(422, pendencias.join(' '));
    const agora = agoraIso();
    Object.assign(ocorrencia, { status: 'CONCLUIDA', concluidaEm: agora, responsavelFim: usuario });
    caso.etapas.push({ etapa: 'MICROSCOPIA', sequencia: Math.max(...caso.etapas.map((e) => e.sequencia)) + 1, status: 'PENDENTE' });
    Object.assign(caso, { status: 'EM_MICROSCOPIA', etapaAtual: 'MICROSCOPIA', etapaAtualDesde: agora });
    const rota = ultimoRegistroConcluido(caso.numeroInterno)?.rotaProcessamento;
    const nome = (codigo: string) => NOMES_COLORACOES_LAMINA[codigo] ?? codigo;
    caso.registros.push({
      etapa: 'PROCESSAMENTO', titulo: 'Processamento técnico', responsavel: usuario, registradoEm: agora,
      campos: [
        { rotulo: 'Rota de processamento', valor: rota ? ROTULOS_ROTA[rota] : 'Não informada' },
        { rotulo: 'Lâminas', valor: `${laminas.length} lâmina${laminas.length !== 1 ? 's' : ''} · ${cassetes.length} cassete${cassetes.length !== 1 ? 's' : ''}` },
        ...cassetes.map((cassete) => ({
          rotulo: `Cassete ${cassete.rotulo}`,
          valor: laminas.filter((item) => item.codigoCassete === cassete.codigo).map((item) => `${item.rotulo} (${nome(item.coloracao)})`).join(', '),
        })),
      ],
    });
    registrarHistorico(caso, usuario, 'Processamento', 'PROCESSAMENTO_CONCLUIDO', 'Processamento concluído',
      `${laminas.length} ${laminas.length === 1 ? 'lâmina' : 'lâminas'} de ${cassetes.length} ${cassetes.length === 1 ? 'cassete' : 'cassetes'}. Encaminhado para Microscopia.`);
    registrarAuditoria(usuario, 'PROCESSAMENTO_CONCLUIDO', `caso_ap:${caso.numeroInterno}`, null, { status: caso.status, etapaAtual: caso.etapaAtual });
    return bancada(caso);
  },
};
