## Why

Depois de assumir o caso na bancada, o responsável pela macroscopia precisa registrar a análise macroscópica e encaminhar o caso ao Processamento técnico (HC6: “REALIZAR análise macroscópica” e “ELABORAR laudo da Macroscopia”). Hoje esse registro é feito em papel e na planilha interna do SAP (HC2, aba HP_), nas colunas “DATA da Macro”, “Nº Fragmentos”, “Histo ou Manual”, “Col. Esp.”, “Sobra?”, “Macro (Resp.)” e “Tipo Material”, e o texto é digitado no AGHU. O `04-modelo-dados.md` define a tabela `registro_macroscopia` para substituir esse controle.

As reuniões com o SAP acrescentam três pontos:

- **11/11:** a descrição do material é **por amostra** (amostra 1 = reto, amostra 2 = ascendente…), e trocar amostras é o erro mais comum. O Turmina também disse que não se deve conseguir sair da macro sem gerar o laudo.
- **18/11:** o laudo da macro vai inteiro na 1ª amostra do AGHU, e as demais recebem “idem”. A macro é feita por técnicos e residentes, e o staff revisa.
- **04/12:** a Microscopia precisa ver na tela a macro de cada amostra para conferir com as lâminas. Para a apresentação, um campo aberto de laudo basta, e o caso precisa seguir até o Processamento.

Requisitos atendidos:

| Origem | Requisito |
| --- | --- |
| HC5 | RF008: conduzir o caso só pelas etapas do seu tipo |
| HC5 | RF009: registro da etapa com data/hora e responsável |
| HC5 | RF014 e RF016: laudo da Macroscopia, copiar e imprimir em PDF |
| HC5 | RNF007: campos obrigatórios impedem concluir uma etapa incompleta |
| HC5 | RNF005: controle de edição concorrente |
| `02-requisitos.md` | RF005: completude com rascunho |
| `02-requisitos.md` | RF010 e RF012: registro e rastreabilidade das etapas |

## What Changes

- **Modelo `ApRegistroMacroscopia`** conforme `registro_macroscopia`, vinculado à ocorrência de `caso_etapa`. Campos:
  - tipo de material, com sugestões de termos padronizados e entrada livre;
  - **descrição macroscópica por amostra** (lista de `{ codigoAmostra, texto }`, indexada pelo `codigo` do `ApItemMaterial` da amostra), uma para cada amostra recebida;
  - peso e medidas (opcionais);
  - sobra em fixador;
  - rota de processamento (`HISTOTECNICO` ou `MANUAL`);
  - responsável, situação (`RASCUNHO` ou `CONCLUIDO`), versão para controle otimista e horários.
- **Rascunho** (`GET /api/ap/macroscopia/registro?numero=` e `PUT /api/ap/macroscopia/registro`; o número interno tem barra, por isso vai na *query* e no corpo): salva parcialmente, sem validar a completude, e pode ser retomado por qualquer usuário com `macroscopia:registrar`. Cada gravação informa a `versao` lida; se houver divergência, a resposta é 409 com o estado atual.
- **Conclusão** (`POST /api/ap/macroscopia/conclusao`, exige `macroscopia:concluir`; o corpo traz o formulário e o texto confirmado, e a gravação e a conclusão ocorrem na mesma transação):
  - valida os campos obrigatórios: tipo de material, descrição de **todas** as amostras, rota e sobra em fixador;
  - grava o **texto consolidado do laudo**: número interno no topo e, em seguida, a descrição de cada amostra identificada pelo número e pela descrição do material vinda do AGHU. O responsável pode ajustar o texto consolidado antes de confirmar;
  - fecha a ocorrência `MACROSCOPIA` como `CONCLUIDA`;
  - cria a ocorrência `PROCESSAMENTO` como `PENDENTE` e atualiza o caso (`etapaAtual = "PROCESSAMENTO"`, `status = "EM_PROCESSAMENTO"`);
  - registra o evento `MACROSCOPIA_CONCLUIDA` e a auditoria com os valores anterior e posterior.
- **Copiar e imprimir.** Botões “Copiar texto” (texto consolidado, pronto para colar na 1ª amostra do AGHU) e “Imprimir/PDF” (impressão do navegador, com cabeçalho do caso e nome do responsável). O PDF também serve para anexar no AGHU (“incluir documento”), opção citada em 04/12. Nada é gravado no AGHU (HC5 RNF003).
- **Tela `MacroscopiaCaso.vue`** (`/macroscopia/:numero`):
  - mostra, só para leitura, os dados da solicitação vindos do AGHU;
  - mostra **um bloco por amostra**, com o número e a descrição do material do AGHU ao lado do campo de descrição macroscópica, para evitar a troca de amostras;
  - tem formulário com validação por zod, botões “Salvar rascunho” e “Concluir e encaminhar” e indicador de “alterado por outro usuário”.
- **Detalhe do caso:** o registro concluído aparece na aba “Macroscopia” usando o formato `RegistroEtapa` existente (`DetalheCaso.vue:215`), com a descrição de cada amostra e o texto consolidado. A conversão é feita no backend, ao montar o caso, e `DetalheCaso.vue` não muda. A Microscopia (Dupla C) consome a descrição por amostra pelo mesmo detalhe.
- **Linha do fluxo (`FluxoCaso.vue`):** passa a usar a ocorrência ativa de `caso_etapa` para indicar “Aguardando chegada” ou “Em andamento”.

## Capabilities

### New Capabilities

- `macroscopy-record`: registro da análise macroscópica por amostra, com rascunho, validação de completude, controle de concorrência otimista, texto consolidado do laudo, cópia, impressão e conclusão com encaminhamento ao Processamento.

### Modified Capabilities

- `case-detail`: a aba Macroscopia exibe o registro real (descrição por amostra e texto consolidado) com o responsável e a data/hora.

## Impact

- **Backend:** modelo, migração, controller e provider da Macroscopia; `tests/test_macroscopia_api.py`.
- **Frontend:** `MacroscopiaCaso.vue`, a store e o service da Macroscopia, as ações copiar e imprimir, e um adaptador do registro para `RegistroEtapa` em `DetalheCaso.vue`.
- **Dados:** nova tabela `ap_registros_macroscopia`. O texto do laudo contém a descrição clínica do material, mas nenhum dado pessoal novo além do que o caso já tem.
