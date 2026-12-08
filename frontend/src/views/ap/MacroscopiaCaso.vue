<template>
  <div class="space-y-4">
    <router-link to="/macroscopia" class="focus-ring inline-flex items-center gap-1 rounded text-sm text-paper-primary-strong hover:underline">
      <ArrowLeftIcon class="h-4 w-4" aria-hidden="true" /> Fila da Macroscopia
    </router-link>

    <LoadingIndicator v-if="carregando && !bancada" />
    <Alert v-else-if="erroCarga" variant="danger" title="Não foi possível abrir o caso">{{ erroCarga }}</Alert>

    <template v-else-if="bancada">
      <CabecalhoBancada :caso="bancada.caso" />

      <div v-if="bancada.ocorrencia && !concluido" class="flex justify-end">
        <Button variant="secondary" size="sm" @click="ncAberta = true">Não conformidade</Button>
      </div>
      <NaoConformidadeBancada :show="ncAberta" :numero-interno="bancada.caso.numeroInterno" :laudo-ja-registrado="bancada.laudos.length > 0" :registrar="store.registrarNaoConformidade"
                              @close="ncAberta = false" @registrada="aposNaoConformidade" />

      <Alert v-if="conflito" variant="warning" title="Alterado por outro usuário">
        <p>{{ conflito }}</p>
        <Button size="sm" variant="secondary" class="mt-2" @click="recarregar">Recarregar o registro</Button>
      </Alert>

      <!-- Caso ainda não assumido -->
      <Alert v-if="bancada.ocorrencia?.status === 'PENDENTE'" variant="info" title="Caso aguardando chegada na bancada">
        <p>Assuma o caso para registrar a macroscopia.</p>
        <Button size="sm" class="mt-2" :loading="assumindo" @click="assumir">Assumir na bancada</Button>
      </Alert>

      <!-- Registro concluído: leitura, cópia e impressão -->
      <Card v-if="concluido && bancada.registro">
        <div class="flex flex-wrap items-center gap-3">
          <h3 class="text-lg font-bold text-gray-800">Laudo da macroscopia</h3>
          <span class="text-sm text-gray-500">
            <template v-if="laudoVigente">Versão {{ laudoVigente.versao }} · {{ laudoVigente.autor.nome }} · {{ formatarDataHora(laudoVigente.registradoEm) }}</template>
            <template v-else>{{ bancada.registro.responsavel.nome }} · {{ formatarDataHora(bancada.registro.registradoEm) }}</template>
          </span>
          <div class="ml-auto flex gap-2">
            <Button v-if="laudoVigente && authStore.hasPermission('macroscopia:corrigir_laudo')" variant="secondary" @click="corrigindo = true">
              Corrigir laudo
            </Button>
            <Button variant="secondary" @click="copiar">Copiar texto</Button>
            <Button variant="secondary" @click="imprimindo = true">Imprimir/PDF</Button>
          </div>
        </div>
        <pre class="mt-3 whitespace-pre-wrap rounded-md border border-gray-200 bg-gray-50 p-4 font-sans text-sm">{{ textoLaudoVigente }}</pre>
        <p class="mt-2 text-xs text-gray-500">
          O laudo fica registrado e versionado no sistema; não é preciso transcrevê-lo no AGHU. Copiar e imprimir ficam disponíveis para outros usos.
        </p>
        <HistoricoLaudoMacroscopico v-if="bancada.laudos.length > 1" class="mt-4" :versoes="bancada.laudos" />
        <CorrecaoLaudoModal v-if="laudoVigente" :show="corrigindo" :numero-interno="bancada.caso.numeroInterno" :vigente="laudoVigente"
                            :corrigir="store.corrigirLaudo" @close="corrigindo = false" @corrigido="aposCorrecao" />
      </Card>

      <!-- Formulário do registro -->
      <form v-else-if="bancada.editavel" class="space-y-4" novalidate @submit.prevent>
        <Card>
          <h3 class="text-lg font-bold text-gray-800">Material</h3>
          <div class="mt-3 grid gap-4 md:grid-cols-2">
            <div>
              <label for="macro-tipo" class="form-label">Tipo de material *</label>
              <input id="macro-tipo" v-model="form.tipoMaterial" list="macro-tipos" class="form-control" maxlength="120"
                     :aria-invalid="erros.tipoMaterial ? 'true' : undefined" autocomplete="off" />
              <datalist id="macro-tipos">
                <option v-for="tipo in sugestoesTipo" :key="tipo" :value="tipo" />
              </datalist>
              <p v-if="erros.tipoMaterial" class="mt-1 text-sm text-paper-danger-strong">{{ erros.tipoMaterial }}</p>
            </div>
            <div class="grid grid-cols-2 gap-3">
              <div>
                <label for="macro-peso" class="form-label">Peso (g)</label>
                <input id="macro-peso" v-model.number="form.pesoGramas" type="number" min="0" step="0.1" class="form-control" />
              </div>
              <div>
                <label for="macro-medidas" class="form-label">Medidas</label>
                <input id="macro-medidas" v-model="form.medidas" class="form-control" placeholder="ex.: 2,0 x 1,0 x 0,5 cm" maxlength="500" />
              </div>
            </div>
            <fieldset>
              <legend class="form-label">Sobra em fixador *</legend>
              <div class="flex gap-4">
                <label v-for="opcao in opcoesSobra" :key="String(opcao.valor)" class="inline-flex items-center gap-2">
                  <input v-model="form.sobraEmFixador" type="radio" name="macro-sobra" :value="opcao.valor" class="focus-ring" /> {{ opcao.rotulo }}
                </label>
              </div>
              <p v-if="erros.sobraEmFixador" class="mt-1 text-sm text-paper-danger-strong">{{ erros.sobraEmFixador }}</p>
            </fieldset>
            <fieldset>
              <legend class="form-label">Rota de processamento *</legend>
              <div class="flex gap-4">
                <label v-for="opcao in opcoesRota" :key="opcao.valor" class="inline-flex items-center gap-2">
                  <input v-model="form.rotaProcessamento" type="radio" name="macro-rota" :value="opcao.valor" class="focus-ring" /> {{ opcao.rotulo }}
                </label>
              </div>
              <p v-if="erros.rotaProcessamento" class="mt-1 text-sm text-paper-danger-strong">{{ erros.rotaProcessamento }}</p>
            </fieldset>
          </div>
        </Card>

        <Card>
          <h3 class="text-lg font-bold text-gray-800">Descrição macroscópica por amostra *</h3>
          <p class="text-sm text-gray-500">Confira o número e a descrição do AGHU de cada amostra antes de descrever.</p>
          <div v-for="(amostra, indice) in bancada.amostras" :key="amostra.codigoAmostra" class="mt-4 grid gap-3 md:grid-cols-[14rem_1fr]">
            <div class="rounded-md border border-gray-200 bg-gray-50 p-3">
              <p class="text-lg font-bold text-gray-800">Amostra {{ amostra.numeroAmostra }}</p>
              <p class="text-sm text-gray-600">{{ amostra.descricaoMaterial || 'Sem descrição no AGHU' }}</p>
            </div>
            <div>
              <div v-if="mascaras.length" class="mb-1 flex justify-end">
                <Button size="sm" variant="secondary" @click="amostraMascara = amostra">Usar máscara</Button>
              </div>
              <label :for="`macro-amostra-${indice}`" class="sr-only">Descrição macroscópica da {{ rotuloAmostra(amostra) }}</label>
              <textarea :id="`macro-amostra-${indice}`" v-model="form.textos[amostra.codigoAmostra]" rows="4" class="form-control"
                        :aria-invalid="erros.amostras[amostra.codigoAmostra] ? 'true' : undefined" />
              <p v-if="erros.amostras[amostra.codigoAmostra]" class="mt-1 text-sm text-paper-danger-strong">
                {{ erros.amostras[amostra.codigoAmostra] }}
              </p>
            </div>
          </div>
        </Card>

        <AplicarMascaraModal
          :show="!!amostraMascara"
          :rotulo="amostraMascara ? rotuloAmostra(amostraMascara) : ''"
          :mascaras="mascaras"
          :tipo-material="form.tipoMaterial"
          :texto-atual="amostraMascara ? form.textos[amostraMascara.codigoAmostra] ?? '' : ''"
          @close="amostraMascara = null"
          @aplicar="aplicarMascara"
        />

        <ClivagemMacroscopia
          :numero-interno="bancada.caso.numeroInterno"
          :amostras="bancada.amostras"
          :cassetes="bancada.cassetes"
          :catalogo="bancada.catalogoColoracoes"
          :justificativas-disponiveis="bancada.justificativasSemCassete"
          :justificativas="form.justificativas"
          :erros="erros.clivagem"
          :editavel="bancada.editavel"
          :marcar-pendencias="tentouConcluir"
          @justificar="(codigo, valor) => { form.justificativas[codigo] = valor; erros.clivagem[codigo] = ''; }"
        />

        <Card>
          <div class="flex flex-wrap items-center gap-2">
            <h3 class="text-lg font-bold text-gray-800">Texto do laudo</h3>
            <span class="text-sm text-gray-500">Gerado a partir das descrições; ajuste antes de concluir, se necessário.</span>
            <Button v-if="textoEditado" size="sm" variant="secondary" class="ml-auto" @click="textoEditado = false">
              Restaurar texto gerado
            </Button>
          </div>
          <label for="macro-laudo" class="sr-only">Texto do laudo</label>
          <textarea id="macro-laudo" :value="textoLaudo" rows="8" class="form-control mt-3 font-mono text-sm"
                    @input="editarLaudo(($event.target as HTMLTextAreaElement).value)" />
        </Card>

        <Alert v-if="erroAcao" variant="danger">{{ erroAcao }}</Alert>

        <div class="flex flex-wrap justify-end gap-3">
          <span v-if="bancada.registro" class="mr-auto self-center text-sm text-gray-500">
            Rascunho v{{ bancada.registro.versao }} · {{ bancada.registro.responsavel.nome }} · {{ formatarDataHora(bancada.registro.atualizadoEm) }}
          </span>
          <Button variant="secondary" :loading="salvando" @click="salvar">Salvar rascunho</Button>
          <Button v-if="authStore.hasPermission('macroscopia:concluir')" :loading="concluindo" @click="concluir">
            Concluir e encaminhar
          </Button>
        </div>
      </form>

      <Alert v-else-if="!concluido && bancada.ocorrencia?.status !== 'PENDENTE'" variant="warning">
        O caso não está disponível para registro na Macroscopia (situação: {{ STATUS_CASO[bancada.caso.status]?.rotulo ?? bancada.caso.status }}).
      </Alert>
    </template>

    <!-- Impressão do laudo (A4); usa o #print-root do CSS global de impressão -->
    <teleport to="body">
      <div v-if="imprimindo && bancada?.registro" id="print-root" class="fixed inset-0 z-50 flex flex-col bg-gray-600/95" role="dialog" aria-modal="true" aria-label="Impressão do laudo da macroscopia">
        <div class="no-print flex items-center justify-between bg-white px-6 py-3 shadow">
          <p class="font-bold text-gray-800">Laudo da macroscopia · {{ bancada.caso.numeroInterno }}</p>
          <div class="flex gap-2">
            <Button variant="secondary" @click="imprimindo = false">Fechar</Button>
            <Button @click="imprimir">Imprimir</Button>
          </div>
        </div>
        <div class="print-area flex-1 overflow-auto p-8">
          <div class="mx-auto max-w-[210mm] bg-white p-10 text-sm text-gray-900 shadow-lg">
            <p class="text-xs uppercase tracking-wide text-gray-500">Serviço de Anatomia Patológica · HC-UFPE</p>
            <h1 class="mt-1 text-xl font-bold">Laudo da macroscopia · {{ bancada.caso.numeroInterno }}</h1>
            <p class="mt-2">
              {{ bancada.caso.solicitacao.nomePaciente }} · Prontuário {{ bancada.caso.solicitacao.prontuario }} ·
              Solicitação AGHU {{ bancada.caso.solicitacao.codigoSolicitacao }}
            </p>
            <pre class="mt-6 whitespace-pre-wrap font-sans text-sm leading-relaxed">{{ textoLaudoVigente }}</pre>
            <p class="mt-10 border-t border-gray-300 pt-2">
              Responsável: {{ bancada.registro.responsavel.nome }} · {{ formatarDataHora(bancada.registro.registradoEm) }}
            </p>
          </div>
        </div>
      </div>
    </teleport>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import { z } from 'zod';
