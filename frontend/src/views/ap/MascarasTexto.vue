<template>
  <div class="space-y-4">
    <p class="text-sm text-gray-600">
      Textos pré-preenchidos da macroscopia por tipo de material. Use <code v-text="EXEMPLO_DIGITAR" /> para um campo a digitar e
      <code v-text="EXEMPLO_ESCOLHER" /> para uma escolha. Editar uma máscara não altera registros que já a usaram.
    </p>

    <Card>
      <div class="flex flex-wrap items-end gap-3">
        <div class="min-w-[14rem] flex-1">
          <label for="mascaras-busca" class="form-label">Buscar por nome ou tipo de material</label>
          <input id="mascaras-busca" v-model="busca" class="form-control" autocomplete="off" />
        </div>
        <!-- Mesma altura do campo de busca, para a caixa ficar centrada na linha do campo. -->
        <label class="inline-flex h-[2.375rem] items-center gap-2 text-sm">
          <input v-model="mostrarInativas" type="checkbox" class="focus-ring" /> Mostrar desativadas
        </label>
        <Button @click="abrir(null)">Nova máscara</Button>
      </div>

      <LoadingIndicator v-if="carregando" class="mt-4" />
      <Alert v-else-if="erroCarga" variant="danger" class="mt-4">{{ erroCarga }}</Alert>
      <p v-else-if="visiveis.length === 0" class="mt-4 text-sm text-gray-500">
        Nenhuma máscara cadastrada. Os textos-padrão serão definidos pela equipe do SAP.
      </p>
      <ul v-else class="mt-4 divide-y divide-gray-100">
        <li v-for="item in visiveis" :key="item.id" class="flex flex-wrap items-start gap-3 py-3">
          <div class="min-w-0 flex-1">
            <p class="font-bold text-gray-800">
              {{ item.nome }}
              <Badge v-if="!item.ativo" size="sm" class="ml-2">Desativada</Badge>
            </p>
            <p class="text-sm text-gray-600">{{ item.tipoMaterial }} · {{ item.lacunas.length }} {{ item.lacunas.length === 1 ? 'lacuna' : 'lacunas' }}</p>
            <p class="mt-1 line-clamp-2 text-sm text-gray-500">{{ item.texto }}</p>
            <p class="mt-1 text-xs text-gray-400">Alterada por {{ item.atualizadoPor.nome }} · {{ formatarDataHora(item.atualizadoEm) }}</p>
          </div>
          <div class="flex gap-2">
            <Button v-if="item.ativo" size="sm" variant="secondary" @click="abrir(item)">Editar</Button>
            <Button size="sm" variant="secondary" @click="alternar(item)">{{ item.ativo ? 'Desativar' : 'Reativar' }}</Button>
          </div>
        </li>
      </ul>
    </Card>

    <Modal :show="editando" size="xl" :close-on-backdrop="false" @close="fechar">
      <template #header>{{ atual ? `Editar máscara · ${atual.nome}` : 'Nova máscara' }}</template>
      <form id="form-mascara" class="space-y-4" novalidate @submit.prevent="salvar">
        <div class="grid gap-3 md:grid-cols-2">
          <div>
            <label for="mascara-nome" class="form-label">Nome *</label>
            <input id="mascara-nome" v-model="form.nome" class="form-control" maxlength="120" />
          </div>
          <div>
            <label for="mascara-tipo" class="form-label">Tipo de material *</label>
            <input id="mascara-tipo" v-model="form.tipoMaterial" class="form-control" maxlength="120" />
          </div>
        </div>
        <div>
          <label for="mascara-texto" class="form-label">Texto *</label>
          <textarea id="mascara-texto" v-model="form.texto" rows="8" class="form-control font-mono text-sm" maxlength="20000" />
        </div>
        <div class="rounded-md border border-gray-200 bg-gray-50 p-3 text-sm" aria-live="polite">
          <p class="font-bold text-gray-700">Pré-visualização dos campos</p>
          <p v-for="aviso in avisos" :key="aviso" class="mt-1 text-paper-danger-strong">{{ aviso }}</p>
          <p v-if="!avisos.length && !previa.length" class="mt-1 text-gray-500">Sem lacunas: o texto é aplicado como está.</p>
          <ul v-else-if="!avisos.length" class="mt-1 list-disc pl-5 text-gray-700">
            <li v-for="lacuna in previa" :key="lacuna.nome">
              {{ lacuna.nome }}: {{ lacuna.opcoes.length ? `escolher entre ${lacuna.opcoes.join(', ')}` : 'digitar' }}
            </li>
          </ul>
        </div>
        <Alert v-if="erroForm" variant="danger">{{ erroForm }}</Alert>
      </form>
      <template #footer>
        <Button variant="secondary" :disabled="salvando" @click="fechar">Voltar</Button>
        <Button type="submit" form="form-mascara" :loading="salvando">Salvar</Button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { useToast } from 'vue-toastification';
