# Modelagem de Casos de Uso — Recepção e Triagem

Casos de uso do sub-sistema de Recepção e Triagem (TO-BE), baseados nas visitas de validação ao SAP/HC (11/11, 18/11 e a reunião final), na exportação do AGHU e na planilha interna, e no `02-requisitos.md`.

## 1. Diagrama de Casos de Uso

```mermaid

%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#ffffff', 'edgeLabelBackground': '#ffffff', 'tertiaryColor': '#eeeeee'}}}%%
graph LR

    %% Definicao de Classes %%
    classDef actor fill:#f9f,stroke:#333,stroke-width:2px,rx:10,ry:10;
    classDef system fill:#bbb,stroke:#333,stroke-width:1px,stroke-dasharray:5 5;
    classDef usecase fill:#e1f5fe,stroke:#01579b,stroke-width:1px,rx:15,ry:15;

    %% Atores %%
    Setor_Solicitante["Setor Solicitante / Continuo<br/>(Externo)"]:::actor
    Medico_Patologista["Medico Patologista<br/>(solicita IHQ no AGHU)"]:::actor
    Recepcionista["Tecnico de Recepcao"]:::actor
    Tecnico_Bancada["Tecnico da Bancada<br/>(Macroscopia / Processamento)"]:::actor
    Sistema_AGHU("Sistema AGHU"):::system

    %% Fronteira do Sistema %%
    subgraph SAP_System_Boundary["Sistema do Servico de Anatomia Patologica (HC UFPE)"]
        subgraph Recepcao_UCs["Subsistema Recepcao e Triagem"]
            UC001(["UC001 Monitorar Solicitacoes Abertas"]):::usecase
            UC002(["UC002 Identificar Solicitacao"]):::usecase
            UC003(["UC003 Conferir Amostras"]):::usecase
            UC004(["UC004 Registrar Nao Conformidade"]):::usecase
            UC005(["UC005 Confirmar Recebimento"]):::usecase
            UC006(["UC006 Receber Multiplos Exames"]):::usecase
            UC007(["UC007 Imprimir Etiquetas"]):::usecase
            UC008(["UC008 Imprimir Ficha de Trabalho"]):::usecase
            UC009(["UC009 Receber IHQ Posterior"]):::usecase
            UC010(["UC010 Cancelar Exame"]):::usecase
            UC011(["UC011 Encaminhar para Bancada"]):::usecase
            UC012(["UC012 Consultar Andamento"]):::usecase
            UC013(["UC013 Consultar Rejeitadas"]):::usecase
        end
    end

    %% Associacoes %%
    Setor_Solicitante -. "Entregar / Retirar devolucao" .-> UC003
    Recepcionista --- UC001
    Recepcionista --- UC002
    Recepcionista --- UC003
    Recepcionista --- UC004
    Recepcionista --- UC005
    Recepcionista --- UC006
    Recepcionista --- UC007
    Recepcionista --- UC008
    Recepcionista --- UC009
    Recepcionista --- UC010
    Recepcionista --- UC011
    Recepcionista --- UC012
    Recepcionista --- UC013
    Tecnico_Bancada --- UC011
    Medico_Patologista -. "Abre pedido de IHQ" .-> UC009

    %% Integracoes %%
    UC001 <--> Sistema_AGHU
    UC002 <--> Sistema_AGHU
    UC009 <--> Sistema_AGHU

    %% Relacionamentos %%
    UC001 -. "include" .-> UC002
    UC002 -. "include" .-> UC003
    UC004 -. "extend" .-> UC003
    UC003 -. "include" .-> UC005
    UC006 -. "extend" .-> UC002
    UC005 -. "include" .-> UC007
    UC005 -. "include" .-> UC008
    UC005 -. "include" .-> UC011
```

## 2. Especificação — Sub-sistema: Recepção & Triagem