import { ArrowLeftIcon } from '@heroicons/vue/24/outline';
import Alert from '../../components/Alert.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import LoadingIndicator from '../../components/LoadingIndicator.vue';
import CabecalhoBancada from '../../components/ap/bancada/CabecalhoBancada.vue';
import ClivagemMacroscopia from '../../components/ap/macroscopia/ClivagemMacroscopia.vue';
import NaoConformidadeBancada from '../../components/ap/macroscopia/NaoConformidadeBancada.vue';
import CorrecaoLaudoModal from '../../components/ap/laudo/CorrecaoLaudoModal.vue';
import AplicarMascaraModal from '../../components/ap/macroscopia/AplicarMascaraModal.vue';
import { temLacunaPendente } from '../../helpers/mascaras';
import HistoricoLaudoMacroscopico from '../../components/ap/laudo/HistoricoLaudoMacroscopico.vue';
import { STATUS_CASO } from '../../constants/ap';
import { formatarDataHora } from '../../helpers/formato';
import { resumoClivagemAmostra, rotuloAmostra, textoConsolidado } from '../../helpers/laudoMacroscopia';
import { mascaraService, mensagemDeErro, ServiceError } from '../../services/ap';
import { useAuthStore } from '../../stores/auth';
import { useMacroscopiaStore } from '../../stores/macroscopia';
import type { AmostraMacroscopia, JustificativaSemCassete, MascaraTexto, RegistroMacroscopiaInput, ResultadoNaoConformidadeMacroscopia, RotaProcessamento } from '../../types/ap';

