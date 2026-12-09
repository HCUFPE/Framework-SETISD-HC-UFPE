## 1. Backend

- [x] 1.1 Criar o modelo `ApRegistroMacroscopia` (com descrição por amostra) e a migração. Verificar *upgrade* e *downgrade*.
- [x] 1.2 Implementar `GET` e `PUT .../registro` com rascunho e `versao`. Verificar que um rascunho incompleto é aceito e que uma versão divergente recebe 409 com o estado atual.
- [x] 1.3 Implementar `POST .../concluir` com validação, texto consolidado, fechamento da ocorrência, criação da ocorrência de Processamento, evento e auditoria na mesma transação. Verificar o 422 indicando a amostra sem descrição, o 409 para caso fora da etapa e o *rollback*.

## 2. Frontend

- [x] 2.1 Criar `MacroscopiaCaso.vue` com os dados da solicitação, um bloco por amostra (descrição do AGHU ao lado do campo), o formulário e os dois botões. Verificar que nenhum campo obrigatório fica oculto e que as mensagens de erro do backend aparecem.
- [x] 2.2 Criar “Copiar texto” e “Imprimir/PDF” sobre o registro concluído. Verificar o número interno no topo, todas as amostras no texto e o nome do responsável no PDF.
- [x] 2.3 Adaptar o registro concluído para `RegistroEtapa` no detalhe do caso. Verificar a aba Macroscopia em casos reais e em fixtures. (Conferido no navegador em 07/12, junto com a bancada, a validação, o rascunho, a conclusão e a impressão.)

- [x] 2.4 Converter a macro da carga de demonstração em registro concluído no startup de desenvolvimento (09/12). Verificar o registro de `HP-0005/26` (rota, sobra, laudo versão 1), a aba Macroscopia sem duplicata e que um caso ainda na Macroscopia (`HP-0009/26`) não recebe registro.

## 3. Verificação

- [x] 3.1 `uv run pytest`, `npx vue-tsc --noEmit`, `npm run build` e `python audit_framework.py .` (100%).