### UC001 - Monitorar Solicitações Abertas
- Ator: Técnico de Recepção / Sistema AGHU. (RF003, RF020, RF021)
- Fluxo: Sistema lê periodicamente o AGHU (CSV no MVP) -> Filtra os 5 exames da AP pelo código do laboratório (207 HP, 205 CO, 209 IHQ, 203 CG, 139 CCV) -> Lista as solicitações a receber com o status do AGHU ("A coletar", "Coletado"…) -> Congelação no topo, urgente, com destaque visual e aviso sonoro ou pop-up; demais da mais antiga para a mais recente -> Técnico inicia o recebimento (UC002).
- Regras: O status exibido é sempre o nome do AGHU; o sistema não cria rótulos próprios como "pendente" para o que não foi recebido. Solicitações recebidas só em parte (por exame) também têm destaque. Intervalo de leitura sem sobrecarregar o AGHU (a definir).

[CARE-UC001] Lista de Entrada
- Context: Solicitações abertas no AGHU.
- Action: Ler, filtrar e ordenar com Congelação no topo.
- Result: Lista atualizada com alerta de Congelação.
- Evaluation: Carga com HP, CO e exame de outro setor mostra só HP e CO, com o CO no topo; nenhum "pendente"; um alerta por Congelação.

### UC002 - Identificar Solicitação
- Ator: Técnico de Recepção / Sistema AGHU. (RF003)
- Fluxo: Bipar a etiqueta (o leitor envia os 7 primeiros dígitos) ou digitar o nº da solicitação em um único campo -> Sistema exibe em uma tela os dados do paciente e da solicitação, o status do AGHU, a quantidade total de amostras e a descrição de cada uma pelo sufixo (001 reto, 002 ascendente…) -> Conferência (UC003).
- Alternativos: Não encontrada -> nova busca. Exames de outros setores -> ocultados. Tipos de exame da AP diferentes -> UC006. Item com status EXECUTANDO, LIBERADO ou CANCELADO -> exibido, mas bloqueado para recebimento. Amostra sem descrição no AGHU (sigla `CITO`) -> a Recepção informa a descrição.
- Regras: O tipo de exame (HP, CO, IHQ, CG ou CCV) vem do código do exame no AGHU, um código diferente para cada tipo. A descrição do material é **por amostra**, não por solicitação: cada sufixo (001, 002…) mostra a sua topografia. Quantidade de frascos e procedimento vêm do AGHU, sem digitação (o procedimento sai da sigla do exame). Paciente interno sem prontuário não é recebido.

[CARE-UC002] Tela Única da Solicitação
- Context: Leitor configurado como teclado; dados do AGHU importados.
- Action: Resolver o código de 7 dígitos ignorando o sufixo da amostra.
- Result: Conferência sem navegar pelo AGHU.
- Evaluation: Bipar `1518400001` e digitar `1518400` abrem a mesma solicitação; 3 amostras da AP + 2 de outro setor exibem só as 3, cada uma com a sua descrição (ex.: 001 reto, 002 ascendente, 003 descendente).

### UC003 - Conferir Amostras
- Ator: Técnico de Recepção / Setor Solicitante. (RF004)
- Fluxo: Comparar cada frasco com a descrição da amostra (sufixo × topografia) e conferir se chegaram todas -> Preencher o checklist único do exame (sigla × conteúdo, descrição × frasco, nº de recipientes) -> Tudo conforme: "marcar todos" marca os 3 itens em um clique -> Concluir (UC005) -> Algo divergente: marcar só o que confere e registrar a não conformidade (UC004).
- Regras: Não há recebimento parcial de amostras: se faltar uma amostra do exame, a solicitação é devolvida ("faltou uma amostra"). A descrição divergente do frasco também é motivo de devolução. A troca de topografia entre frascos é o erro mais comum.

[CARE-UC003] Conferência com "Marcar Todos"
- Context: Solicitação aberta no UC002.
- Action: Exibir os frascos esperados com as descrições, o checklist único com "marcar todos" e "Não conformidade".
- Result: Conferência em um clique quando tudo confere.
- Evaluation: 6 frascos esperados exibem 6 descrições; "marcar todos" marca os 3 itens do checklist; com um item desmarcado, a conclusão fica bloqueada; com 2 de 3 amostras, só é possível registrar a não conformidade.

