## Decisions

1. **Laudo como entidade própria, não como campo do registro.** Isso permite novas versões sem reabrir o registro concluído e reaproveitar a tabela para o laudo final.
2. **Versão vigente = a única não substituída.** As versões anteriores ficam sempre consultáveis e nunca são alteradas nem excluídas.
3. **Sem aprovação no sistema.** O staff libera no AGHU. O sistema não usa `EM_REVISAO` nem `APROVADO` para o laudo macroscópico por ora.
4. **AGHU é a fonte oficial.** O sistema não lê o laudo do AGHU. Se a correção for feita direto no AGHU, o profissional deve registrá-la também aqui como nova versão para manter o histórico. Essa limitação será explicada na apresentação.
5. **Sem integração de escrita com o AGHU.** “Copiar” usa a área de transferência do navegador, e o PDF pode ser anexado no AGHU manualmente.

6. **Concorrência.** A substituição da vigente é um `UPDATE` condicional (`status = 'CONCLUIDO'`), e a unicidade `(caso, tipo, versão)` impede duas versões com o mesmo número. Duas correções simultâneas: a segunda recebe 409.
7. **Revisão da peça.** A nova conclusão grava uma nova versão ligada à vigente, com o motivo “Nova macroscopia após revisão da peça”, e liga a versão ao novo registro.
8. **Campos estruturados não mudam.** A correção versiona o texto do laudo. A descrição por amostra e a clivagem continuam como foram registradas. Corrigir a estrutura exige uma nova execução (revisão da peça).

## Risks / Trade-offs

- **Concorrência com o laudo final.** O modelo compartilhado precisa ser combinado com a Dupla C antes da migração, para evitar duas tabelas de diagnóstico. O README da Microscopia deixa esse contrato para alinhamento.
- **Histórico incompleto.** Correções feitas só no AGHU não aparecem no sistema.

## Open Questions

- A Dupla C vai usar a mesma tabela para o laudo final? Com quais status?
- O sistema deve lembrar, na tela, que correções feitas no AGHU também precisam ser registradas aqui?
