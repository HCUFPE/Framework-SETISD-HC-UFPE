import api from './api';

// ---------------------------------------------------------------------------
// API da Administração: usuários e perfis (RF002) e escala de plantão da congelação.
// ---------------------------------------------------------------------------

export interface PerfilDisponivel {
  codigo: string;
  rotulo: string;
}

export interface UsuarioPatlog {
  login: string;
  nome: string;
  email: string | null;
  lotacao: string | null;
  ativo: boolean;
  ultimo_acesso_em: string | null;
  perfil: string | null;
  perfil_rotulo: string;
}

export interface UsuarioDoAd {
  login: string;
  nome: string;
  email: string | null;
  lotacao: string | null;
  ja_cadastrado: boolean;
}

export interface DiaDaEscala {
  dia: string;
  rotulo: string;
  hoje: boolean;
  residente_login: string | null;
  residente_nome: string | null;
}

export interface EscalaDePlantao {
  inicio: string;
  fim: string;
  dias: DiaDaEscala[];
}

export const administracaoService = {
  async listarPerfis(): Promise<PerfilDisponivel[]> {
    const { data } = await api.get<PerfilDisponivel[]>('/api/administracao/perfis');
    return data;
  },

  async listarUsuarios(): Promise<UsuarioPatlog[]> {
    const { data } = await api.get<UsuarioPatlog[]>('/api/administracao/usuarios');
    return data;
  },

  async buscarNoAd(nome: string): Promise<UsuarioDoAd[]> {
    const { data } = await api.get<UsuarioDoAd[]>('/api/administracao/ad/usuarios', { params: { nome } });
    return data;
  },

  async adicionarUsuario(login: string, perfil: string): Promise<UsuarioPatlog> {
    const { data } = await api.post<UsuarioPatlog>('/api/administracao/usuarios', { login, perfil });
    return data;
  },

  async alterarPerfil(login: string, perfil: string): Promise<UsuarioPatlog> {
    const { data } = await api.put<UsuarioPatlog>(
      `/api/administracao/usuarios/${encodeURIComponent(login)}/perfil`,
      { perfil },
    );
    return data;
  },

  async alterarSituacao(login: string, ativo: boolean): Promise<UsuarioPatlog> {
    const { data } = await api.put<UsuarioPatlog>(
      `/api/administracao/usuarios/${encodeURIComponent(login)}/situacao`,
      { ativo },
    );
    return data;
  },

  async obterEscala(inicio?: string, dias = 7): Promise<EscalaDePlantao> {
    const { data } = await api.get<EscalaDePlantao>('/api/administracao/escala-plantao', {
      params: { ...(inicio ? { inicio } : {}), dias },
    });
    return data;
  },

  async salvarEscala(dias: { dia: string; residente_login: string | null }[]): Promise<EscalaDePlantao> {
    const { data } = await api.put<EscalaDePlantao>('/api/administracao/escala-plantao', { dias });
    return data;
  },
};

/** Soma dias a uma data AAAA-MM-DD, sem conversão de fuso. */
export function somarDias(dia: string, dias: number): string {
  const [ano, mes, d] = dia.split('-').map(Number);
  const data = new Date(Date.UTC(ano, mes - 1, d + dias));
  return data.toISOString().slice(0, 10);
}
