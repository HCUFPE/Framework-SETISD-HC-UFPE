## MODIFIED Requirements

### Requirement: Indicador do fluxo do caso
O detalhe SHALL exibir as etapas do fluxo do tipo do caso, marcando as concluídas, a atual e as futuras. O indicador SHALL caber na largura disponível, numa única linha quando houver espaço e, caso contrário, quebrando as etapas em linhas equilibradas, e não SHALL exibir barra de rolagem. O conector entre etapas não SHALL aparecer na última etapa de uma linha.

#### Scenario: Caso CG em processamento
- **WHEN** o usuário abre um caso CG com status "Em processamento técnico"
- **THEN** Recepção aparece como concluída, Processamento técnico como atual e as demais como futuras

#### Scenario: Caso interrompido
- **WHEN** o caso está devolvido ou cancelado
- **THEN** o indicador mostra a etapa em que o caso parou, marcada como interrompida

#### Scenario: Tela estreita
- **WHEN** o usuário abre o detalhe de um caso em uma janela estreita
- **THEN** as etapas do fluxo quebram em mais de uma linha e nenhuma barra de rolagem aparece no indicador

#### Scenario: Tela de 1024 px
- **WHEN** o usuário abre, numa janela de 1024 px, o detalhe de um caso HP com IHQ
- **THEN** as sete etapas aparecem numa única linha, ligadas por conectores
