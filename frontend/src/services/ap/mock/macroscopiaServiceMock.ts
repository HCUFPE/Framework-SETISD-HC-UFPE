/**
 * Implementação mock da bancada de Macroscopia, com as mesmas regras de
 * `src/controllers/macroscopia_controller.py` (inclusive a clivagem em cassetes).
 */
import { temLacunaPendente } from '../../../helpers/mascaras';
import { db, proximoId } from '../../../mocks/ap/db';
import type {
  AmostraMacroscopia,
  LaudoMacroscopicoVersao,
  CasseteMacroscopia,
  DescricaoAmostraMacroscopia,
  ItemMaterial,
  BancadaMacroscopia,
  CasoAp,
  CasoEtapa,
  ItemFilaMacroscopia,
  RegistroMacroscopia,
  RegistroMacroscopiaInput,
  Responsavel,
  SituacaoFilaMacroscopia,
} from '../../../types/ap';
import {
  JUSTIFICATIVAS_SEM_CASSETE,
  resumoClivagemAmostra,
  rotuloAmostra,
  textoConsolidado,
  totaisClivagem,
} from '../../../helpers/laudoMacroscopia';
import { CATALOGO_COLORACOES, ETAPAS, MOTIVOS_NC_BANCADA, NOMES_COLORACOES, TIPOS_NAO_CONFORMIDADE } from '../../../constants/ap';
import { ServiceError, type MacroscopiaService } from '../types';
import { agoraIso, casoInterno, copia, latencia, montarCaso, normalizarCodigo, registrarAuditoria, registrarHistorico } from './util';

export const STATUS_FORA_DA_FILA = new Set(['DEVOLVIDO', 'CANCELADO']);
export const STATUS_BLOQUEADOS: Record<string, string> = {
  DEVOLVIDO: 'Devolvido',
  CANCELADO: 'Cancelado',
  LAUDO_CONCLUIDO: 'Laudo concluído',
  EM_ARQUIVAMENTO: 'Em arquivamento',
  ARQUIVADO: 'Arquivado',
};

/** Ocorrência ativa mais recente da etapa (Macroscopia por padrão). */
export function ocorrenciaAtiva(caso: CasoAp, etapa: CasoEtapa['etapa'] = 'MACROSCOPIA'): CasoEtapa | undefined {
  return [...caso.etapas]
    .reverse()
    .find((item) => item.etapa === etapa && (item.status === 'PENDENTE' || item.status === 'EM_ANDAMENTO'));
}

export function itemFila(caso: CasoAp, ocorrencia: CasoEtapa): ItemFilaMacroscopia {
  const amostras = caso.solicitacao.amostras ?? [];
  return {
    numeroInterno: caso.numeroInterno,
    tipoExame: caso.tipoExame,
    status: caso.status,
    codigoSolicitacao: caso.solicitacao.codigoSolicitacao,
    nomePaciente: caso.solicitacao.nomePaciente,
    prontuario: caso.solicitacao.prontuario,
    procedimento: caso.procedimento,
    materiais: amostras.map((amostra) => amostra.descricaoMaterial).filter((descricao): descricao is string => !!descricao),
    quantidadeAmostras: caso.quantidade || amostras.length,
    urgente: caso.urgente,
    dataSolicitacao: caso.solicitacao.dataSolicitacao,
    dataEntradaSap: caso.dataEntradaSap,
    naEtapaDesde: caso.etapaAtualDesde || caso.dataEntradaSap,
    situacao: ocorrencia.status as ItemFilaMacroscopia['situacao'],
    iniciadaEm: ocorrencia.iniciadaEm ?? null,
    responsavel: ocorrencia.responsavelInicio ?? null,
  };
}

/** Número interno, código de item (`-F2`, `-C1`, `-L3`) ou etiqueta AGHU (código da solicitação). */
export function localizarCaso(codigo: string, etapa: CasoEtapa['etapa'] = 'MACROSCOPIA'): CasoAp {
  const leitura = normalizarCodigo(codigo);
  const direto = casoInterno(leitura) ?? casoInterno(leitura.replace(/-[FCL]\d+$/, ''));
  if (direto) return direto;
  const solicitacao = leitura.split(':')[0].replace(/-\d+$/, '');
  const candidatos = [solicitacao, /^\d{9,10}$/.test(solicitacao) ? solicitacao.slice(0, -3).replace(/^0+/, '') : ''];
  const casos = db.casos.filter((caso) => candidatos.includes(caso.solicitacao.codigoSolicitacao));
  const caso = casos.find((item) => item.etapaAtual === etapa) ?? casos[0];
  if (!caso) throw new ServiceError(404, `Nenhum caso recebido encontrado para o código ${leitura}.`);
  return caso;
}

/** Registros por número interno (o do fim da lista é o mais recente). */
const registros = new Map<string, RegistroMacroscopia[]>();
let proximoRegistroId = 1;
export const ROTULOS_ROTA = { HISTOTECNICO: 'Histotécnico', MANUAL: 'Manual' } as const;

