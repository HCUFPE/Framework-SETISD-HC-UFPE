import api from './api';
import type { AbaSetor, RodadaIhq } from './ihqService';

export interface Profissional {
  login: string;
  nome: string;
  perfil: string;
}

export interface Coloracao {
  id: number;
  sigla: string;
  nome: string;
  especial: boolean;
}

export interface MicroscopiaAReceber {
  exame_id: number;
  numero_interno: string;
  tipo: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  urgente: boolean;
  descricao_itens: string;
  de_onde: string;
  enviado_em: string;
}

export interface MicroscopiaNaFila {
  exame_id: number;
  numero_interno: string;
  tipo: string;
  prefixo: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  especialidade: string | null;
  urgente: boolean;
  externo: boolean;
  caminho_externo: string | null;
  material: string;
  qtde_blocos: number;
  qtde_laminas: number;
  laudo_situacao: string | null;
  laudo_tipo: string | null;
  patologista: string | null;
  residente: string | null;
  complementos_abertos: string[];
  badge_texto: string | null;
  badge_cor: string | null;
  substatus?: string | null;
  hp_origem: string | null;
  chegou_em: string;
  responsavel_usuario: string | null;
}

export interface FilaMicroscopiaResposta {
  abas: AbaSetor[];
  a_receber: MicroscopiaAReceber[];
  fila: MicroscopiaNaFila[];
}

export interface LaudoDto {
  id: number;
  exame_id: number;
  tipo: 'DEFINITIVO' | 'PROVISORIO' | 'ADENDO';
  situacao: 'EM_ELABORACAO' | 'PRE_LAUDO' | 'EM_DISCUSSAO' | 'APROVADO';
  desfecho: 'DIAGNOSTICO' | 'AMOSTRA_INSUFICIENTE' | null;
  microscopia_texto?: string | null;
  texto: string | null;
  texto_formatado?: string;
  comentario_residente?: string | null;
  liberar_com_hp?: boolean;
  residente: string | null;
  patologista: string | null;
  digitado_em: string | null;
  pre_laudo_em: string | null;
  aprovado_em: string | null;
  laudo_copiado_aghu: boolean;
  laudo_copiado_por: string | null;
  laudo_copiado_em: string | null;
  registrado_por: string;
  registrado_em: string;
}

export interface ComplementoDto {
  id: number;
  tipo: 'NOVO_RECORTE' | 'COLORACAO_ESPECIAL' | 'REVISAO_PECA' | 'IHQ' | 'REDE_TERCEIRIZADA';
  etapa_destino: string | null;
  cassete_id: number | null;
  cassete_codigo: string | null;
  coloracao_id: number | null;
  coloracao_sigla: string | null;
  coloracao_nome: string | null;
  instituicao_externa: string | null;
  descricao: string | null;
  qtde_laminas_novas: number | null;
  situacao: 'ABERTO' | 'CONCLUIDO' | 'CANCELADO';
  exame_gerado_id: number | null;
  exame_gerado_numero: string | null;
  arquivo_pdf_nome: string | null;
  data_laudo_externo: string | null;
  material_devolvido: boolean;
  registrado_por: string;
  registrado_em: string;
  concluido_por: string | null;
  concluido_em: string | null;
}

export interface MicroscopiaDetalhe {
  exame_id: number;
  numero_interno: string;
  tipo: string;
  prefixo: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  especialidade: string | null;
  unidade: string | null;
  procedimento: string | null;
  urgente: boolean;
  externo: boolean;
  caminho_externo: string | null;
  etapas_realizadas_fora: string[];
  referencia_externa: string | null;
  numero_cmce: string | null;
  etapa_atual: string;
  etapa_exame: string;
  recebido_por: string;
  recebido_em: string;
  liberado_em: string | null;
  arquivado_em: string | null;
  responsavel_edicao: string | null;
  bloqueado_por_outro: boolean;
  macroscopia: {
    fluxo_id: number;
    mascara_utilizada: string | null;
    descricao_macroscopica: string | null;
    retificacoes: Array<{
      id: number;
      justificativa: string;
      registrado_por: string;
      registrado_em: string;
    }>;
  };
  amostras: Array<{
    id: number;
    numero_amostra: number;
    sigla_exame: string;
    nome_exame: string;
    descricao: string | null;
  }>;
  cassetes: Array<{
    id: number;
    codigo: string;
    amostra_numero: number;
    topografia: string;
    fragmentos: string;
    processamento: string;
  }>;
  laminas: Array<{
    id: number;
    codigo: string;
    cassete_id: number;
    cassete_codigo: string;
    coloracao: string;
    origem: string;
    situacao: string;
  }>;
  laudo: LaudoDto | null;
  complementos: ComplementoDto[];
  ihqs_vinculados: Array<{
    exame_id: number;
    numero_interno: string;
    etapa_atual: string;
    laudo_situacao: string | null;
    laudo_texto: string | null;
  }>;
  coloracoes_especiais: Coloracao[];
  etapas: Array<{ etapa: string; rotulo: string; feita: boolean; atual: boolean }>;
  aghu: {
    nome_paciente: string | null;
    prontuario: string | null;
    sexo: string | null;
    data_nascimento: string | null;
    data_solicitacao: string | null;
    informacoes_clinica: string | null;
  } | null;
  aviso_aghu: string | null;
}