const props = defineProps<{ numero: string }>();

const store = useMacroscopiaStore();
const authStore = useAuthStore();
const toast = useToast();

const carregando = ref(false);
const erroCarga = ref<string | null>(null);
const erroAcao = ref<string | null>(null);
const conflito = ref<string | null>(null);
const salvando = ref(false);
const concluindo = ref(false);
const assumindo = ref(false);
const imprimindo = ref(false);
const textoEditado = ref(false);
const textoManual = ref('');
/** Depois da 1ª tentativa de concluir, os cassetes sem fragmentos ficam destacados. */
const tentouConcluir = ref(false);
const ncAberta = ref(false);
const corrigindo = ref(false);
/** Máscaras ativas para o seletor de cada amostra (M8); sem máscara cadastrada, o botão não aparece. */
const mascaras = ref<MascaraTexto[]>([]);
const amostraMascara = ref<AmostraMacroscopia | null>(null);

function aplicarMascara(texto: string, mascaraId: number): void {
  const codigo = amostraMascara.value!.codigoAmostra;
  form.textos[codigo] = texto;
  form.mascaras[codigo] = mascaraId;
  erros.amostras[codigo] = '';
  amostraMascara.value = null;
}

async function carregarMascaras(): Promise<void> {
  try {
    mascaras.value = await mascaraService.listarAtivas();
  } catch {
    mascaras.value = [];
  }
}
/** Copiar e imprimir usam a versão vigente do laudo (add-macroscopy-report). */
const laudoVigente = computed(() => [...(bancada.value?.laudos ?? [])].reverse().find((item) => item.status === 'CONCLUIDO') ?? null);
const textoLaudoVigente = computed(() => laudoVigente.value?.texto ?? bancada.value?.registro?.descricaoMacroscopica ?? '');