/** Mesma regra do backend: amostras-raiz da árvore, com número e descrição do AGHU. */
export function amostrasDoCaso(caso: CasoAp): AmostraMacroscopia[] {
  const aghu = caso.solicitacao.amostras ?? [];
  const raizes = caso.materiais.filter((item) => (item.tipoItem ?? 'AMOSTRA') === 'AMOSTRA');
  const itens: Pick<ItemMaterial, 'codigo' | 'numeroAmostraAghu' | 'descricao'>[] = raizes.length
    ? raizes
    : aghu.map((_, indice) => ({ codigo: indice === 0 ? caso.numeroInterno : `${caso.numeroInterno}-F${indice + 1}` }));
  return itens.map((item, indice) => {
    const numero = String(item.numeroAmostraAghu ?? aghu[indice]?.numeroAmostra ?? indice + 1);
    const amostra = aghu.find((a) => String(a.numeroAmostra) === numero) ?? aghu[indice];
    return {
      codigoAmostra: item.codigo,
      numeroAmostra: numero,
      descricaoMaterial: amostra?.descricaoMaterial ?? item.descricao ?? '',
    };
  });
}

// --- Clivagem (espelha src/helpers/clivagem_helper.py) ------------------------------------

const ROTULO_CASSETE = /^([A-Z]{1,2})([1-9][0-9]?)?$/;

type CasseteMock = CasseteMacroscopia & { removidoEm?: string };
/** Cassetes por número interno, inclusive os removidos logicamente (o código nunca é reaproveitado). */
const cassetesPorCaso = new Map<string, CasseteMock[]>();

const base = (rotulo: string): string => ROTULO_CASSETE.exec(rotulo)?.[1] ?? rotulo;
const indiceLetra = (letras: string): number => [...letras].reduce((total, letra) => total * 26 + letra.charCodeAt(0) - 64, 0) - 1;
function letraDoIndice(indice: number): string {
  let letras = '';
  for (let n = indice + 1; n > 0; n = Math.floor((n - 1) / 26)) letras = String.fromCharCode(65 + ((n - 1) % 26)) + letras;
  return letras;
}
const ordemRotulo = (rotulo: string): number => {
  const partes = ROTULO_CASSETE.exec(rotulo);
  return partes ? indiceLetra(partes[1]) * 100 + Number(partes[2] ?? 0) : Number.MAX_SAFE_INTEGER;
};

export function cassetesAtivos(numeroInterno: string): CasseteMacroscopia[] {
  return (cassetesPorCaso.get(numeroInterno) ?? [])
    .filter((item) => !item.removidoEm)
    .map(({ removidoEm: _removido, ...item }) => copia(item))
    .sort((a, b) => ordemRotulo(a.rotulo) - ordemRotulo(b.rotulo));
}

function proximoRotulo(cassetes: CasseteMacroscopia[]): string {
  const usados = cassetes.map((item) => indiceLetra(base(item.rotulo)));
  return letraDoIndice(usados.length ? Math.max(...usados) + 1 : 0);
}

/** Reflete os cassetes ativos como filhos `BLOCO` das amostras na árvore do caso. */
function sincronizarArvore(caso: CasoAp): void {
  const ativos = cassetesAtivos(caso.numeroInterno);
  for (const raiz of caso.materiais) {
    raiz.filhos = [
      ...raiz.filhos.filter((filho) => filho.tipoItem !== 'BLOCO'),
      ...ativos.filter((item) => item.codigoAmostra === raiz.codigo).map((item): ItemMaterial => ({
        codigo: item.codigo, tipoItem: 'BLOCO', rotulo: item.rotulo, descricao: item.descricao ?? undefined,
        quantidadeFragmentos: item.quantidadeFragmentos, fragmentosVarios: item.fragmentosVarios,
        coloracoesEspeciais: item.coloracoesEspeciais, origem: 'ROTINA', status: 'DISPONIVEL',
        criadoPor: item.criadoPor, criadoEm: item.criadoEm, filhos: [],
      })),
    ];
  }
}

function camposCassete(input: { quantidadeFragmentos?: number | null; fragmentosVarios?: boolean; descricao?: string | null; coloracoesEspeciais?: string[] }) {
  const quantidade = input.quantidadeFragmentos ?? null;
  const varios = !!input.fragmentosVarios;
  if (quantidade && varios) throw new ServiceError(422, 'Informe a quantidade de fragmentos (1 a 10) ou “Vários”, não os dois.');
  if (quantidade !== null && (quantidade < 1 || quantidade > 10)) throw new ServiceError(400, "Erro de validação no campo 'quantidadeFragmentos'.");
  const coloracoes: string[] = [];
  for (const bruto of input.coloracoesEspeciais ?? []) {
    const codigo = bruto.trim().toUpperCase();
    if (codigo === 'HE') throw new ServiceError(422, 'A H&E é feita em todo cassete e não precisa ser marcada.');
    if (!NOMES_COLORACOES[codigo]) throw new ServiceError(422, `A coloração ${bruto} não está no catálogo.`);
    if (!coloracoes.includes(codigo)) coloracoes.push(codigo);
  }
  return { quantidadeFragmentos: varios ? null : quantidade, fragmentosVarios: varios, descricao: input.descricao?.trim() || null, coloracoesEspeciais: coloracoes };
}

