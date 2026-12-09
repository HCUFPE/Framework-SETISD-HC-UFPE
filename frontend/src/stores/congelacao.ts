import api from '../services/api';

// ---------------------------------------------------------------------------
// API da Congelação (RF024, UC014; ver docs/especificacao/05-interfaces.md)
// ---------------------------------------------------------------------------

export interface EtapaDaCongelacao {
  etapa: 'RECEPCAO' | 'CONGELACAO' | 'LAUDO' | 'COPIADO_AGHU';
  rotulo: string;
  feita: boolean;
}

/** CO na fila da Congelação, com os dados informados no sistema. */
export interface Congelacao {
  exame_id: number;
  numero_interno: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  unidade: string | null;
  urgente: boolean;
  etapa_atual: string;
  recebido_por: string;
  recebido_em: string;
  residente_id: string | null;
  patologista_id: string | null;
  qtde_laminas: number | null;
  laudo_texto: string | null;
  laudo_copiado_aghu: boolean;
  laudo_copiado_por: string | null;
  laudo_copiado_em: string | null;
  concluido_em: string | null;
  concluida: boolean;
  etapas: EtapaDaCongelacao[];
  faltando_para_concluir: string[];
}

export interface AmostraDaCongelacao {
  numero_amostra: number;
  sigla_exame: string;
  descricao_material: string | null;
  descricao_informada: string | null;
}

/** Dados lidos do AGHU na hora, só para leitura. */
export interface DadosAghuDaCongelacao {
  nome_paciente: string | null;
  prontuario: string | null;
  sexo: string | null;
  data_solicitacao: string | null;
}

export interface CongelacaoDetalhada extends Congelacao {
  amostras: AmostraDaCongelacao[];
  aghu: DadosAghuDaCongelacao | null;
  aviso_aghu: string | null;
}

export interface DadosDaCongelacao {
  residente_id: string | null;
  patologista_id: string | null;
  qtde_laminas: number | null;
  laudo_texto: string | null;
}

const BASE = '/api/congelacao';

export async function listarFilaDaCongelacao(): Promise<Congelacao[]> {
  const { data } = await api.get<Congelacao[]>(`${BASE}/fila`);
  return data;
}

export async function obterCongelacao(exameId: number): Promise<CongelacaoDetalhada> {
  const { data } = await api.get<CongelacaoDetalhada>(`${BASE}/exames/${exameId}`);
  return data;
}

export async function salvarCongelacao(exameId: number, dados: DadosDaCongelacao): Promise<Congelacao> {
  const { data } = await api.put<Congelacao>(`${BASE}/exames/${exameId}`, dados);
  return data;
}

/** Marca ou desmarca "laudo registrado no AGHU". O registro no AGHU é feito pelo usuário. */
export async function marcarLaudoRegistrado(exameId: number, registrado: boolean): Promise<Congelacao> {
  const { data } = await api.put<Congelacao>(`${BASE}/exames/${exameId}/laudo-registrado-aghu`, { registrado });
  return data;
}

export async function concluirCongelacao(exameId: number): Promise<Congelacao> {
  const { data } = await api.post<Congelacao>(`${BASE}/exames/${exameId}/conclusao`);
  return data;
}

/** Sexo como vem do AGHU (F/M), por extenso. */
export function formatarSexo(sexo: string | null | undefined): string {
  if (!sexo) return '—';
  const valor = sexo.trim().toUpperCase();
  if (valor === 'F') return 'Feminino';
  if (valor === 'M') return 'Masculino';
  return sexo;
}

/** Copia o texto para a área de transferência, com alternativa para navegadores sem a API moderna. */
export async function copiarParaAreaDeTransferencia(texto: string): Promise<void> {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(texto);
    return;
  }
  const campo = document.createElement('textarea');
  campo.value = texto;
  campo.setAttribute('readonly', '');
  campo.style.position = 'fixed';
  campo.style.opacity = '0';
  document.body.appendChild(campo);
  campo.select();
  const copiou = document.execCommand('copy');
  document.body.removeChild(campo);
  if (!copiou) throw new Error('Não foi possível copiar.');
}