function aposCorrecao(): void {
  corrigindo.value = false;
  toast.success(`Laudo corrigido: versão ${laudoVigente.value?.versao} vigente.`);
}
const router = useRouter();

/** O caso sai da bancada: volta à fila com o desfecho informado. */
async function aposNaoConformidade(resultado: ResultadoNaoConformidadeMacroscopia): Promise<void> {
  ncAberta.value = false;
  toast.success(resultado.desfecho === 'CANCELAR_EXAME'
    ? `Exame ${resultado.caso.numeroInterno} cancelado. A Recepção deve abrir nova solicitação.`
    : `Caso ${resultado.caso.numeroInterno} devolvido à Recepção.`);
  await router.push('/macroscopia');
}

const bancada = computed(() => store.bancada);
const concluido = computed(() => bancada.value?.registro?.situacao === 'CONCLUIDO');

/** Termos frequentes da planilha HC2; a entrada continua livre (autocompletar). */
const sugestoesTipo = ['Pele', 'Biópsia gástrica', 'Biópsia de cólon', 'Vesícula biliar', 'Apêndice cecal', 'Útero', 'Colo uterino', 'Mama', 'Próstata', 'Tireoide', 'Linfonodo'];
const opcoesSobra = [{ valor: true, rotulo: 'Sim' }, { valor: false, rotulo: 'Não' }];
const opcoesRota: { valor: RotaProcessamento; rotulo: string }[] = [
  { valor: 'HISTOTECNICO', rotulo: 'Histotécnico' },
  { valor: 'MANUAL', rotulo: 'Manual' },
];