### UC004 - Registrar Não Conformidade
- Ator: Técnico de Recepção / Setor Solicitante (contínuo). (RF011, RF019)
- Fluxo: Escolher o motivo na lista (14 motivos da planilha, como falta de amostra, descrição divergente ou sem fixador) -> "Outros" abre texto livre -> Sistema registra data, prontuário, solicitação, motivo e usuário, sem gerar nº interno nem receber no AGHU -> Emitir termo -> Contínuo devolve ao setor de origem.
- Alternativos: Volta corrigida com o mesmo nº -> recebida normalmente (UC005). Exame já recebido e estornado -> ao voltar, o mesmo exame é recebido de novo e mantém o nº interno. Nova solicitação -> a anterior fica encerrada como rejeitada. Material sem solicitação ou sem etiqueta do AGHU -> registrar a ocorrência sem solicitação, identificada pela data e pela identificação do material como veio (a planilha de rejeição não numera ocorrências).
- Regras: A rejeição nunca é apagada (auditoria e prazo), mas o exame não fica marcado como rejeitado depois de superada.

[CARE-UC004] Rejeição com Histórico Permanente
- Context: Divergência no UC003.
- Action: Registrar o motivo da lista vinculado à solicitação.
- Result: Material devolvido e rejeição preservada.
- Evaluation: "Outros" sem texto bloqueia; nenhum nº interno consumido; ao receber a mesma solicitação corrigida, a rejeição continua no histórico; um exame estornado recebido de novo mantém o nº; um frasco sem etiqueta gera ocorrência sem solicitação.

### UC005 - Confirmar Recebimento
- Ator: Técnico de Recepção. (RF004, RF005, RF021)
- Fluxo: Confirmar -> Urgência: se o tipo de exame vindo do AGHU for Congelação, o sistema já traz o exame marcado como urgente; os demais vêm não urgentes e o técnico só marca quando necessário (ex.: paciente procurou o serviço, suspeita de câncer) -> Observações opcionais -> Sistema gera o nº interno e registra data, hora e usuário -> Recebimento no AGHU, feito pelo técnico no próprio AGHU (ordem em aberto, P13) -> Etiquetas (UC007), ficha (UC008) e encaminhamento (UC011).
- Regras: O técnico não decide se é Congelação: o tipo vem do código do exame na solicitação do AGHU (o mesmo campo que distingue HP, CO, IHQ, CG e CCV). Não conclui com campo obrigatório vazio. O nº do AGHU continua visível; o nº interno, no padrão do setor (ex.: HP-0001/26), vira o identificador principal. Urgência com destaque visual em todas as telas. O sistema não controla o que é gravado no AGHU; mostra apenas o status lido dele.

[CARE-UC005] Número Interno no Recebimento
- Context: Conferência confirmada.
- Action: Gerar o nº interno em transação e registrar o recebimento.
- Result: Exame criado (ex.: CO-0003/26) com urgência e responsável.
- Evaluation: Solicitação com código de tipo Congelação nasce urgente sem ação do técnico, e HP não; recebimentos simultâneos não repetem nº; campo obrigatório vazio impede avançar.

### UC006 - Receber Múltiplos Exames
- Ator: Técnico de Recepção. (RF003, RF005, RF013)
- Fluxo: Sistema detecta amostras com exames diferentes (ex.: 001 HP, 002 IHQ; ou 001 HP, 002 CO) -> Técnico recebe um exame ou todos, sempre com todas as amostras de cada exame -> Cada exame ganha o seu nº -> Os não recebidos ficam "aguardando recebimento" e são oferecidos na próxima bipagem -> IHQ fica vinculado ao HP da mesma solicitação. Na congelação, a CO é recebida primeiro; a sobra volta à Recepção cerca de 30 minutos depois e é recebida como HP, vinculado à CO.

[CARE-UC006] Desmembramento por Exame
- Context: Solicitação com tipos de exame diferentes da AP.
- Action: Agrupar amostras por exame e permitir recebimento separado ou conjunto.
- Result: Um exame por tipo, com vínculo HP–IHQ.
- Evaluation: 001 HP + 002 IHQ gera HP e IHQ vinculados; recebendo só o HP, a nova bipagem oferece só o IHQ.

