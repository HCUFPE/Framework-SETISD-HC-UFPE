# Registro de decisões — Imuno-histoquímica (IHQ)

Registra decisões provisórias e alinhamentos pendentes do módulo de IHQ (Dupla B — Matheus e Marcela, card **IHQ-0009**), complementando a especificação (`docs/especificacao/SPEC.md`).

| ID | Assunto | Situação |
| --- | --- | --- |
| IHQ-D01 | Independência do status do HP durante a IHQ | PROVISÓRIA (aguarda pergunta 3 ao SAP) |
| IHQ-D02 | Vínculo de ocorrências `IHQ` via `ap_casos_etapa.codigo_interno_ihq` | DECIDIDA |
| IHQ-D03 | Leitura de `tipoItem`/`origem` no `payload` de `ap_itens_material` em lote | DECIDIDA (alinhar promoção futura com Dupla A) |
| IHQ-D04 | Separação técnica (bancada IHQ) × médica (laudo próprio da IHQ) | PROVISÓRIA (aguarda perguntas 1 e 2 ao SAP) |
| IHQ-D05 | Módulo genérico `/api/ap/documentos` com `documentos:consultar` | PROVISÓRIA (aguarda pergunta 10 ao SAP) |
| IHQ-D06 | `IH-0002/26` da demo bloqueada para conclusão até o fluxo externo | DECIDIDA (até `IHQ-0004`) |
| IHQ-D07 | Rodadas sequenciais e chegada condicionada a bloco ativo do HP | DECIDIDA (cards IHQ-0002/0003/0005) |
| IHQ-D08 | Cancelamento encerra rodadas abertas e a ocorrência `IHQ` | DECIDIDA |

## Detalhamento das decisões IHQ-D06 a IHQ-D08

- **IHQ-D06:** a rodada externa de `IH-0002/26` permanece `AGUARDANDO_RESULTADO`, e a conclusão técnica responde `422` enquanto houver rodada aberta. O recebimento do resultado externo, com anexo do PDF, pertence a `add-ihq-external-lab` (`IHQ-0004`). Até lá, roteiros de teste não devem tentar concluir `IH-0002/26`. O caso `HP-0006/26` já segue na fila da Microscopia (IHQ-D01).
- **IHQ-D07:**
  - nova rodada só pode ser criada sem outra rodada aberta (`422`);
  - a chegada de IHQ `SOLICITADA` exige bloco ativo do caso de origem (`409` "aguardando blocos do HP");
  - a fila mostra o selo "Aguardando blocos do HP" enquanto o caso não tiver blocos.
- **IHQ-D08:** o cancelamento da IHQ (`casos:cancelar`) move as rodadas abertas para `CANCELADA` e dispensa a ocorrência `IHQ` com a observação `EXAME_CANCELADO`, na mesma transação e com auditoria. O caso de origem não é alterado. A interrupção a partir da bancada continua pendente da pergunta 8 ao SAP (`IHQ-0007`).

## Alinhamentos técnicos entre duplas

- **Dupla A (Recepção):** confirmar promoção de colunas em `ap_exames_ihq`, manutenção de `tipoItem`/`origem` no `payload` por ora e caminho de IHQ sem HP prévio (`IHQ-0008`).
- **Dupla C (Microscopia):**
  - migração conjunta de `ap_registros_diagnostico` (adicionar `codigo_interno_ihq`, `aprovador`, `aprovado_em`, `observacao`, atualizar chave única, tipo `LAUDO_IHQ` e status de devolução alinhado à D-003);
  - ponto de entrada médico para IHQs em `RETORNADA_MICROSCOPIA` e indicação de IHQ em andamento na fila da Microscopia (`CARE-RF017`);
  - unificação da permissão de aprovação (D-002) e regra de consulta do `COORDENACAO_ADMINISTRADOR` na fila de IHQ;
  - contrato futuro de `solicitacao_complementar` (`IHQ-0005` / `PT-0005`).

## Pauta consolidada de 11 perguntas atômicas ao SAP (envio único com M1, PR #11 e PT-0008)

1. **Laudo próprio da IHQ (`IHQ-0010`):** a IHQ tem laudo próprio redigido pelo residente e aprovado pelo patologista (HC5 RF013 e 18/11, pp. 36–38), ou o resultado integra apenas o laudo do HP (HC4)?
2. **Responsável pelo resultado por anticorpo (`IHQ-0003`/`IHQ-0010`):** quem registra o resultado de cada anticorpo (positivo/negativo): apenas o médico ou também o técnico de IHQ?
3. **Status do HP durante a IHQ (`IHQ-0002`/`IHQ-0003`/`IHQ-0005`):** enquanto a IHQ está em andamento, o caso HP sai da fila da Microscopia (`EM_IHQ`) ou continua nela podendo ser liberado a qualquer momento?
4. **IHQ concluída após liberação do HP (`IHQ-0010`):** quando a IHQ termina depois que o HP já foi liberado, quem é avisado e onde o laudo da IHQ é elaborado?
5. **Solicitação AGHU em ampliações (`IHQ-0005`):** uma ampliação de painel (nova rodada) gera uma nova solicitação no AGHU ou reutiliza a solicitação AGHU da IHQ original?
6. **Entrada operacional de IHQ externa/antiga (`IHQ-0008`):** quando chega material externo com pedido de IHQ (ou pedido sobre HP anterior ao sistema), abre-se Revisão interna obrigatória antes ou a IHQ entra diretamente no setor? Caso entre direto, o registro interno pode usar um caso-suporte de Revisão sem caso de origem (mesmo sem etapa operacional de Revisão)?
7. **Motivos de não conformidade da bancada (`IHQ-0007`):** quais motivos próprios devem constar na lista padronizada da bancada de IHQ (ex.: *material insuficiente*, *bloco não localizado*, *falha de controle*)?
8. **Desfecho e cancelamento na bancada (`IHQ-0007`):** quem pode cancelar/interromper a IHQ a partir da bancada e qual é o desfecho operacional?
9. **Catálogos oficiais (`IHQ-0001`/`IHQ-0006`):** qual é a lista oficial de anticorpos (nome e sigla) e quais laboratórios externos são usados além do A.C. Camargo?
10. **Acesso ao PDF externo (`IHQ-0004`):** quais perfis podem abrir/baixar o PDF do resultado externo anexado ao caso?
11. **Gestão dos catálogos (`IHQ-0006`):** além da Coordenação do SAP, o Técnico de IHQ ou o Patologista também devem poder cadastrar/desativar anticorpos e laboratórios externos?
*(Pauta conjunta PR #11 — Macroscopia: o patologista/preceptor precisa operar a bancada/fila da Macroscopia ou apenas corrigir o laudo macroscópico e solicitar revisão da peça?)*
