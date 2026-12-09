<template>
  <div class="w-full max-w-md">
    <Card>
      <template #header>
        <h1 class="text-xl font-semibold text-center">Login</h1>
      </template>
      <form @submit.prevent="handleLogin">
        <div class="mb-4">
          <label class="block text-sm font-bold mb-2" for="username">
            Usuário
          </label>
          <select v-if="authStore.mockEnabled" v-model="username" class="form-control" id="username">
            <option v-for="mockUser in authStore.mockUsers" :key="mockUser.username" :value="mockUser.username">
              {{ mockUser.displayName }}<template v-if="mockUser.profiles.length"> — {{ mockUser.profiles.join(', ') }}</template>
            </option>
          </select>
          <input v-else v-model="username" class="form-control" id="username" type="text" autocomplete="username" placeholder="Identificador institucional">
        </div>
        <div class="mb-6">
          <label class="block text-sm font-bold mb-2" for="password">
            Senha
          </label>
          <div class="relative">
            <input v-model="password" class="form-control pr-10" id="password" :type="passwordFieldType" autocomplete="current-password" :placeholder="authStore.mockEnabled ? 'Senha de desenvolvimento: demo' : 'Senha'">
            <button
              type="button"
              :aria-label="passwordFieldType === 'password' ? 'Mostrar senha' : 'Ocultar senha'"
              @click="togglePasswordVisibility"
              class="focus-ring absolute inset-y-0 right-0 px-3 flex items-center rounded-r text-gray-500 hover:text-gray-800 hover:bg-gray-100 active:bg-gray-200 transition-colors"
            >
              <component :is="passwordFieldType === 'password' ? EyeIcon : EyeSlashIcon" class="h-5 w-5" />
            </button>
          </div>
        </div>
        <div class="mb-6">
          <label class="flex items-center">
            <input type="checkbox" v-model="rememberMe" class="form-checkbox h-5 w-5 text-orange-600">
            <span class="ml-2 text-sm">Lembrar de mim</span>
          </label>
        </div>
        <div class="flex items-center justify-center space-x-4">
          <Button type="button" variant="secondary" @click="clearForm" class="w-1/2">
            <template #icon>
              <XCircleIcon class="h-5 w-5" />
            </template>
            Limpar
          </Button>
          <Button type="submit" variant="primary" :disabled="loading" class="w-1/2">
            <template #icon>
              <ArrowRightOnRectangleIcon class="h-5 w-5" />
            </template>
            Entrar
          </Button>
        </div>
      </form>
    </Card>
    <div v-if="error" class="mt-4 bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative" role="alert">
      <strong class="font-bold">Erro: </strong>
      <span class="block sm:inline">{{ error }}</span>
    </div>

    <!-- Rodapé de Versão -->
    <div class="mt-6 text-center text-xs text-gray-400 space-y-1">
      <p class="font-semibold text-gray-300">{{ HOSPITAL_NAME }}</p>
      <p class="text-gray-400">{{ DEPARTMENT_NAME }} | Versão {{ APP_VERSION }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import Card from '../components/Card.vue';
import Button from '../components/Button.vue';
import { ArrowRightOnRectangleIcon, EyeIcon, EyeSlashIcon, XCircleIcon } from '@heroicons/vue/24/outline';
import { APP_VERSION, HOSPITAL_NAME, DEPARTMENT_NAME } from '../config/version';
import { rotaInicialPorPermissoes } from '../helpers/rotas';

const username = ref('recepcionista');
const password = ref('demo');
const rememberMe = ref(false);
const error = ref('');
const loading = ref(false);
const passwordVisible = ref(false);

const router = useRouter();
const authStore = useAuthStore();

onMounted(async () => {
  try {
    await authStore.loadAuthOptions();
    const recepcionista = authStore.mockUsers.find((mockUser) => mockUser.username === 'recepcionista');
    if (recepcionista) username.value = recepcionista.username;
  } catch {
    authStore.mockEnabled = false;
  }
});

const passwordFieldType = computed(() => passwordVisible.value ? 'text' : 'password');

const togglePasswordVisibility = () => {
  passwordVisible.value = !passwordVisible.value;
};

const clearForm = () => {
  username.value = '';
  password.value = '';
  rememberMe.value = false;
  error.value = '';
};

const handleLogin = async () => {
  loading.value = true;
  error.value = '';
  try {
    await authStore.login(username.value, password.value, rememberMe.value);
    await router.push(rotaInicialPorPermissoes(authStore.hasPermission));
  } catch (e: any) {
    error.value = e.response?.data?.detail || e.message || 'An unknown error occurred';
  } finally {
    loading.value = false;
  }
};
</script>
