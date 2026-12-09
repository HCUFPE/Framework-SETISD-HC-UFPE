## Why

A Macroscopia gera um laudo próprio, além do laudo final da Microscopia:

- o feedback do SAP sobre o BPMN (HC4, item 2) diz isso diretamente;
- o BPMN oficial (HC6) tem a tarefa “ELABORAR laudo da Macroscopia”, com a nota “Laudo será elaborado no sistema e copiado para o AGHU”;
- em 11/11, o Barioni disse que a ideia é registrar o texto no sistema e depois passá-lo para o AGHU, e o Turmina, que não se sai da macro sem gerar o laudo.

O change `add-macroscopy-record` já grava o texto consolidado na conclusão e permite copiá-lo e imprimi-lo. Falta tratar as **correções**. Em 04/12, o SAP explicou que:

- o texto da macro é corrigido pelo residente ou pelo staff, ou devolvido ao técnico para corrigir;
- cada edição precisa registrar **quem editou, o que editou e quando**;
- o residente só grava e o staff libera, e a liberação acontece no AGHU;
- no fim, vale o que está no AGHU.

Os requisitos ligados a esse laudo:

- **HC5 RF014:** registrar o laudo da Macroscopia.
- **UC011** (`03-casos-uso.md`): “Gerar e versionar laudo macroscópico”.
- **`04-modelo-dados.md`:** guarda o laudo em `registro_diagnostico` com tipo `LAUDO_MACROSCOPICO`, versão, versão anterior, motivo da correção e status.

## What Changes

- **Modelo `ApRegistroDiagnostico`**, restrito por ora ao tipo `LAUDO_MACROSCOPICO`, conforme `registro_diagnostico`: caso, ocorrência de etapa, `registro_macroscopia_id`, versão, `versao_anterior_id`, texto, autor, data/hora, `motivo_correcao` e `status`. A tabela é compartilhada com o laudo final da Dupla C, por isso a migração e o modelo exigem revisão cruzada.
- **Versão 1 a partir do registro.** A conclusão da macroscopia passa a gravar o texto consolidado também como versão 1 (`status = CONCLUIDO`). Registros concluídos antes deste change recebem a versão 1 por migração.
- **Correções como novas versões** (`POST /api/ap/macroscopia/laudo/versoes`, com o número interno no corpo porque ele contém “/”; permissão `macroscopia:corrigir_laudo`, concedida a `PROFISSIONAL_MACROSCOPIA`, `MEDICO_RESIDENTE` e `PATOLOGISTA_PRECEPTOR`):
  - exige motivo e texto diferente do vigente (422) e grava autor e data/hora;
  - recebe a versão vigente lida; se outra correção entrou antes, responde 409;
  - grava histórico `LAUDO_MACROSCOPICO_CORRIGIDO` e auditoria `MACROSCOPIA_LAUDO_CORRIGIDO` na mesma transação;
  - a versão anterior passa a `SUBSTITUIDO` e nunca é alterada nem excluída;
  - mostra a diferença por linha entre a versão e a anterior no histórico de versões.
- **Revisão da peça.** Quando o caso volta da Microscopia para revisão da peça (`add-macroscopy-return-flow`), a nova conclusão gera uma nova versão ligada à anterior.
- **Copiar e imprimir a versão vigente.** As ações de `add-macroscopy-record` passam a usar a versão vigente.
- **Visibilidade.** O caso expõe `laudoMacroscopico` (versões da 1 à vigente). No detalhe, o registro da macro mostra o texto da versão vigente, e as versões anteriores aparecem com motivo e diferenças. Os campos estruturados do registro (descrição por amostra, clivagem) não mudam com a correção. Os dados ficam disponíveis para a tela da Microscopia (Dupla C).

## Capabilities

### New Capabilities

- `macroscopy-report`: versionamento imutável do laudo macroscópico, com correções auditadas.

### Modified Capabilities

- `macroscopy-record`: a conclusão grava a versão 1, e copiar e imprimir usam a versão vigente.
- `sector-access-control`: nova permissão `macroscopia:corrigir_laudo`.
- `case-detail`: exibe o laudo macroscópico vigente e as versões anteriores, com autor, data/hora e motivo.

## Impact

- **Backend:** novo modelo e migração de `registro_diagnostico` (área compartilhada com a Dupla C), controller e provider da Macroscopia, e catálogo de permissões (área compartilhada).
- **Frontend:** `CorrecaoLaudoModal.vue`, `HistoricoLaudoMacroscopico.vue`, `helpers/diffLinhas.ts`, bancada (copiar e imprimir usam a vigente), detalhe do caso, store, service HTTP e mock.
- **Desenvolvimento:** bancos criados por `create_all` recebem a versão 1 na inicialização (`sincronizar_laudos_legados`), como já acontece com as ocorrências de etapa.
