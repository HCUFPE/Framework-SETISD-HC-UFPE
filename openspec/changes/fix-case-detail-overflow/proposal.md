## Why

A conferência do módulo de Macroscopia (PR #10) registrou três falhas anteriores a ele, que permanecem no `master`:

- **Abas fora da área visível:** o detalhe do caso tem doze abas numa faixa com rolagem horizontal. A 1024 px, seis delas ficam fora da área visível (a 1440 px, duas), e nada indica que existam; a barra de rolagem depende do sistema operacional.
- **Indicador do fluxo quebrado:** as etapas têm largura fixa e quebram de linha sem critério. A 1024 px, o conector da última etapa da primeira linha fica solto, e a quebra pode ser lida como separação entre fases.
- **Renovação de sessão repetida:** sem sessão, a resposta 401 de `POST /api/token/refresh` é tratada pelo interceptor como token expirado, que repete a renovação, registra erro no console e executa o logout. O mesmo ocorre com o 401 de `POST /api/login` (credenciais inválidas).

Na mesma conferência, a lista "Para receber" da Recepção exibe um separador solto no início da linha quando os dados da solicitação quebram de linha.

## What Changes

- **Abas (`Tabs.vue`):** quando as abas não cabem na largura, a borda do lado com abas ocultas é esmaecida, setas nas extremidades rolam a faixa com o mouse e a aba ativa é trazida para a área visível ao trocar de aba (clique ou teclado). As setas ficam fora da ordem de tabulação; a navegação por teclado não muda. A rolagem respeita a preferência do sistema por menos animação.
- **Indicador do fluxo (`FluxoCaso.vue`):** as etapas dividem a largura disponível numa única linha. Quando não cabem, quebram em linhas equilibradas (por exemplo, 4 + 3), sem barra de rolagem, e o conector não aparece na última etapa de cada linha. Mantém o requisito "Indicador do fluxo do caso" e a decisão D11 de `fix-reception-flow-feedback`.
- **Sessão (`services/api.ts`):** respostas 401 de `/api/token/refresh` e `/api/login` não disparam renovação nem logout. A renovação dos demais 401 continua igual: uma única chamada, com a fila das requisições simultâneas.
- **Recepção (`PassoLeitura.vue`):** o separador inicial antes da quantidade de amostras é removido.

Fora desta mudança: o botão único "Imprimir" com a escolha entre etiquetas e ficha de trabalho (requisito "Ações do caso ativo"), hoje implementado como dois botões, e o comportamento do "Lembrar de mim" no backend.

## Capabilities

### Modified Capabilities
- `ui-component-library`: o requisito "Abas" passa a tratar a faixa com mais abas que a largura disponível.
- `case-detail`: o requisito "Indicador do fluxo do caso" passa a descrever a linha única e o conector nas quebras.

## Impact

- Código: `frontend/src/components/Tabs.vue`, `frontend/src/components/ap/caso/FluxoCaso.vue`, `frontend/src/services/api.ts` e `frontend/src/components/ap/recepcao/PassoLeitura.vue`.
- Áreas compartilhadas: `Tabs.vue` é componente comum, e `PassoLeitura.vue` pertence à Recepção.
- Sem mudança de backend, de API ou de banco.