function validarRotulo(bruto: string, codigoAmostra: string, cassetes: CasseteMacroscopia[], codigoAtual?: string): string {
  const rotulo = bruto.replace(/\s+/g, '').toUpperCase();
  if (!ROTULO_CASSETE.test(rotulo)) throw new ServiceError(422, 'Rótulo de cassete inválido: use a letra (A, B…) e, para subdividir, um número (B1, B2…).');
  const outros = cassetes.filter((item) => item.codigo !== codigoAtual);
  if (outros.some((item) => item.rotulo === rotulo)) throw new ServiceError(422, `O rótulo ${rotulo} já existe neste caso.`);
  const letra = base(rotulo);
  const mesmaLetra = outros.filter((item) => base(item.rotulo) === letra);
  if (mesmaLetra.some((item) => item.codigoAmostra !== codigoAmostra)) throw new ServiceError(422, `A letra ${letra} já está em cassete de outra amostra.`);
  if (rotulo === letra && mesmaLetra.length) throw new ServiceError(422, `O cassete ${letra} está subdividido; use ${letra}1, ${letra}2…`);
  if (rotulo !== letra && mesmaLetra.some((item) => item.rotulo === letra)) throw new ServiceError(422, `Renomeie o cassete ${letra} para ${letra}1 antes de criar outra subdivisão.`);
  return rotulo;
}

/** Clivagem só muda com a Macroscopia em andamento (mesmas guardas do registro). */
function clivagemEditavel(numeroInterno: string): { caso: CasoAp; ocorrencia: CasoEtapa } {
  const caso = casoExistente(numeroInterno);
  if (STATUS_BLOQUEADOS[caso.status]) throw new ServiceError(409, `O caso ${caso.numeroInterno} está "${STATUS_BLOQUEADOS[caso.status]}" e não aceita registro de macroscopia.`);
  const ocorrencia = ocorrenciaAtiva(caso);
  if (!ocorrencia) throw new ServiceError(409, `A macroscopia do caso ${caso.numeroInterno} já foi concluída e não pode ser alterada.`);
  if (ocorrencia.status !== 'EM_ANDAMENTO') throw new ServiceError(409, `Assuma o caso ${caso.numeroInterno} na bancada antes de registrar a macroscopia.`);
  return { caso, ocorrencia };
}

function cassetedaOcorrencia(caso: CasoAp, codigo: string, ocorrencia: CasoEtapa): CasseteMock {
  const cassete = (cassetesPorCaso.get(caso.numeroInterno) ?? []).find((item) => item.codigo === codigo.trim().toUpperCase() && !item.removidoEm);
  if (!cassete) throw new ServiceError(404, `Cassete ${codigo} não encontrado no caso ${caso.numeroInterno}.`);
  if (cassete.ocorrenciaMacroscopiaId !== ocorrencia.sequencia) {
    throw new ServiceError(409, `O cassete ${cassete.rotulo} é de uma macroscopia já concluída e não pode ser alterado.`);
  }
  return cassete;
}

function novoCassete(caso: CasoAp, codigoAmostra: string, rotulo: string, campos: ReturnType<typeof camposCassete>, ocorrencia: CasoEtapa, usuario: Responsavel): CasseteMock {
  const lista = cassetesPorCaso.get(caso.numeroInterno) ?? [];
  const cassete: CasseteMock = {
    codigo: `${caso.numeroInterno}-C${lista.length + 1}`, codigoAmostra, rotulo, ...campos,
    ocorrenciaMacroscopiaId: ocorrencia.sequencia, criadoPor: usuario, criadoEm: agoraIso(),
  };
  cassetesPorCaso.set(caso.numeroInterno, [...lista, cassete]);
  return cassete;
}

export function casoExistente(numeroInterno: string): CasoAp {
  const caso = casoInterno(numeroInterno);
  if (!caso) throw new ServiceError(404, `Caso ${normalizarCodigo(numeroInterno)} não encontrado.`);
  return caso;
}