import Alert from '../../components/Alert.vue';
import Badge from '../../components/Badge.vue';
import Button from '../../components/Button.vue';
import Card from '../../components/Card.vue';
import LoadingIndicator from '../../components/LoadingIndicator.vue';
import Modal from '../../components/Modal.vue';
import { useResponsavel } from '../../composables/useResponsavel';
import { formatarDataHora } from '../../helpers/formato';
import { errosMarcacao, lacunas } from '../../helpers/mascaras';
import { mascaraService, mensagemDeErro } from '../../services/ap';
import type { MascaraTexto } from '../../types/ap';

/** Cadastro de máscaras pela coordenação do SAP (04/12), com auditoria CONFIGURACAO. */
const EXEMPLO_DIGITAR = '{{tamanho}}';
const EXEMPLO_ESCOLHER = '{{tecido: pele | mucosa}}';
const toast = useToast();
const responsavel = useResponsavel();
const mascaras = ref<MascaraTexto[]>([]);
const carregando = ref(true);
const erroCarga = ref<string | null>(null);
const busca = ref('');
const mostrarInativas = ref(false);
const editando = ref(false);
const atual = ref<MascaraTexto | null>(null);
const form = reactive({ nome: '', tipoMaterial: '', texto: '' });
const salvando = ref(false);
const erroForm = ref<string | null>(null);

const visiveis = computed(() => {
  const termo = busca.value.trim().toLowerCase();
  return mascaras.value.filter((item) => (mostrarInativas.value || item.ativo)
    && (!termo || item.nome.toLowerCase().includes(termo) || item.tipoMaterial.toLowerCase().includes(termo)));
});
const avisos = computed(() => errosMarcacao(form.texto));
const previa = computed(() => lacunas(form.texto));

async function carregar(): Promise<void> {
  carregando.value = true;
  erroCarga.value = null;
  try {
    mascaras.value = await mascaraService.listar();
  } catch (erro) {
    erroCarga.value = mensagemDeErro(erro);
  } finally {
    carregando.value = false;
  }
}

function abrir(item: MascaraTexto | null): void {
  atual.value = item;
  Object.assign(form, { nome: item?.nome ?? '', tipoMaterial: item?.tipoMaterial ?? '', texto: item?.texto ?? '' });
  erroForm.value = null;
  editando.value = true;
}

function fechar(): void {
  if (!salvando.value) editando.value = false;
}

async function salvar(): Promise<void> {
  if (!form.nome.trim() || !form.tipoMaterial.trim() || !form.texto.trim()) {
    erroForm.value = 'Informe o nome, o tipo de material e o texto da máscara.';
    return;
  }
  if (avisos.value.length) {
    erroForm.value = 'Corrija as lacunas indicadas na pré-visualização.';
    return;
  }
  salvando.value = true;
  erroForm.value = null;
  try {
    const input = { nome: form.nome, tipoMaterial: form.tipoMaterial, texto: form.texto };
    if (atual.value) await mascaraService.atualizar(atual.value.id, input, responsavel.value);
    else await mascaraService.criar(input, responsavel.value);
    toast.success(atual.value ? 'Máscara atualizada.' : 'Máscara criada.');
    editando.value = false;
    await carregar();
  } catch (erro) {
    erroForm.value = mensagemDeErro(erro);
  } finally {
    salvando.value = false;
  }
}

async function alternar(item: MascaraTexto): Promise<void> {
  try {
    await mascaraService.alterarSituacao(item.id, !item.ativo, responsavel.value);
    toast.success(item.ativo ? `Máscara “${item.nome}” desativada.` : `Máscara “${item.nome}” reativada.`);
    await carregar();
  } catch (erro) {
    toast.error(mensagemDeErro(erro));
  }
}

onMounted(carregar);
</script>
