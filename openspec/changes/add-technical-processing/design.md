## Context

A Macroscopia (`add-macroscopy-worklist`, `add-macroscopy-record`, `add-macroscopy-grossing-materials`) já entrega o caso HP em `PROCESSAMENTO`, com cassetes como itens `BLOCO` e colorações especiais em código. A Microscopia (Dupla C) lista casos HP em `EM_MICROSCOPIA`.

## Goals / Non-Goals

**Goals:**

- Fechar o fluxo HP de ponta a ponta para a apresentação.
- Registrar as lâminas que a Microscopia vai ler, ligadas ao cassete e à amostra de origem.

**Non-Goals:**

- Subetapas detalhadas (fixação, inclusão, corte, coloração) com horários próprios. Um único registro por etapa basta por ora (04/12).
- Citopatológico (centrifugação, *cell-block*) e IHQ.
- Retornos técnicos da Microscopia (novo corte, nova coloração). Ficam para um change posterior.
- HP vindo de Congelação. Depende da regra da Recepção (D7).
- Impressão de etiquetas de lâmina (fora do MVP pelo HC5).

## Decisions

1. **Base comum das bancadas.** `EtapaSetorController` concentra fila, leitura do código e chegada, com `ETAPA`, `SETOR`, `NO_SETOR` e `TIPOS_EXAME` como parâmetros. O provider de `caso_etapa` já recebia a etapa como parâmetro.
2. **Só HP por ora.** `TIPOS_EXAME = {"HP"}`. Casos CG ou CCV em `PROCESSAMENTO` não entram na fila, e a chegada responde 409. Eles continuam visíveis na consulta de casos.
3. **Lâminas sugeridas a partir da macro.** Uma H&E por cassete e uma por coloração especial. A sugestão é um botão idempotente: só atinge cassetes sem lâmina ativa.
4. **Cassete vira bloco sem novo item.** O cassete da macro é o bloco (decisão 1 de `add-macroscopy-grossing-materials`). O Processamento só cria as lâminas.
5. **Rótulo e código da lâmina.** O rótulo `A.1` mostra o cassete e a ordem; a sequência no cassete nunca é reaproveitada, nem depois de remoção. O código `<número>-L<n>` é opaco, como o do cassete, e também serve à leitura na chegada. Desde 09/12, o `n` vem do helper comum (maior sufixo em uso + 1), e a gravação concorrente é refeita como a do cassete (decisões 10 e 11 de `add-macroscopy-grossing-materials`, PT-0010). Vale para a lâmina avulsa e para as sugeridas.
6. **Registro da etapa no caso.** Sem tabela própria: a conclusão acrescenta um `RegistroEtapa` (rota, totais e lâminas por cassete) ao `payload` do caso, o mesmo mecanismo que a aba já lê. Responsável e data/hora também ficam na ocorrência de `caso_etapa`.
7. **Encaminhamento pelo mapa de fluxo.** A próxima etapa (HP → `MICROSCOPIA`) vem de `fluxo_helper.proxima_etapa`, como na Macroscopia.
8. **Imutabilidade.** Depois da conclusão, criar, sugerir, remover lâminas ou concluir de novo responde 409.

## Risks / Trade-offs

- **Contrato com a Dupla C.** O status `EM_MICROSCOPIA` e a ocorrência `MICROSCOPIA` `PENDENTE` seguem o README da Microscopia; precisam ser confirmados com a Dupla C antes do merge.
- **Casos antigos da demo.** Blocos gravados antes do M5 (ex.: o “Bloco A” do `HP-0008/26`) são lidos como cassetes, com rótulo normalizado (“A”) e campos de clivagem neutros (sem fragmentos nem colorações). Assim o caso gera lâminas e conclui. Um HP em `PROCESSAMENTO` sem nenhum bloco não conclui: a tela avisa e a conclusão responde 422. Lâminas legadas (ex.: `HP-0005/26-A-01`) não seguem o padrão `-L<n>`; a ordenação aceita esses códigos, e a bancada de casos já encaminhados abre em modo de leitura (a ordenação anterior respondia 500).

## Open Questions

- Quem conclui o Processamento: só o técnico de processamento, ou também o perfil amplo de técnico?
- A rota histotécnico ou manual é decidida na macro ou confirmada no Processamento? Por ora, só é exibida.
