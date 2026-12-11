export type SetorKey =
  | 'macroscopia'
  | 'processamento'
  | 'ihq'
  | 'microscopia'
  | 'citopatologia'
  | 'arquivo';

export interface SetorAba {
  key: SetorKey;
  label: string;
  count: number;
  route: string;
}

export interface ItemAReceber {
  id: string;
  numeroInterno: string;
  paciente: string;
  descricaoItens: string;
  origem: string;
}

export interface FilaCasoItem {
  id: string;
  numeroInterno: string;
  urgente: boolean;
  statusBadge?: {
    texto: string;
    cor: 'red' | 'blue' | 'green' | 'gray';
  };
  substatus?: string;
  paciente: string;
  material?: string;
  cassetesProximaEtapa?: string;
  subEtapa?: string;
  chegouEm: string;
  tempoEspera?: string;
  responsavelStatus: 'livre' | 'voce' | 'bloqueado';
  responsavelNome?: string;
}

export interface CasseteItem {
  id: string;
  codigo: string;
  amostraNumero: number;
  amostraTopografia: string;
  fragmentos: string;
  processamento: string;
  coloracao: string;
}

export interface EtapaCasseteStatus {
  casseteId: string;
  codigo: string;
  histotecnico?: string;
  inclusao?: string;
  corte?: string;
  coloracaoHe?: string;
  montagem?: string;
}

export interface LaminaItem {
  id: string;
  codigo: string;
  casseteCodigo: string;
  coloracao: string;
  origem: string;
  situacao: 'Montada' | 'Aguardando coloração' | 'Aguardando corte';
  distribuirPara?: string;
}