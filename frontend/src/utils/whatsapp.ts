/**
 * Utilitários para contato com o paciente via WhatsApp (Click-to-Chat / wa.me).
 *
 * Não depende de API externa nem de credenciais da Meta. A mensagem montada
 * evita expor dados sensíveis (CPF, CNS, prontuário ou endereço completo),
 * seguindo as diretrizes de privacidade da LGPD do SAE-HC.
 */
import type { Solicitacao } from '../types/sae';
import { formatarDataHora } from './format';

/**
 * Normaliza um telefone brasileiro para o padrão internacional exigido pelo wa.me
 * (somente dígitos, com DDI 55). Retorna `null` se o número não for válido.
 */
export function normalizarTelefoneWhatsApp(telefone: string | null | undefined): string | null {
  if (!telefone) return null;
  const digitos = telefone.replace(/\D/g, '');
  if (digitos.length === 10 || digitos.length === 11) {
    return `55${digitos}`;
  }
  if ((digitos.length === 12 || digitos.length === 13) && digitos.startsWith('55')) {
    return digitos;
  }
  return null;
}

/** Extrai o primeiro nome do paciente para saudação sem expor dados extras. */
function primeiroNome(nomeCompleto: string): string {
  const limpo = nomeCompleto.replace(/\(SIMULAÇÃO\)/gi, '').trim();
  const parte = limpo.split(/\s+/)[0];
  return parte || 'Paciente';
}

/** Monta o texto padrão da mensagem para o paciente no WhatsApp. */
export function montarMensagemWhatsApp(solicitacao: Solicitacao): string {
  const nome = primeiroNome(solicitacao.pacienteNome);
  const exames = solicitacao.itensExame.length
    ? solicitacao.itensExame.map((item) => item.nomeExame).join(', ')
    : solicitacao.exame;

  if (solicitacao.agendamento?.dataHora) {
    const dataHora = formatarDataHora(solicitacao.agendamento.dataHora);
    const unidade = solicitacao.agendamento.unidade || solicitacao.setorSolicitante;
    return (
      `Olá, ${nome}! Aqui é a Central de Marcação do HC-UFPE. `
      + `Seu exame (${exames}) foi pré-agendado para ${dataHora} na unidade ${unidade}. `
      + 'Por favor, responda esta mensagem confirmando se você poderá comparecer ou se precisa reagendar.'
    );
  }

  return (
    `Olá, ${nome}! Aqui é a Central de Marcação do HC-UFPE. `
    + `Recebemos e validamos sua solicitação de exame (${exames}) pela unidade ${solicitacao.setorSolicitante}. `
    + 'Por favor, responda esta mensagem confirmando sua disponibilidade para darmos andamento ao agendamento.'
  );
}

/** Gera a URL `https://wa.me/...` pronta para abrir o WhatsApp Business Web/Desktop. */
export function gerarLinkWhatsApp(telefone: string | null | undefined, mensagem: string): string | null {
  const numero = normalizarTelefoneWhatsApp(telefone);
  if (!numero) return null;
  const texto = mensagem.trim();
  return texto
    ? `https://wa.me/${numero}?text=${encodeURIComponent(texto)}`
    : `https://wa.me/${numero}`;
}
