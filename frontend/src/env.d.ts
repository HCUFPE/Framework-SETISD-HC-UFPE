/// <reference types="vite/client" />

// Permite importar componentes .vue escritos em JavaScript (sem lang="ts") a partir de arquivos TS.
declare module '*.vue' {
  import type { DefineComponent } from 'vue';
  const component: DefineComponent<object, object, any>;
  export default component;
}