function bancada(caso: CasoAp): BancadaMacroscopia {
  const ocorrencia = ocorrenciaAtiva(caso) ?? null;
  const lista = registros.get(caso.numeroInterno) ?? [];
  const ultimo = lista[lista.length - 1] ?? null;
  const registro = ocorrencia ? (ultimo?.situacao === 'RASCUNHO' ? ultimo : null) : (ultimo?.situacao === 'CONCLUIDO' ? ultimo : null);
  return {
    caso: copia({
      numeroInterno: caso.numeroInterno, tipoExame: caso.tipoExame, status: caso.status, etapaAtual: caso.etapaAtual,
      urgente: caso.urgente, procedimento: caso.procedimento, quantidade: caso.quantidade,
      dataEntradaSap: caso.dataEntradaSap, solicitacao: caso.solicitacao,
    }),
    amostras: amostrasDoCaso(caso),
    ocorrencia: ocorrencia ? { ...ocorrencia } : null,
    registro: registro ? copia(registro) : null,
    editavel: ocorrencia?.status === 'EM_ANDAMENTO' && !STATUS_BLOQUEADOS[caso.status] && (!registro || registro.situacao === 'RASCUNHO'),
    cassetes: cassetesAtivos(caso.numeroInterno),
    laudos: copia(caso.laudoMacroscopico ?? []),
    catalogoColoracoes: CATALOGO_COLORACOES.map((item) => ({ ...item })),
    justificativasSemCassete: Object.entries(JUSTIFICATIVAS_SEM_CASSETE).map(([codigo, rotulo]) => ({
      codigo: codigo as keyof typeof JUSTIFICATIVAS_SEM_CASSETE,
      rotulo: rotulo[0].toUpperCase() + rotulo.slice(1),
    })),
  };
}

/** Mesmas guardas e controle de versão do backend; devolve o registro gravado. */
function gravar(
  input: RegistroMacroscopiaInput,
  usuario: Responsavel,
  conclusao?: string,
  descricoesConcluidas?: DescricaoAmostraMacroscopia[],
): { caso: CasoAp; registro: RegistroMacroscopia } {
  const caso = casoExistente(input.numeroInterno);
  if (STATUS_BLOQUEADOS[caso.status]) throw new ServiceError(409, `O caso ${caso.numeroInterno} está "${STATUS_BLOQUEADOS[caso.status]}" e não aceita registro de macroscopia.`);
  const ocorrencia = ocorrenciaAtiva(caso);
  if (!ocorrencia) throw new ServiceError(409, `A macroscopia do caso ${caso.numeroInterno} já foi concluída e não pode ser alterada.`);
  if (ocorrencia.status !== 'EM_ANDAMENTO') throw new ServiceError(409, `Assuma o caso ${caso.numeroInterno} na bancada antes de registrar a macroscopia.`);
  const amostras = amostrasDoCaso(caso);
  const entradas = new Map(input.descricoesAmostras.map((item) => [item.codigoAmostra, item]));
  const descricoesAmostras = descricoesConcluidas ?? amostras.map((amostra) => ({
    ...amostra,
    texto: entradas.get(amostra.codigoAmostra)?.texto ?? '',
    justificativaSemCassete: entradas.get(amostra.codigoAmostra)?.justificativaSemCassete ?? null,
    mascaraTextoId: entradas.get(amostra.codigoAmostra)?.mascaraTextoId ?? null,
  }));
  const lista = registros.get(caso.numeroInterno) ?? [];
  const atual = lista[lista.length - 1]?.situacao === 'RASCUNHO' ? lista[lista.length - 1] : undefined;
  if ((atual?.versao ?? 0) !== input.versao) {
    throw new ServiceError(409, `O registro foi alterado por ${atual?.responsavel.nome ?? 'outro usuário'} (versão ${atual?.versao ?? 0}). Recarregue para ver as alterações antes de salvar.`);
  }
  const agora = agoraIso();
  const registro: RegistroMacroscopia = {
    id: atual?.id ?? proximoRegistroId++, casoNumero: caso.numeroInterno, casoEtapaId: ocorrencia.sequencia,
    situacao: conclusao === undefined ? 'RASCUNHO' : 'CONCLUIDO', versao: input.versao + 1,
    tipoMaterial: input.tipoMaterial?.trim() || null, descricoesAmostras,
    descricaoMacroscopica: conclusao ?? null, sobraEmFixador: input.sobraEmFixador, pesoGramas: input.pesoGramas,
    medidas: input.medidas?.trim() || null, rotaProcessamento: input.rotaProcessamento, responsavel: usuario,
    criadoEm: atual?.criadoEm ?? agora, atualizadoEm: agora, registradoEm: conclusao === undefined ? null : agora,
  };
  registros.set(caso.numeroInterno, atual ? [...lista.slice(0, -1), registro] : [...lista, registro]);
  return { caso, registro };
}

