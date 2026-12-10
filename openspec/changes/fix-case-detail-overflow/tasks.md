# Tasks

## 1. Abas

- [x] 1.1 Em `Tabs.vue`, medir a faixa (rolagem e `ResizeObserver`) e esmaecer a borda do lado com abas ocultas por máscara, sem depender da cor do fundo.
- [x] 1.2 Exibir setas de rolagem nas extremidades quando houver abas ocultas, desabilitadas na ponta correspondente e fora da ordem de tabulação.
- [x] 1.3 Trazer a aba ativa para a área visível ao montar e ao trocar de aba, respeitando `prefers-reduced-motion`.
- [x] 1.4 Verificar com Playwright, a 1024, 1280 e 1440 px: clique em "Histórico", setas ←/→ (com volta da primeira para a última), Home/End, Tab saindo da faixa para o painel e a galeria `/componentes` sem setas.

## 2. Indicador do fluxo

- [x] 2.1 Em `FluxoCaso.vue`, distribuir as etapas em grade com colunas iguais, calculando o número de colunas pela largura (mínimo de 96 px por etapa) e equilibrando as linhas.
- [x] 2.2 Desenhar o conector entre os centros dos círculos e omiti-lo na última etapa de cada linha.
- [x] 2.3 Verificar com Playwright, a 390, 768, 1024, 1280 e 1440 px, em casos HP com e sem IHQ, CCV, CG, CO, devolvido e cancelado: sem rolagem, sem conector solto ou sobre círculo, linha única a partir de 1024 px e estados corretos (cenário "Caso interrompido").

## 3. Sessão

- [x] 3.1 Em `services/api.ts`, não renovar a sessão nem executar o logout em respostas 401 de `/api/token/refresh` e `/api/login`.
- [x] 3.2 Verificar: abertura sem sessão com uma única chamada de renovação; senha inválida com a mensagem de erro, sem redirecionamento; com "Lembrar de mim", três requisições simultâneas com token inválido geram uma renovação e terminam com 200; recarga com token inválido mantém a sessão; após sair, a tela fica no login.

## 4. Recepção

- [x] 4.1 Em `PassoLeitura.vue`, remover o separador inicial antes da quantidade de amostras e conferir a lista a 1024 e 1440 px.

## 5. Conferência geral

- [x] 5.1 `vue-tsc --noEmit`, build, pytest (220), auditoria (11/11) e migrações ida e volta.
- [x] 5.2 Fluxo HP de ponta a ponta (Macroscopia → Processamento → Fila da Microscopia) e varredura visual de 7 perfis a 1024 e 1440 px, sem rolagem horizontal da página, respostas 4xx ou erros de JavaScript.