export interface LaudoIhqDetalhe {
  exame_id: number;
  numero_interno: string;
  tipo: string;
  codigo_solicitacao: string;
  prontuario: string | null;
  origem: string;
  especialidade: string | null;
  unidade: string | null;
  urgente: boolean;
  externo: boolean;
  caminho_externo: string | null;
  referencia_hp: string | null;
  referencia_externa: string | null;
  etapa_atual: string;
  etapa_exame: string;
  recebido_por: string;
  recebido_em: string;
  liberado_em: string | null;
  arquivado_em: string | null;
  responsavel_edicao: string | null;
  bloqueado_por_outro: boolean;
  exame_origem: {
    exame_id: number;
    numero_interno: string;
    etapa_atual: string;
    liberado_em?: string | null;
    laudo_situacao?: string | null;
    descricao_macroscopica: string | null;
  } | null;
  catalogo_anticorpos?: Array<{ id: number; nome: string; codigo?: string }>;
  rodadas: RodadaIhq[];
  laudo: LaudoDto | null;
  etapas: Array<{ etapa: string; rotulo: string; feita: boolean; atual: boolean }>;
  aghu: {
    nome_paciente: string | null;
    prontuario: string | null;
    sexo: string | null;
    data_nascimento: string | null;
    data_solicitacao: string | null;
    informacoes_clinica: string | null;
  } | null;
  aviso_aghu: string | null;
}

const BASE = '/api/microscopia';

