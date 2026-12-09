<template>
  <div class="mx-auto max-w-xl">
    <Card>
      <div class="space-y-4">
        <div class="flex items-start gap-3">
          <ShieldExclamationIcon class="h-7 w-7 shrink-0 text-paper-warning-strong" aria-hidden="true" />
          <div class="space-y-1">
            <h2 class="text-lg font-bold text-gray-900">Conta sem perfil de setor atribuído</h2>
            <p class="text-sm leading-relaxed text-gray-700">
              A sua conta autenticada ainda não possui perfil de setor atribuído no Sistema AP.
              Procure a Coordenação do Serviço de Anatomia Patológica (SAP) para solicitar a atribuição do seu perfil de acesso.
            </p>
          </div>
        </div>

        <div class="flex justify-end pt-2">
          <Button v-if="authStore.isAuthenticated" variant="secondary" @click="sair">
            Sair
          </Button>
          <Button v-else variant="primary" @click="irParaLogin">
            Ir para o login
          </Button>
        </div>
      </div>
    </Card>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router';
import { ShieldExclamationIcon } from '@heroicons/vue/24/outline';
import Button from '../components/Button.vue';
import Card from '../components/Card.vue';
import { useAuthStore } from '../stores/auth';

const router = useRouter();
const authStore = useAuthStore();

const sair = async () => {
  await authStore.logout();
  await router.push('/login');
};

const irParaLogin = () => {
  router.push('/login');
};
</script>
