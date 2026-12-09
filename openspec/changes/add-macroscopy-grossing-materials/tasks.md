## 1. Mínimo para a apresentação

- [x] 1.1 Implementar a criação, a edição e a remoção lógica de cassetes, com:
  - gerador de rótulos em sequência no caso;
  - fragmentos de 1 a 10 ou “Vários”;
  - descrição.

  Verificar a sequência entre amostras, a subdivisão, a unicidade, a letra de uma só amostra e o 409 após a conclusão.
- [x] 1.2 Implementar o atalho “um cassete por amostra”. Verificar os rótulos, as descrições pré-preenchidas e a idempotência.
- [x] 1.3 Integrar a clivagem à conclusão e ao texto do laudo. Verificar o 422 para amostra sem cassete e sem justificativa e para cassete sem fragmentos, e os cassetes no texto consolidado.
- [x] 1.4 Criar a seção “Clivagem” na bancada e exibir os cassetes na árvore do detalhe. Verificar um caso com cassetes e um caso com amostra justificada. A conferência no navegador foi feita em 07/12.

## 2. Colorações especiais

- [x] 2.1 Criar o catálogo provisório de colorações e o campo por cassete. Verificar que a H&E não aparece como opção e que valores fora do catálogo recebem 422.
- [x] 2.2 Exibir as colorações na árvore e no texto do laudo. Verificar com um cassete sem coloração especial e outro com coloração.

## 3. Códigos e concorrência (09/12)

- [x] 3.1 Gerar o código do cassete pelo maior sufixo em uso (`item_material_helper`, comum com as lâminas) e refazer a gravação em caso de colisão (até 5 vezes, depois 409), em “criar cassete” e “um cassete por amostra”. Verificar com teste que simula a colisão (refeita com `C2`), com o 409 após colisões persistentes e com códigos legados ignorados.

## 4. Verificação

- [x] 4.1 Executar `uv run pytest`, `npx vue-tsc --noEmit`, `npm run build` e `python audit_framework.py .` (100%).
