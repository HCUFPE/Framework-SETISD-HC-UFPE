/** Mock das máscaras de texto: mesmas regras do backend (lacunas, duplicidade, desativação lógica). */
import { errosMarcacao, lacunas } from '../../../helpers/mascaras';
import type { MascaraInput, MascaraTexto, Responsavel } from '../../../types/ap';
import { ServiceError, type MascaraService } from '../types';
import { agoraIso, copia, latencia, registrarAuditoria } from './util';

const mascaras: MascaraTexto[] = [];
let ultimoId = 0;

function validar(input: MascaraInput, id?: number): MascaraInput {
  const campos = { nome: input.nome.trim(), tipoMaterial: input.tipoMaterial.trim(), texto: input.texto.trim() };
  const faltando = [['nome', 'o nome'], ['tipoMaterial', 'o tipo de material'], ['texto', 'o texto']]
    .filter(([chave]) => !campos[chave as keyof MascaraInput]).map(([, rotulo]) => rotulo);
  if (faltando.length) throw new ServiceError(422, `Informe ${faltando.join(', ')} da máscara.`);
  const erros = errosMarcacao(campos.texto);
  if (erros.length) throw new ServiceError(422, erros.join(' '));
  const repetida = mascaras.find((item) => item.ativo && item.id !== id
    && item.nome.toLowerCase() === campos.nome.toLowerCase() && item.tipoMaterial.toLowerCase() === campos.tipoMaterial.toLowerCase());
  if (repetida) throw new ServiceError(409, `Já existe a máscara ativa “${repetida.nome}” para ${repetida.tipoMaterial}.`);
  return campos;
}

function existente(id: number): MascaraTexto {
  const mascara = mascaras.find((item) => item.id === id);
  if (!mascara) throw new ServiceError(404, 'Máscara não encontrada.');
  return mascara;
}

function auditar(usuario: Responsavel, acao: string, anterior: MascaraTexto | null, nova: MascaraTexto): void {
  registrarAuditoria(usuario, acao, `mascara_texto:${nova.id}`, anterior ? { texto: anterior.texto, ativo: anterior.ativo } : null,
    { texto: nova.texto, ativo: nova.ativo });
}

const ordenadas = (lista: MascaraTexto[]) =>
  [...lista].sort((a, b) => a.tipoMaterial.localeCompare(b.tipoMaterial) || a.nome.localeCompare(b.nome));

export const mascaraServiceMock: MascaraService = {
  async listar() {
    await latencia();
    return copia(ordenadas(mascaras));
  },
  async listarAtivas() {
    await latencia();
    return copia(ordenadas(mascaras.filter((item) => item.ativo)));
  },
  async criar(input, usuario) {
    await latencia();
    const campos = validar(input);
    const agora = agoraIso();
    ultimoId += 1;
    const mascara: MascaraTexto = {
      id: ultimoId, ...campos, etapa: 'MACROSCOPIA', lacunas: lacunas(campos.texto), ativo: true,
      criadoPor: usuario, criadoEm: agora, atualizadoPor: usuario, atualizadoEm: agora,
    };
    mascaras.push(mascara);
    auditar(usuario, 'MASCARA_CRIADA', null, mascara);
    return copia(mascara);
  },
  async atualizar(id, input, usuario) {
    await latencia();
    const mascara = existente(id);
    if (!mascara.ativo) throw new ServiceError(409, 'Reative a máscara antes de editá-la.');
    const anterior = copia(mascara);
    const campos = validar(input, id);
    Object.assign(mascara, campos, { lacunas: lacunas(campos.texto), atualizadoPor: usuario, atualizadoEm: agoraIso() });
    auditar(usuario, 'MASCARA_ALTERADA', anterior, mascara);
    return copia(mascara);
  },
  async alterarSituacao(id, ativo, usuario) {
    await latencia();
    const mascara = existente(id);
    if (mascara.ativo === ativo) return copia(mascara);
    if (ativo) validar(mascara, id);
    const anterior = copia(mascara);
    Object.assign(mascara, { ativo, atualizadoPor: usuario, atualizadoEm: agoraIso() });
    auditar(usuario, ativo ? 'MASCARA_REATIVADA' : 'MASCARA_DESATIVADA', anterior, mascara);
    return copia(mascara);
  },
};