export const macroscopiaServiceMock: MacroscopiaService = {
  async listarFila(situacao: SituacaoFilaMacroscopia = 'TODAS') {
    await latencia();
    return db.casos
      .filter((caso) => !STATUS_FORA_DA_FILA.has(caso.status))
      .flatMap((caso) => {
        const ocorrencia = ocorrenciaAtiva(caso);
        return ocorrencia ? [itemFila(caso, ocorrencia)] : [];
      })
      .filter((item) => situacao === 'TODAS' || item.situacao === situacao)
      .sort(
        (a, b) =>
          Number(b.urgente) - Number(a.urgente) ||
          a.dataSolicitacao.localeCompare(b.dataSolicitacao) ||
          a.numeroInterno.localeCompare(b.numeroInterno),
      );
  },

  async registrarChegada(codigo: string, usuario: Responsavel) {
    await latencia();
    const caso = localizarCaso(codigo);
    if (STATUS_BLOQUEADOS[caso.status]) {
      throw new ServiceError(409, `O caso ${caso.numeroInterno} está "${STATUS_BLOQUEADOS[caso.status]}" e não pode ser assumido na Macroscopia.`);
    }
    const ocorrencia = ocorrenciaAtiva(caso);
    if (!ocorrencia) {
      const etapaAtual = caso.etapaAtual ? ETAPAS[caso.etapaAtual] : 'nenhuma';
      throw new ServiceError(409, `O caso ${caso.numeroInterno} não está na Macroscopia (etapa atual: ${etapaAtual}).`);
    }
    if (ocorrencia.status === 'EM_ANDAMENTO') {
      return { registrada: false, ocorrencia: { ...ocorrencia }, assumidoPor: ocorrencia.responsavelInicio ?? null, caso: montarCaso(caso) };
    }
    const anterior = { ...ocorrencia };
    Object.assign(ocorrencia, { status: 'EM_ANDAMENTO', iniciadaEm: agoraIso(), responsavelInicio: usuario });
    const statusAnterior = caso.status;
    caso.status = 'EM_MACROSCOPIA';
    registrarHistorico(caso, usuario, 'Macroscopia', 'ETAPA_RECEBIDA', 'Recebido na Macroscopia', `Material assumido na bancada por ${usuario.nome}.`);
    registrarAuditoria(usuario, 'MACROSCOPIA_CHEGADA', `caso_ap:${caso.numeroInterno}`,
      { status: statusAnterior, ocorrencia: anterior }, { status: caso.status, ocorrencia: { ...ocorrencia } });
    return { registrada: true, ocorrencia: { ...ocorrencia }, assumidoPor: usuario, caso: montarCaso(caso) };
  },

  async obterBancada(numeroInterno: string) {
    await latencia();
    return bancada(casoExistente(numeroInterno));
  },

  async salvarRascunho(input, usuario) {
    await latencia();
    const { caso, registro } = gravar(input, usuario);
    registrarAuditoria(usuario, 'MACROSCOPIA_RASCUNHO', `caso_ap:${caso.numeroInterno}`, null, { versao: registro.versao });
    return copia(registro);
  },

  async concluir(input, usuario) {
    await latencia();
    const caso = casoExistente(input.numeroInterno);
    const amostras = amostrasDoCaso(caso);
    const entradas = new Map(input.descricoesAmostras.map((item) => [item.codigoAmostra, item]));
    const sequencia = ocorrenciaAtiva(caso)?.sequencia;
    const cassetes = cassetesAtivos(caso.numeroInterno).filter((item) => item.ocorrenciaMacroscopiaId === sequencia);
    const descricoes: DescricaoAmostraMacroscopia[] = amostras.map((amostra) => {
      const daAmostra = cassetes.filter((item) => item.codigoAmostra === amostra.codigoAmostra).map(
        ({ codigo, rotulo, quantidadeFragmentos, fragmentosVarios, descricao, coloracoesEspeciais }) =>
          ({ codigo, rotulo, quantidadeFragmentos, fragmentosVarios, descricao, coloracoesEspeciais }),
      );
      return {
        ...amostra,
        texto: entradas.get(amostra.codigoAmostra)?.texto.trim() ?? '',
        justificativaSemCassete: daAmostra.length ? null : entradas.get(amostra.codigoAmostra)?.justificativaSemCassete ?? null,
        mascaraTextoId: entradas.get(amostra.codigoAmostra)?.mascaraTextoId ?? null,
        cassetes: daAmostra,
      };
    });
    const pendencias = [
      ...(input.tipoMaterial?.trim() ? [] : ['Informe o tipo de material.']),
      ...descricoes.filter((item) => !item.texto).map((item) => `Descreva a a${rotuloAmostra(item).slice(1)}.`),
      ...descricoes.filter((item) => temLacunaPendente(item.texto)).map((item) => `Preencha as lacunas da máscara na a${rotuloAmostra(item).slice(1)}.`),
      ...(input.sobraEmFixador === null ? ['Informe se há sobra em fixador.'] : []),
      ...(input.rotaProcessamento ? [] : ['Informe a rota de processamento.']),
      ...descricoes.flatMap((item) => [
        ...(!item.cassetes?.length && !item.justificativaSemCassete ? [`Registre ao menos um cassete da a${rotuloAmostra(item).slice(1)} ou justifique a ausência.`] : []),
        ...(item.cassetes ?? []).filter((c) => !c.fragmentosVarios && !c.quantidadeFragmentos).map((c) => `Informe os fragmentos do cassete ${c.rotulo}.`),
      ]),
    ];
    if (pendencias.length) throw new ServiceError(422, pendencias.join(' '));
    const clivagem = (item: DescricaoAmostraMacroscopia) => resumoClivagemAmostra(item.cassetes ?? [], item.justificativaSemCassete, NOMES_COLORACOES);
    const laudo = input.textoLaudo.trim() || textoConsolidado(caso.numeroInterno, descricoes.map((item) => ({ ...item, clivagem: clivagem(item) })));
    const { registro } = gravar(input, usuario, laudo, descricoes);
    const ocorrencia = ocorrenciaAtiva(caso)!;
    const agora = agoraIso();
    registrarVersaoLaudo(caso, {
      registroMacroscopiaId: registro.id, texto: laudo, autor: usuario, registradoEm: agora,
      motivoCorrecao: laudoVigente(caso) ? 'Nova macroscopia após revisão da peça' : null,
    });
    Object.assign(ocorrencia, { status: 'CONCLUIDA', concluidaEm: agora, responsavelFim: usuario });
    caso.etapas.push({ etapa: 'PROCESSAMENTO', sequencia: Math.max(...caso.etapas.map((e) => e.sequencia)) + 1, status: 'PENDENTE' });
    Object.assign(caso, { status: 'EM_PROCESSAMENTO', etapaAtual: 'PROCESSAMENTO', etapaAtualDesde: agora });
    caso.registros.push({
      etapa: 'MACROSCOPIA', titulo: 'Descrição macroscópica', texto: laudo, responsavel: usuario, registradoEm: agora,
      campos: [
        { rotulo: 'Tipo de material', valor: registro.tipoMaterial ?? '' },
        { rotulo: 'Sobra em fixador', valor: registro.sobraEmFixador ? 'Sim' : 'Não' },
        { rotulo: 'Rota de processamento', valor: registro.rotaProcessamento ? ROTULOS_ROTA[registro.rotaProcessamento] : '' },
        ...(cassetes.length ? [{ rotulo: 'Clivagem', valor: totaisClivagem(cassetes) }] : []),
        ...registro.descricoesAmostras.flatMap((item) => [
          { rotulo: rotuloAmostra(item), valor: item.texto },
          ...(clivagem(item) ? [{ rotulo: `Clivagem da amostra ${item.numeroAmostra}`, valor: clivagem(item)! }] : []),
        ]),
      ],
    });
    registrarHistorico(caso, usuario, 'Macroscopia', 'MACROSCOPIA_CONCLUIDA', 'Macroscopia concluída',
      `Laudo da macroscopia registrado (${amostras.length} ${amostras.length === 1 ? 'amostra' : 'amostras'}, ${cassetes.length} ${cassetes.length === 1 ? 'cassete' : 'cassetes'}). Encaminhado para ${ETAPAS.PROCESSAMENTO}.`);
    registrarAuditoria(usuario, 'MACROSCOPIA_CONCLUIDA', `caso_ap:${caso.numeroInterno}`, null, { versao: registro.versao });
    return bancada(caso);
  },

  async criarCassete(input, usuario) {
    await latencia();
    const { caso, ocorrencia } = clivagemEditavel(input.numeroInterno);
    const codigoAmostra = input.codigoAmostra.trim().toUpperCase();
    const amostra = amostrasDoCaso(caso).find((item) => item.codigoAmostra === codigoAmostra);
    if (!amostra) throw new ServiceError(422, `A amostra ${codigoAmostra} não pertence a este caso.`);
    const ativos = cassetesAtivos(caso.numeroInterno);
    const rotulo = validarRotulo(input.rotulo || proximoRotulo(ativos), codigoAmostra, ativos);
    const campos = camposCassete(input);
    if (campos.descricao === null && !ativos.some((item) => item.codigoAmostra === codigoAmostra)) campos.descricao = amostra.descricaoMaterial || null;
    const criado = novoCassete(caso, codigoAmostra, rotulo, campos, ocorrencia, usuario);
    sincronizarArvore(caso);
    registrarAuditoria(usuario, 'MACROSCOPIA_CASSETE_CRIADO', `item_material:${criado.codigo}`, null, { ...criado });
    return { cassetes: cassetesAtivos(caso.numeroInterno) };
  },

  async alterarCassete(input, usuario) {
    await latencia();
    const { caso, ocorrencia } = clivagemEditavel(input.numeroInterno);
    const cassete = cassetedaOcorrencia(caso, input.codigo, ocorrencia);
    const anterior = { ...cassete };
    const rotulo = validarRotulo(input.rotulo, cassete.codigoAmostra, cassetesAtivos(caso.numeroInterno), cassete.codigo);
    Object.assign(cassete, { rotulo, ...camposCassete(input) });
    sincronizarArvore(caso);
    registrarAuditoria(usuario, 'MACROSCOPIA_CASSETE_ALTERADO', `item_material:${cassete.codigo}`, anterior, { ...cassete });
    return { cassetes: cassetesAtivos(caso.numeroInterno) };
  },

  async removerCassete(numeroInterno, codigo, usuario) {
    await latencia();
    const { caso, ocorrencia } = clivagemEditavel(numeroInterno);
    const cassete = cassetedaOcorrencia(caso, codigo, ocorrencia);
    const anterior = { ...cassete };
    cassete.removidoEm = agoraIso();
    sincronizarArvore(caso);
    registrarAuditoria(usuario, 'MACROSCOPIA_CASSETE_REMOVIDO', `item_material:${cassete.codigo}`, anterior, { ...cassete });
    return { cassetes: cassetesAtivos(caso.numeroInterno) };
  },

  async registrarNaoConformidade(input, usuario) {
    await latencia();
    const caso = casoExistente(input.numeroInterno);
    const numero = caso.numeroInterno;
    if (STATUS_BLOQUEADOS[caso.status]) throw new ServiceError(409, `O caso ${numero} está "${STATUS_BLOQUEADOS[caso.status]}" e não aceita não conformidade.`);
    const ocorrencia = ocorrenciaAtiva(caso);
    if (!ocorrencia) throw new ServiceError(409, `O caso ${numero} não está na Macroscopia.`);
    if (!MOTIVOS_NC_BANCADA.includes(input.tipo)) throw new ServiceError(422, 'Motivo de não conformidade não disponível na bancada.');
    const texto = input.descricao?.trim() ?? '';
    if (input.tipo === 'OUTROS' && !texto) throw new ServiceError(422, 'Descreva a não conformidade no motivo “Outros”.');
    const descricao = texto || TIPOS_NAO_CONFORMIDADE[input.tipo];
    const cancelar = input.macroSalvaNoAghu;
    if (!cancelar && laudoVigente(caso)) {
      throw new ServiceError(422, 'A macroscopia deste caso já foi concluída antes: a não conformidade só pode cancelar o exame.');
    }
    const agora = agoraIso();
    Object.assign(ocorrencia, {
      status: 'DISPENSADA', concluidaEm: agora, responsavelFim: usuario,
      observacao: `${cancelar ? 'EXAME_CANCELADO' : 'DEVOLVIDA_RECEPCAO'}: ${TIPOS_NAO_CONFORMIDADE[input.tipo]} — ${descricao}`,
    });
    const naoConformidade = {
      id: proximoId('naoConformidade'), casoNumero: numero, solicitacaoCodigo: caso.solicitacao.codigoSolicitacao,
      tipo: input.tipo, descricao, observacao: input.observacao?.trim() || undefined, setor: 'Macroscopia', etapa: 'Macroscopia',
      etapaCodigo: 'MACROSCOPIA' as const, unidadeOrigem: caso.solicitacao.unidade, registradoPor: usuario, registradoEm: agora,
      status: cancelar ? 'RESOLVIDA' as const : 'ABERTA' as const,
    };
    db.naoConformidades.push(naoConformidade);
    registrarHistorico(caso, usuario, 'Macroscopia', 'NAO_CONFORMIDADE', 'Não conformidade registrada',
      `${TIPOS_NAO_CONFORMIDADE[input.tipo]} — ${descricao} (identificada na Macroscopia).`);
    if (cancelar) {
      caso.status = 'CANCELADO';
      caso.cancelamento = { motivo: `Não conformidade na Macroscopia: ${descricao}. Abrir nova solicitação no AGHU.`, canceladoPor: usuario, canceladoEm: agora };
      registrarHistorico(caso, usuario, 'Macroscopia', 'CASO_CANCELADO', 'Exame cancelado',
        'A macro já havia salvo no AGHU: o exame foi cancelado e a Recepção deve abrir nova solicitação.');
    } else {
      caso.status = 'DEVOLVIDO';
      db.devolucoes.push({
        id: proximoId('devolucao'), naoConformidadeId: naoConformidade.id, casoNumero: numero,
        solicitacaoCodigo: caso.solicitacao.codigoSolicitacao, unidadeOrigem: caso.solicitacao.unidade, devolvidoPor: usuario,
        novaAmostraSolicitada: true, situacao: 'AGUARDANDO_NOVA_AMOSTRA', devolvidaEm: agora,
      });
      // A amostra que volta é nova (decisão de 08/12): os cassetes desta ocorrência são descartados.
      const descartados = (cassetesPorCaso.get(numero) ?? [])
        .filter((item) => !item.removidoEm && item.ocorrenciaMacroscopiaId === ocorrencia.sequencia);
      descartados.forEach((item) => { item.removidoEm = agora; });
      registrarHistorico(caso, usuario, 'Macroscopia', 'DEVOLUCAO', 'Devolvido à Recepção',
        'A macro ainda não havia salvo no AGHU: a Recepção cancela o recebimento e regulariza com a mesma solicitação.'
        + (descartados.length ? ` Cassetes descartados: ${descartados.map((item) => item.rotulo).join(', ')}.` : ''));
    }
    registrarAuditoria(usuario, 'MACROSCOPIA_NAO_CONFORMIDADE', `caso_ap:${numero}`, null, { status: caso.status, desfecho: cancelar ? 'CANCELAR_EXAME' : 'DEVOLVER_RECEPCAO' });
    return { desfecho: cancelar ? 'CANCELAR_EXAME' : 'DEVOLVER_RECEPCAO', caso: montarCaso(caso) };
  },

  async corrigirLaudo(input, usuario) {
    await latencia();
    const caso = casoExistente(input.numeroInterno);
    const numero = caso.numeroInterno;
    if (STATUS_BLOQUEADOS[caso.status]) throw new ServiceError(409, `O caso ${numero} está "${STATUS_BLOQUEADOS[caso.status]}" e não aceita correção do laudo.`);
    const texto = input.texto.trim();
    const motivo = input.motivo.trim();
    if (!motivo) throw new ServiceError(422, 'Informe o motivo da correção.');
    if (!texto) throw new ServiceError(422, 'O texto do laudo não pode ficar vazio.');
    const vigente = laudoVigente(caso);
    if (!vigente) throw new ServiceError(409, `O caso ${numero} ainda não tem laudo macroscópico.`);
    if (vigente.versao !== input.versaoVigente) {
      throw new ServiceError(409, `O laudo do caso ${numero} já está na versão ${vigente.versao}. Recarregue a página antes de corrigir.`);
    }
    if (texto === vigente.texto.trim()) throw new ServiceError(422, 'O texto corrigido é igual ao da versão vigente.');
    if (temLacunaPendente(texto)) throw new ServiceError(422, 'Preencha as lacunas da máscara no texto do laudo.');
    const agora = agoraIso();
    const nova = registrarVersaoLaudo(caso, {
      registroMacroscopiaId: vigente.registroMacroscopiaId, texto, autor: usuario, registradoEm: agora, motivoCorrecao: motivo,
    });
    // O detalhe mostra no registro da macro o texto da versão vigente.
    const registroMacro = [...caso.registros].reverse().find((item) => item.etapa === 'MACROSCOPIA');
    if (registroMacro) registroMacro.texto = texto;
    registrarHistorico(caso, usuario, 'Macroscopia', 'LAUDO_MACROSCOPICO_CORRIGIDO', 'Laudo macroscópico corrigido',
      `Versão ${nova.versao} (substitui a versão ${vigente.versao}). Motivo: ${motivo}`);
    registrarAuditoria(usuario, 'MACROSCOPIA_LAUDO_CORRIGIDO', `caso_ap:${numero}`, { versao: vigente.versao }, { versao: nova.versao, motivo });
    return { vigente: copia(nova), versoes: copia(caso.laudoMacroscopico ?? []) };
  },

  async umCassetePorAmostra(numeroInterno, usuario) {
    await latencia();
    const { caso, ocorrencia } = clivagemEditavel(numeroInterno);
    const criados: CasseteMock[] = [];
    for (const amostra of amostrasDoCaso(caso)) {
      const ativos = cassetesAtivos(caso.numeroInterno);
      if (ativos.some((item) => item.codigoAmostra === amostra.codigoAmostra)) continue;
      criados.push(novoCassete(caso, amostra.codigoAmostra, proximoRotulo(ativos), {
        quantidadeFragmentos: null, fragmentosVarios: false, descricao: amostra.descricaoMaterial || null, coloracoesEspeciais: [],
      }, ocorrencia, usuario));
    }
    if (criados.length) {
      sincronizarArvore(caso);
      registrarAuditoria(usuario, 'MACROSCOPIA_CASSETES_POR_AMOSTRA', `caso_ap:${caso.numeroInterno}`, null, { cassetes: criados });
    }
    return { cassetes: cassetesAtivos(caso.numeroInterno), criados: criados.length };
  },
};