const form = reactive({
  tipoMaterial: '',
  pesoGramas: null as number | null,
  medidas: '',
  sobraEmFixador: null as boolean | null,
  rotaProcessamento: null as RotaProcessamento | null,
  textos: {} as Record<string, string>,
  justificativas: {} as Record<string, JustificativaSemCassete | null>,
  /** Máscara aplicada por amostra (só referência; o texto é copiado). */
  mascaras: {} as Record<string, number | null>,
});
const erros = reactive({
  tipoMaterial: '',
  sobraEmFixador: '',
  rotaProcessamento: '',
  amostras: {} as Record<string, string>,
  clivagem: {} as Record<string, string>,
});

const nomesColoracoes = computed(() => Object.fromEntries((bancada.value?.catalogoColoracoes ?? []).map((c) => [c.codigo, c.nome])));
const cassetesDa = (codigoAmostra: string) => (bancada.value?.cassetes ?? []).filter((c) => c.codigoAmostra === codigoAmostra);

/** Mesmo texto que o backend grava na conclusão, com os cassetes (ou a justificativa) de cada amostra. */
const textoGerado = computed(() =>
  bancada.value
    ? textoConsolidado(
        bancada.value.caso.numeroInterno,
        bancada.value.amostras.map((a) => ({
          ...a,
          texto: form.textos[a.codigoAmostra] ?? '',
          clivagem: resumoClivagemAmostra(cassetesDa(a.codigoAmostra), form.justificativas[a.codigoAmostra], nomesColoracoes.value),
        })),
      )
    : '',
);
const textoLaudo = computed(() => (textoEditado.value ? textoManual.value : textoGerado.value));

function editarLaudo(valor: string): void {
  textoManual.value = valor;
  textoEditado.value = true;
}

/** Copia o registro salvo para o formulário. */
function preencher(): void {
  const registro = bancada.value?.registro;
  form.tipoMaterial = registro?.tipoMaterial ?? '';
  form.pesoGramas = registro?.pesoGramas ?? null;
  form.medidas = registro?.medidas ?? '';
  form.sobraEmFixador = registro?.sobraEmFixador ?? null;
  form.rotaProcessamento = registro?.rotaProcessamento ?? null;
  form.textos = Object.fromEntries(
    (bancada.value?.amostras ?? []).map((amostra) => [
      amostra.codigoAmostra,
      registro?.descricoesAmostras.find((item) => item.codigoAmostra === amostra.codigoAmostra)?.texto ?? '',
    ]),
  );
  form.justificativas = Object.fromEntries(
    (bancada.value?.amostras ?? []).map((amostra) => [
      amostra.codigoAmostra,
      registro?.descricoesAmostras.find((item) => item.codigoAmostra === amostra.codigoAmostra)?.justificativaSemCassete ?? null,
    ]),
  );
  form.mascaras = Object.fromEntries(
    (bancada.value?.amostras ?? []).map((amostra) => [
      amostra.codigoAmostra,
      registro?.descricoesAmostras.find((item) => item.codigoAmostra === amostra.codigoAmostra)?.mascaraTextoId ?? null,
    ]),
  );
  textoEditado.value = false;
  tentouConcluir.value = false;
}

async function recarregar(): Promise<void> {
  carregando.value = true;
  erroCarga.value = null;
  erroAcao.value = null;
  conflito.value = null;
  // Não mostra, nem por um instante, a bancada de outro caso aberta antes.
  if (store.bancada?.caso.numeroInterno !== props.numero.trim().toUpperCase()) store.bancada = null;
  try {
    await store.abrirBancada(props.numero);
    preencher();
  } catch (erro) {
    erroCarga.value = mensagemDeErro(erro);
  } finally {
    carregando.value = false;
  }
}

function entrada(): RegistroMacroscopiaInput {
  return {
    numeroInterno: bancada.value!.caso.numeroInterno,
    versao: bancada.value!.registro?.versao ?? 0,
    tipoMaterial: form.tipoMaterial.trim() || null,
    descricoesAmostras: Object.entries(form.textos).map(([codigoAmostra, texto]) => ({
      codigoAmostra,
      texto,
      justificativaSemCassete: form.justificativas[codigoAmostra] ?? null,
      mascaraTextoId: form.mascaras[codigoAmostra] ?? null,
    })),
    sobraEmFixador: form.sobraEmFixador,
    pesoGramas: typeof form.pesoGramas === 'number' && !Number.isNaN(form.pesoGramas) ? form.pesoGramas : null,
    medidas: form.medidas.trim() || null,
    rotaProcessamento: form.rotaProcessamento,
  };
}