### UC007 - Imprimir Etiquetas
- Ator: Técnico de Recepção. (RF005)
- Fluxo: Sistema gera uma etiqueta por amostra (nº interno, nº da amostra, código de barras e nome do paciente) -> Imprime na etiquetadora.
- Alternativos: Etiqueta danificada -> reimprimir só aquela amostra.
- Regras: Nome do paciente obrigatório (Norma Zero). Ler a etiqueta interna ou a do AGHU abre o mesmo exame.

[CARE-UC007] Etiqueta com Dois Identificadores
- Context: Exame com nº interno.
- Action: Gerar e enviar as etiquetas, com reimpressão por amostra.
- Result: Frascos identificados com nº e nome.
- Evaluation: 6 amostras geram 6 etiquetas; reimprimir a amostra 2 gera 1; as duas etiquetas abrem o mesmo exame.

### UC008 - Imprimir Ficha de Trabalho
- Ator: Técnico de Recepção. (RF007)
- Fluxo: Sistema gera a ficha com paciente, solicitação, nº interno e descrição de cada amostra -> Impressão única -> A ficha acompanha o material; as anotações seguintes ficam no sistema.
- Regras: Impressão só na Recepção, para evitar vias duplicadas separadas das lâminas.

[CARE-UC008] Ficha Única
- Context: Recebimento confirmado.
- Action: Gerar o PDF e bloquear a impressão fora da Recepção.
- Result: Uma via por exame.
- Evaluation: 5 amostras geram 5 descrições na ficha; Macroscopia e Processamento não têm opção de imprimir.

### UC009 - Receber IHQ Posterior
- Ator: Técnico de Recepção / Médico Patologista / Sistema AGHU. (RF013)
- Fluxo: Patologista abre o IHQ no AGHU -> Sistema o capta (UC001) -> Técnico confirma sem o material em mãos (o bloco já está no serviço); o checklist físico não se aplica -> Sistema gera o nº do IHQ vinculado ao HP de origem, mesmo que já liberado.
- Alternativos: IHQ de material externo (bloco ou lâmina de outra instituição) -> recebido com o material e o checklist, sem HP interno, informando a referência do material de origem.

[CARE-UC009] Recebimento Sem Material Físico
- Context: Pedido de IHQ para paciente com HP no serviço.
- Action: Receber "sem material" informando o HP de origem.
- Result: IHQ com nº próprio vinculado ao HP.
- Evaluation: Recebimento sem material não exige o checklist; o IHQ aparece na consulta do HP; um IHQ de bloco externo é recebido sem HP interno, com a referência de origem.

### UC010 - Cancelar Exame
- Ator: Técnico de Recepção. (RF011, RF013)
- Fluxo: Localizar o exame (UC012) -> Cancelar só aquele exame (ex.: o IHQ) com motivo -> Sistema registra no histórico; o cancelamento no AGHU é feito no próprio AGHU.
- Regras: Cancelar não devolve material, só tira o exame do fluxo. Exames vinculados não são afetados. Possível em qualquer etapa.

[CARE-UC010] Cancelamento Individual
- Context: Exame recebido, com ou sem vínculo.
- Action: Mudar só o exame escolhido para "cancelado".
- Result: Exame fora das filas, histórico preservado.
- Evaluation: Cancelar o IHQ de um par mantém o HP na fila; motivo, data e usuário no histórico.

### UC011 - Encaminhar para a Bancada
- Ator: Técnico de Recepção / Técnico da Bancada. (RF010)
- Fluxo: Recepção registra a saída -> Bancada registra a entrada com o próprio login -> Exame entra na fila do setor, com quem entregou, quem recebeu e horários.
- Regras: Substitui o livro de protocolo. Forma de registro em aberto (seção 4).

[CARE-UC011] Passagem Registrada
- Context: Exame recebido, etiquetado e com ficha.
- Action: Criar "Registrar saída" e "Registrar entrada" por bipagem ou nº.
- Result: Custódia registrada nas duas pontas.
- Evaluation: O histórico mostra saída e entrada com usuários e horários; sem entrada, o exame não entra na fila da bancada.

