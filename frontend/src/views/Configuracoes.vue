<template>
  <div class="space-y-4">
    <p v-if="erro" class="px-4 py-3 rounded-md border border-red-200 bg-red-50 text-sm text-red-800" data-testid="erro-administracao">{{ erro }}</p>

    <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
      <!-- Usuários e perfis (RF002) -->
      <section v-if="authStore.isAdmin" class="lg:col-span-7 px-4 py-4 bg-white shadow-paper rounded-lg overflow-x-auto" data-testid="usuarios-e-perfis">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h2 class="text-base font-bold text-gray-900">Usuários e perfis</h2>
          <form class="flex items-center gap-2" @submit.prevent="buscarNoAd">
            <input
              v-model="termoAd"
              type="text"
              maxlength="80"
              placeholder="Buscar no AD por nome"
              class="form-control w-56"
              data-testid="busca-ad"
            >
            <button
              type="submit"
              class="px-4 py-2 rounded bg-paper-primary text-sm font-bold text-white hover:bg-paper-primary-hover disabled:opacity-60"
              :disabled="buscandoAd"
            >
              {{ buscandoAd ? 'Buscando...' : 'Adicionar' }}
            </button>
          </form>
        </div>

        <p v-if="carregandoUsuarios && !usuarios.length" class="mt-4 text-sm text-gray-500">Carregando usuários...</p>
        <p v-else-if="!usuarios.length" class="mt-4 text-sm text-gray-500">Nenhum usuário cadastrado. Busque no AD para adicionar.</p>
        <table v-else class="mt-3 w-full text-sm">
          <thead>
            <tr class="text-xs font-semibold tracking-wider text-left text-gray-500 uppercase bg-gray-50">
              <th class="px-3 py-2">Nome</th>
              <th class="px-3 py-2 whitespace-nowrap">Login (AD)</th>
              <th class="px-3 py-2">Perfil</th>
              <th class="px-3 py-2">Situação</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100">
            <tr v-for="usuario in usuarios" :key="usuario.login" data-testid="linha-usuario">
              <td class="px-3 py-3 font-bold text-gray-900 whitespace-nowrap">{{ usuario.nome }}</td>
              <td class="px-3 py-3 text-gray-700">{{ usuario.login }}</td>
              <td class="px-3 py-2">
                <select
                  :value="usuario.perfil ?? ''"
                  class="form-control !w-36 !py-1.5"
                  :disabled="salvandoLogin === usuario.login"
                  :aria-label="`Perfil de ${usuario.nome}`"
                  @change="alterarPerfil(usuario, ($event.target as HTMLSelectElement).value)"
                >
                  <option v-if="!usuario.perfil" value="" disabled>Sem perfil</option>
                  <option v-for="perfil in perfis" :key="perfil.codigo" :value="perfil.codigo">{{ perfil.rotulo }}</option>
                </select>
              </td>
              <td class="px-3 py-3">
                <button
                  type="button"
                  class="px-2 py-0.5 rounded-full border text-xs font-semibold whitespace-nowrap"
                  :class="usuario.ativo ? 'bg-green-50 border-green-200 text-green-800 hover:bg-green-100' : 'bg-gray-100 border-gray-200 text-gray-700 hover:bg-gray-200'"
                  :title="usuario.ativo ? 'Clique para inativar' : 'Clique para ativar'"
                  :disabled="salvandoLogin === usuario.login"
                  data-testid="situacao-usuario"
                  @click="alternarSituacao(usuario)"
                >
                  {{ usuario.ativo ? 'Ativo' : 'Inativo' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-else class="lg:col-span-7 px-4 py-4 rounded-lg border border-red-200 bg-red-50 text-red-700">
        <h2 class="text-base font-bold">Acesso Restrito</h2>
        <p class="text-sm mt-1">Você precisa de privilégios de administrador para gerenciar usuários e perfis.</p>
      </section>

      <!-- Escala de plantão da congelação -->
      <section class="lg:col-span-5 px-4 py-4 bg-white shadow-paper rounded-lg" data-testid="escala-plantao">
        <h2 class="text-base font-bold text-gray-900">Escala de plantão da congelação</h2>
        <table class="mt-2 w-full text-sm">
          <thead>
            <tr class="text-xs font-semibold tracking-wider text-left text-gray-500 uppercase bg-gray-50">
              <th class="px-3 py-2">Dia</th>
              <th class="px-3 py-2">Residente</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-gray-100">
            <tr v-for="dia in diasEscalados" :key="dia.dia" :class="{ 'bg-cyan-50/60': dia.hoje }">
              <td class="px-3 py-3 font-bold text-gray-900 whitespace-nowrap">{{ dia.rotulo }}</td>
              <td class="px-3 py-3 text-paper-primary-hover">{{ dia.residente_nome }}</td>
            </tr>
            <tr v-if="!diasEscalados.length">
              <td colspan="2" class="px-3 py-3 text-gray-500">Nenhum residente escalado nesta semana.</td>
            </tr>
          </tbody>
        </table>
        <button
          v-if="authStore.isAdmin"
          type="button"
          class="mt-3 px-3 py-2 rounded border border-paper-primary bg-white text-sm font-semibold text-paper-primary-hover hover:bg-cyan-50"
          data-testid="editar-escala"
          @click="abrirEdicaoDaEscala"
        >
          Editar escala
        </button>
      </section>
    </div>

    <!-- Modal: escolher o usuário encontrado no AD e o perfil -->
    <Modal :show="modalAd" @close="fecharModalAd">
      <template #header>Adicionar usuário</template>
      <div class="space-y-4">
        <p v-if="!resultadosAd.length" class="text-sm text-gray-600">
          Nenhum usuário encontrado no Active Directory para “{{ termoBuscado }}”.
        </p>
        <ul v-else class="max-h-64 overflow-y-auto divide-y divide-gray-100 border border-gray-200 rounded-md">
          <li v-for="item in resultadosAd" :key="item.login">
            <label
              class="flex items-start gap-3 px-3 py-2 text-sm"
              :class="item.ja_cadastrado ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer hover:bg-cyan-50'"
            >
              <input v-model="loginEscolhido" type="radio" :value="item.login" :disabled="item.ja_cadastrado" class="mt-1">
              <span>
                <span class="font-bold text-gray-900">{{ item.nome }}</span>
                <span class="text-gray-600"> · {{ item.login }}</span>
                <span class="block text-xs text-gray-500">
                  {{ [item.lotacao, item.email].filter(Boolean).join(' · ') }}
                  <template v-if="item.ja_cadastrado"> · já cadastrado</template>
                </span>
              </span>
            </label>
          </li>
        </ul>

        <div v-if="resultadosAd.length">
          <label for="perfilNovo" class="block mb-1 text-sm text-gray-700">Perfil</label>
          <select id="perfilNovo" v-model="perfilNovo" class="form-control">
            <option v-for="perfil in perfis" :key="perfil.codigo" :value="perfil.codigo">{{ perfil.rotulo }}</option>
          </select>
        </div>

        <p v-if="erroModal" class="px-3 py-2 rounded-md border border-red-200 bg-red-50 text-sm text-red-800">{{ erroModal }}</p>

        <div class="flex justify-end gap-3 pt-3 border-t">
          <Button variant="secondary" type="button" @click="fecharModalAd">Cancelar</Button>
          <Button variant="primary" type="button" :disabled="!loginEscolhido" :loading="salvandoNovo" @click="confirmarNovoUsuario">
            Adicionar
          </Button>
        </div>
      </div>
    </Modal>

    <!-- Modal: edição da escala da semana -->
    <Modal :show="modalEscala" @close="modalEscala = false">
      <template #header>Editar escala de plantão</template>
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <button type="button" class="px-2 py-1 rounded border border-gray-300 text-sm hover:bg-gray-100" @click="mudarSemana(-7)">← Semana anterior</button>
          <span class="text-sm font-semibold text-gray-700">{{ periodoDaEdicao }}</span>
          <button type="button" class="px-2 py-1 rounded border border-gray-300 text-sm hover:bg-gray-100" @click="mudarSemana(7)">Próxima semana →</button>
        </div>

        <p v-if="!residentes.length" class="px-3 py-2 rounded-md border border-amber-200 bg-amber-50 text-sm text-amber-800">
          Nenhum residente ativo. Cadastre um usuário com o perfil Residente para montar a escala.
        </p>

        <table class="w-full text-sm">
          <tbody class="divide-y divide-gray-100">
            <tr v-for="dia in edicao" :key="dia.dia">
              <td class="py-2 pr-3 font-bold text-gray-900 whitespace-nowrap w-28">{{ dia.rotulo }}</td>
              <td class="py-2">
                <select v-model="dia.residente_login" class="form-control" :aria-label="`Residente de ${dia.rotulo}`">
                  <option :value="null">Sem residente</option>
                  <option v-for="residente in residentesDoDia(dia.residente_login)" :key="residente.login" :value="residente.login">
                    {{ residente.nome }}
                  </option>
                </select>
              </td>
            </tr>
          </tbody>
        </table>

        <p v-if="erroModal" class="px-3 py-2 rounded-md border border-red-200 bg-red-50 text-sm text-red-800">{{ erroModal }}</p>

        <div class="flex justify-end gap-3 pt-3 border-t">
          <Button variant="secondary" type="button" @click="modalEscala = false">Cancelar</Button>
          <Button variant="primary" type="button" :loading="salvandoEscala" @click="salvarEscala">Salvar escala</Button>
        </div>
      </div>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import Button from '../components/Button.vue';
import Modal from '../components/Modal.vue';
import {
  administracaoService,
  somarDias,
  type DiaDaEscala,
  type EscalaDePlantao,
  type PerfilDisponivel,
  type UsuarioDoAd,
  type UsuarioPatlog,
} from '../services/administracaoService';
import { useAuthStore } from '../stores/auth';
import { mensagemDeErro } from '../stores/recebimento';

const PERFIL_RESIDENTE = 'RESIDENTE';

const authStore = useAuthStore();

const perfis = ref<PerfilDisponivel[]>([]);
const usuarios = ref<UsuarioPatlog[]>([]);
const escala = ref<EscalaDePlantao | null>(null);
const carregandoUsuarios = ref(false);
const salvandoLogin = ref<string | null>(null);
const erro = ref<string | null>(null);

// Busca no AD e inclusão
const termoAd = ref('');
const termoBuscado = ref('');
const buscandoAd = ref(false);
const modalAd = ref(false);
const resultadosAd = ref<UsuarioDoAd[]>([]);
const loginEscolhido = ref<string | null>(null);
const perfilNovo = ref(PERFIL_RESIDENTE);
const salvandoNovo = ref(false);
const erroModal = ref<string | null>(null);

// Edição da escala
const modalEscala = ref(false);
const edicao = ref<DiaDaEscala[]>([]);
const salvandoEscala = ref(false);

const diasEscalados = computed(() => (escala.value?.dias ?? []).filter((dia) => dia.residente_login));
const residentes = computed(() => usuarios.value.filter((usuario) => usuario.ativo && usuario.perfil === PERFIL_RESIDENTE));
const periodoDaEdicao = computed(() =>
  edicao.value.length ? `${edicao.value[0].rotulo} a ${edicao.value[edicao.value.length - 1].rotulo}` : '',
);

/** Residentes ativos e, se já estiver escalado, o residente atual (mesmo que tenha deixado de ser). */
function residentesDoDia(loginAtual: string | null) {
  if (!loginAtual || residentes.value.some((residente) => residente.login === loginAtual)) return residentes.value;
  const atual = edicao.value.find((dia) => dia.residente_login === loginAtual);
  return [...residentes.value, { login: loginAtual, nome: atual?.residente_nome ?? loginAtual }];
}

async function carregarUsuarios() {
  if (!authStore.isAdmin) return;
  carregandoUsuarios.value = true;
  try {
    usuarios.value = await administracaoService.listarUsuarios();
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar os usuários.');
  } finally {
    carregandoUsuarios.value = false;
  }
}

async function carregarEscala() {
  try {
    escala.value = await administracaoService.obterEscala();
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar a escala de plantão.');
  }
}

function substituirUsuario(atualizado: UsuarioPatlog) {
  usuarios.value = usuarios.value.map((usuario) => (usuario.login === atualizado.login ? atualizado : usuario));
}

async function alterarPerfil(usuario: UsuarioPatlog, perfil: string) {
  if (!perfil || perfil === usuario.perfil) return;
  salvandoLogin.value = usuario.login;
  erro.value = null;
  try {
    substituirUsuario(await administracaoService.alterarPerfil(usuario.login, perfil));
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível alterar o perfil.');
    usuarios.value = [...usuarios.value]; // Volta o select ao valor gravado.
  } finally {
    salvandoLogin.value = null;
  }
}

async function alternarSituacao(usuario: UsuarioPatlog) {
  const acao = usuario.ativo ? 'inativar' : 'ativar';
  if (!window.confirm(`Deseja ${acao} o acesso de ${usuario.nome} ao PATLOG?`)) return;
  salvandoLogin.value = usuario.login;
  erro.value = null;
  try {
    substituirUsuario(await administracaoService.alterarSituacao(usuario.login, !usuario.ativo));
  } catch (falha) {
    erro.value = mensagemDeErro(falha, `Não foi possível ${acao} o usuário.`);
  } finally {
    salvandoLogin.value = null;
  }
}

async function buscarNoAd() {
  const termo = termoAd.value.trim();
  if (termo.length < 3) {
    erro.value = 'Informe ao menos 3 letras do nome para buscar no AD.';
    return;
  }
  buscandoAd.value = true;
  erro.value = null;
  try {
    resultadosAd.value = await administracaoService.buscarNoAd(termo);
    termoBuscado.value = termo;
    loginEscolhido.value = resultadosAd.value.find((item) => !item.ja_cadastrado)?.login ?? null;
    perfilNovo.value = PERFIL_RESIDENTE;
    erroModal.value = null;
    modalAd.value = true;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível consultar o Active Directory.');
  } finally {
    buscandoAd.value = false;
  }
}

function fecharModalAd() {
  modalAd.value = false;
  resultadosAd.value = [];
  loginEscolhido.value = null;
}

async function confirmarNovoUsuario() {
  if (!loginEscolhido.value) return;
  salvandoNovo.value = true;
  erroModal.value = null;
  try {
    const criado = await administracaoService.adicionarUsuario(loginEscolhido.value, perfilNovo.value);
    usuarios.value = [...usuarios.value, criado].sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
    termoAd.value = '';
    fecharModalAd();
  } catch (falha) {
    erroModal.value = mensagemDeErro(falha, 'Não foi possível adicionar o usuário.');
  } finally {
    salvandoNovo.value = false;
  }
}

async function carregarSemanaDaEdicao(inicio?: string) {
  const semana = await administracaoService.obterEscala(inicio, 7);
  edicao.value = semana.dias.map((dia) => ({ ...dia }));
}

async function abrirEdicaoDaEscala() {
  erroModal.value = null;
  try {
    await carregarSemanaDaEdicao(escala.value?.inicio);
    modalEscala.value = true;
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível abrir a escala.');
  }
}

async function mudarSemana(deslocamento: number) {
  if (!edicao.value.length) return;
  try {
    await carregarSemanaDaEdicao(somarDias(edicao.value[0].dia, deslocamento));
  } catch (falha) {
    erroModal.value = mensagemDeErro(falha, 'Não foi possível carregar a semana.');
  }
}

async function salvarEscala() {
  salvandoEscala.value = true;
  erroModal.value = null;
  try {
    await administracaoService.salvarEscala(
      edicao.value.map((dia) => ({ dia: dia.dia, residente_login: dia.residente_login })),
    );
    modalEscala.value = false;
    await carregarEscala();
  } catch (falha) {
    erroModal.value = mensagemDeErro(falha, 'Não foi possível salvar a escala.');
  } finally {
    salvandoEscala.value = false;
  }
}

onMounted(async () => {
  if (!authStore.user) await authStore.fetchUser?.();
  try {
    perfis.value = await administracaoService.listarPerfis();
  } catch {
    perfis.value = [];
  }
  await Promise.all([carregarUsuarios(), carregarEscala()]);
});
</script>