export const microscopiaService = {
  async listarProfissionais(perfis?: string[]): Promise<Profissional[]> {
    const params = perfis?.length ? { perfis: perfis.join(',') } : undefined;
    const { data } = await api.get<Profissional[]>(`${BASE}/profissionais`, { params });
    return data;
  },

  async listarFila(): Promise<FilaMicroscopiaResposta> {
    const { data } = await api.get<FilaMicroscopiaResposta>(`${BASE}/fila`);
    return data;
  },

  async confirmarChegada(exameId: number | string) {
    const { data } = await api.post(`${BASE}/fila/confirmar-chegada/${exameId}`);
    return data;
  },

  async obterDetalhe(exameId: number | string): Promise<MicroscopiaDetalhe> {
    const { data } = await api.get<MicroscopiaDetalhe>(`${BASE}/exames/${exameId}`);
    return data;
  },

  async alterarReservaEdicao(exameId: number | string, assumir: boolean) {
    const { data } = await api.put(`${BASE}/exames/${exameId}/edicao`, { assumir });
    return data;
  },

  async salvarLaudo(
    exameId: number | string,
    payload: {
      tipo?: string;
      situacao?: string;
      desfecho?: string | null;
      microscopia_texto?: string | null;
      texto?: string | null;
      comentario_residente?: string | null;
      liberar_com_hp?: boolean;
      residente?: string | null;
      patologista?: string | null;
    },
  ): Promise<LaudoDto> {
    const { data } = await api.put<LaudoDto>(`${BASE}/exames/${exameId}/laudo`, payload);
    return data;
  },

  async aprovarLaudo(exameId: number | string): Promise<LaudoDto> {
    const { data } = await api.post<LaudoDto>(`${BASE}/exames/${exameId}/laudo/aprovar`);
    return data;
  },

  async marcarLaudoAghu(exameId: number | string, registrado: boolean): Promise<LaudoDto> {
    const { data } = await api.put<LaudoDto>(`${BASE}/exames/${exameId}/laudo/registrado-aghu`, {
      registrado,
    });
    return data;
  },

  async concluirExame(exameId: number | string) {
    const { data } = await api.post(`${BASE}/exames/${exameId}/concluir`);
    return data;
  },

  async corrigirMacroscopia(
    exameId: number | string,
    descricao_macroscopica: string,
    justificativa: string,
  ) {
    const { data } = await api.post(`${BASE}/exames/${exameId}/corrigir-macroscopia`, {
      descricao_macroscopica,
      justificativa,
    });
    return data;
  },

  async retornarSetor(
    exameId: number | string,
    tipo_retorno: 'RETORNO_CORRECAO' | 'RETORNO_ERRO',
    motivo: string,
  ) {
    const { data } = await api.post(`${BASE}/exames/${exameId}/retornar`, {
      tipo_retorno,
      motivo,
    });
    return data;
  },

  async solicitarComplemento(
    exameId: number | string,
    payload: {
      tipo: string;
      cassete_id?: number | null;
      coloracao_id?: number | null;
      instituicao_externa?: string | null;
      descricao?: string | null;
    },
  ): Promise<ComplementoDto> {
    const { data } = await api.post<ComplementoDto>(`${BASE}/exames/${exameId}/complementos`, payload);
    return data;
  },

  async concluirComplemento(pedidoId: number, qtde_laminas_novas?: number | null): Promise<ComplementoDto> {
    const { data } = await api.post<ComplementoDto>(`${BASE}/complementos/${pedidoId}/concluir`, {
      qtde_laminas_novas: qtde_laminas_novas ?? null,
    });
    return data;
  },

  async cancelarComplemento(pedidoId: number): Promise<ComplementoDto> {
    const { data } = await api.post<ComplementoDto>(`${BASE}/complementos/${pedidoId}/cancelar`);
    return data;
  },

  async registrarRetornoRede(
    pedidoId: number,
    dataLaudoExterno: string,
    materialDevolvido: boolean,
    arquivo: File | null,
  ): Promise<ComplementoDto> {
    const form = new FormData();
    form.append('data_laudo_externo', dataLaudoExterno);
    form.append('material_devolvido', String(materialDevolvido));
    if (arquivo) {
      form.append('arquivo', arquivo);
    }
    const { data } = await api.post<ComplementoDto>(`${BASE}/complementos/${pedidoId}/retorno-rede`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },

  async baixarPdfRede(pedidoId: number, nomeArquivo?: string | null) {
    const { data } = await api.get(`${BASE}/complementos/${pedidoId}/pdf`, { responseType: 'blob' });
    const url = URL.createObjectURL(data);
    const link = document.createElement('a');
    link.href = url;
    link.download = nomeArquivo || `laudo_externo_${pedidoId}.pdf`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  },

  // --- Laudo de IHQ (Tela 22) ---
  async obterDetalheLaudoIhq(exameId: number | string): Promise<LaudoIhqDetalhe> {
    const { data } = await api.get<LaudoIhqDetalhe>(`${BASE}/ihq/${exameId}`);
    return data;
  },

  async salvarLaudoIhq(
    exameId: number | string,
    payload: {
      tipo?: string;
      situacao?: string;
      desfecho?: string | null;
      texto?: string | null;
      comentario_residente?: string | null;
      liberar_com_hp?: boolean;
      residente?: string | null;
      patologista?: string | null;
      resultados_anticorpos?: Array<{
        id: number;
        resultado: string | null;
        percentual_celulas?: string | null;
        intensidade?: string | null;
        padrao?: string | null;
      }>;
    },
  ): Promise<LaudoIhqDetalhe> {
    const { data } = await api.put<LaudoIhqDetalhe>(`${BASE}/ihq/${exameId}`, payload);
    return data;
  },

  async aprovarLaudoIhq(exameId: number | string): Promise<LaudoDto> {
    const { data } = await api.post<LaudoDto>(`${BASE}/ihq/${exameId}/aprovar`);
    return data;
  },

  async concluirLaudoIhq(exameId: number | string) {
    const { data } = await api.post(`${BASE}/ihq/${exameId}/concluir`);
    return data;
  },

  async solicitarNovaRodadaIhq(exameId: number | string) {
    const { data } = await api.post(`${BASE}/ihq/${exameId}/nova-rodada`);
    return data;
  },

  async adicionarAnticorpoIhq(exameId: number | string, anticorpoId: number): Promise<LaudoIhqDetalhe> {
    const { data } = await api.post<LaudoIhqDetalhe>(`${BASE}/ihq/${exameId}/anticorpos`, {
      anticorpo_id: anticorpoId,
    });
    return data;
  },
};