/** Último registro concluído do caso (o Processamento mostra a rota definida na macro). */
export function ultimoRegistroConcluido(numeroInterno: string): RegistroMacroscopia | undefined {
  return [...(registros.get(numeroInterno) ?? [])].reverse().find((item) => item.situacao === 'CONCLUIDO');
}

/** A vigente é a única versão não substituída. */
function laudoVigente(caso: CasoAp): LaudoMacroscopicoVersao | undefined {
  return [...(caso.laudoMacroscopico ?? [])].reverse().find((item) => item.status === 'CONCLUIDO');
}

/** Grava nova versão do laudo; a vigente, se houver, passa a SUBSTITUIDO. */
function registrarVersaoLaudo(
  caso: CasoAp,
  dados: Pick<LaudoMacroscopicoVersao, 'registroMacroscopiaId' | 'texto' | 'autor' | 'registradoEm' | 'motivoCorrecao'>,
): LaudoMacroscopicoVersao {
  const versoes = (caso.laudoMacroscopico ??= []);
  const vigente = laudoVigente(caso);
  if (vigente) vigente.status = 'SUBSTITUIDO';
  const nova: LaudoMacroscopicoVersao = {
    id: proximoId('laudoMacroscopico'), casoNumero: caso.numeroInterno, tipo: 'LAUDO_MACROSCOPICO',
    casoEtapaId: null, versao: (vigente?.versao ?? 0) + 1, versaoAnteriorId: vigente?.id ?? null, status: 'CONCLUIDO', ...dados,
  };
  versoes.push(nova);
  return nova;
}