/** Espelha a validação da conclusão no backend (que continua sendo a autoritativa). */
const esquemaConclusao = z.object({
  tipoMaterial: z.string({ invalid_type_error: 'Informe o tipo de material.' }).min(1, 'Informe o tipo de material.'),
  sobraEmFixador: z.boolean({ invalid_type_error: 'Informe se há sobra em fixador.' }),
  rotaProcessamento: z.enum(['HISTOTECNICO', 'MANUAL'], { invalid_type_error: 'Informe a rota de processamento.' }),
});

function validarConclusao(): boolean {
  const resultado = esquemaConclusao.safeParse(entrada());
  const campos = resultado.success ? {} : resultado.error.flatten().fieldErrors;
  erros.tipoMaterial = campos.tipoMaterial?.[0] ?? '';
  erros.sobraEmFixador = campos.sobraEmFixador?.[0] ?? '';
  erros.rotaProcessamento = campos.rotaProcessamento?.[0] ?? '';
  erros.amostras = Object.fromEntries(
    bancada.value!.amostras.flatMap((amostra) => {
      const texto = form.textos[amostra.codigoAmostra] ?? '';
      if (!texto.trim()) return [[amostra.codigoAmostra, `Descreva a a${rotuloAmostra(amostra).slice(1)}.`]];
      // Máscara (M8): lacuna sem valor continua marcada com {{ }} e impede a conclusão.
      return temLacunaPendente(texto) ? [[amostra.codigoAmostra, 'Preencha as lacunas da máscara marcadas com {{ }}.']] : [];
    }),
  );
  // Clivagem (M5): cada amostra precisa de cassete ou justificativa, e cada cassete, dos fragmentos.
  erros.clivagem = Object.fromEntries(
    bancada.value!.amostras.flatMap((amostra) => {
      const cassetes = cassetesDa(amostra.codigoAmostra);
      if (!cassetes.length && !form.justificativas[amostra.codigoAmostra]) {
        return [[amostra.codigoAmostra, `Registre ao menos um cassete da a${rotuloAmostra(amostra).slice(1)} ou justifique a ausência.`]];
      }
      const semFragmentos = cassetes.filter((c) => !c.fragmentosVarios && !c.quantidadeFragmentos).map((c) => c.rotulo);
      return semFragmentos.length ? [[amostra.codigoAmostra, `Informe os fragmentos ${semFragmentos.length === 1 ? 'do cassete' : 'dos cassetes'} ${semFragmentos.join(', ')}.`]] : [];
    }),
  );
  return resultado.success && Object.keys(erros.amostras).length === 0 && Object.keys(erros.clivagem).length === 0;
}

function tratarErro(erro: unknown): void {
  if (erro instanceof ServiceError && erro.status === 409 && erro.detail.includes('alterado por')) {
    conflito.value = erro.detail;
  } else {
    erroAcao.value = mensagemDeErro(erro);
  }
}

async function salvar(): Promise<void> {
  erroAcao.value = null;
  salvando.value = true;
  try {
    await store.salvarRascunho(entrada());
    toast.success('Rascunho salvo.');
  } catch (erro) {
    tratarErro(erro);
  } finally {
    salvando.value = false;
  }
}

async function concluir(): Promise<void> {
  erroAcao.value = null;
  tentouConcluir.value = true;
  if (!validarConclusao()) {
    erroAcao.value = 'Preencha os campos obrigatórios destacados antes de concluir.';
    return;
  }
  concluindo.value = true;
  try {
    await store.concluir({ ...entrada(), textoLaudo: textoLaudo.value });
    toast.success(`Macroscopia de ${props.numero} concluída. Caso encaminhado ao Processamento técnico.`);
  } catch (erro) {
    tratarErro(erro);
  } finally {
    concluindo.value = false;
  }
}

async function assumir(): Promise<void> {
  assumindo.value = true;
  try {
    await store.registrarChegada(props.numero);
    await recarregar();
  } catch (erro) {
    erroAcao.value = mensagemDeErro(erro);
  } finally {
    assumindo.value = false;
  }
}

async function copiar(): Promise<void> {
  try {
    await navigator.clipboard.writeText(textoLaudoVigente.value);
    toast.success('Texto do laudo copiado.');
  } catch {
    toast.error('Não foi possível copiar. Selecione o texto e copie manualmente.');
  }
}

function imprimir(): void {
  window.print();
}

watch(() => props.numero, recarregar, { immediate: true });
void carregarMascaras();
</script>