### UC012 - Consultar Andamento
- Ator: Técnico de Recepção. (RF002, RF018)
- Fluxo: Buscar por nº interno, solicitação, prontuário ou nome -> Ver etapa atual e tempo nela, histórico de movimentações e rejeições, árvore amostra → blocos → lâminas com a descrição de cada amostra (ex.: lâmina A = base direita) e estágio do laudo (sem laudo, pré-laudo, aprovado aguardando liberação no AGHU, liberado) -> Responder a quem ligou.
- Regras: Tela só de consulta. A Recepção vê o estágio do laudo, nunca o texto de um laudo ainda não liberado. É a única restrição de visibilidade do MVP.

[CARE-UC012] Consulta para Atendimento
- Context: Exames com histórico registrado.
- Action: Criar a busca e a tela de detalhes.
- Result: Recepção informa onde está o exame.
- Evaluation: As quatro buscas retornam o mesmo caso; na árvore, cada amostra mostra a sua descrição; com pré-laudo, a Recepção vê "pré-laudo digitado", sem o texto.

### UC013 - Consultar Rejeitadas
- Ator: Técnico de Recepção. (RF011, RF019)
- Fluxo: Abrir a relação do dia ou período -> Ver data, prontuário, solicitação, motivo e situação (aguardando nova amostra, recebida depois, nova solicitação).
- Regras: Amostra recebida depois sai dos pendentes de retorno, mas segue no histórico e nos indicadores.

[CARE-UC013] Relação de Rejeições
- Context: Não conformidades do UC004.
- Action: Listar por período com a situação atual.
- Result: Substitui a aba de rejeição da planilha.
- Evaluation: Rejeição do dia aparece "aguardando nova amostra" e, após o recebimento, "recebida depois", sem sair do indicador.

## 3. Rastreabilidade com as reuniões

| Decisão | UC |
| :--- | :--- |
| Bipagem (7 dígitos) ou digitação em um campo | UC002 |
| Dados do AGHU em uma tela, com descrição por amostra e quantidade total | UC002 |
| Só exames da AP; status nativo do AGHU, sem "pendente" | UC001, UC002, UC006 |
| Checklist único do exame com "marcar todos" (reunião final, no lugar do botão único de 11/11); sem recebimento parcial | UC003, UC004 |
| Lista de não conformidades com "Outros"; rejeição permanente no histórico | UC004, UC013 |
| Congelação identificada pelo código do tipo de exame do AGHU; urgente automaticamente, no topo e com alerta | UC001, UC002, UC005 |
| Nº interno só após o recebimento | UC005 |
| Nome do paciente na etiqueta e reimpressão avulsa | UC007 |
| Ficha impressa só na Recepção | UC008 |
| HP e IHQ na mesma solicitação com nºs próprios e vínculo; cancelar só um | UC006, UC010 |
| IHQ posterior recebido sem material físico | UC009 |
| Livro de protocolo substituído por registro com login | UC011 |
| Descrição do material por amostra (na tela, na ficha e na árvore) | UC002, UC003, UC008, UC012 |
| Recepção vê o estágio do pré-laudo, sem conteúdo; árvore de materiais | UC012 |
| Número interno no padrão do setor (HP-0001/26) | UC005, UC007 |
| CO recebida primeiro e a sobra recebida depois como HP | UC006 |
| Urgência com destaque visual e aviso sonoro ou pop-up | UC001, UC005 |
| Siscan fora do escopo | — |

## 4. Pontos em aberto
- Intervalo de leitura do AGHU (UC001).
- Ordem do recebimento: sistema primeiro ou AGHU primeiro (P13) (UC005).
- Código bipado no dia a dia: nº interno ou nº do AGHU; hoje as duas leituras abrem o exame (UC007).
- Passagem para a bancada: registrar na saída da Recepção ou na entrada da bancada (UC011).
- Urgência com níveis (nem toda urgência tem o mesmo peso), ideia da equipe ainda não validada com o HC (UC005).
- A urgência pré-marcada da Congelação pode ser desmarcada pelo técnico? A reunião disse que a Congelação "sempre" é urgente, mas falou em "pré-marcado" (UC005).
- Siglas `COLUT` × `COUT2`: qual é biópsia e qual é peça de colo uterino (UC002).
- Falta de peça percebida depois do recebimento (UC004, UC010).