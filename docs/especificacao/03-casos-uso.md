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
    Citotecnico["Citotecnico<br/>(CCV, no Processamento)"]:::actor
    Tecnico_IHQ["Tecnico da IHQ"]:::actor
    Residente["Residente de plantao"]:::actor
    Patologista["Medico Patologista<br/>(laudos da congelacao e da IHQ)"]:::actor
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
        subgraph Analitico_UCs["Subsistema Fluxo Analitico"]
            UC014(["UC014 Realizar Congelacao"]):::usecase
            UC015(["UC015 Registrar Processamento (HP/HD)"]):::usecase
            UC016(["UC016 Registrar Processamento de Citologia (CG/CCV)"]):::usecase
            UC017(["UC017 Realizar Rotina da IHQ"]):::usecase
            UC018(["UC018 Laudar IHQ"]):::usecase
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
    Residente --- UC014
    Patologista --- UC014
    UC005 -. "CO: aciona plantao" .-> UC014
    Tecnico_Bancada --- UC015
    Tecnico_Bancada --- UC016
    Citotecnico --- UC016
    Tecnico_IHQ --- UC017
    Patologista --- UC018
    UC017 -. "laminas prontas" .-> UC018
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
- Alternativos: Não encontrada -> nova busca. Exames de outros setores -> ocultados. Tipos de exame da AP diferentes -> UC006. Item com status EXECUTANDO, LIBERADO ou CANCELADO -> exibido, mas bloqueado para recebimento. Amostra sem descrição no AGHU (sigla `CITO`) -> a linha mostra "Sem descrição no AGHU"; a Recepção não digita a descrição.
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
- Ator: Técnico de Recepção. (RF004, RF005, RF006, RF020, RF021, RF022, RF024)
- Fluxo: Confirmar -> Urgência: se o tipo de exame vindo do AGHU for Congelação, o sistema já traz o exame marcado como urgente; os demais vêm não urgentes e o técnico só marca quando necessário (ex.: paciente procurou o serviço, suspeita de câncer) -> Observações opcionais -> Sistema gera o nº interno e registra data, hora e usuário -> Recebimento no AGHU, feito pelo técnico no próprio AGHU (ordem em aberto, P13) -> Etiquetas (UC007), ficha (UC008) e encaminhamento (UC011) -> Se o exame for CO: a Recepção aciona a equipe de plantão (residente de plantão, patologista e técnico); o CO entra direto na fila da Congelação (UC014), sem passar por Macroscopia nem Processamento.
- Regras: O técnico não decide se é Congelação: o tipo vem do código do exame na solicitação do AGHU (o mesmo campo que distingue HP, CO, IHQ, CG e CCV). Não conclui com campo obrigatório vazio. O nº do AGHU continua visível; o nº interno, no padrão do setor (ex.: HP-0001/26), vira o identificador principal. Urgência com destaque visual em todas as telas. O sistema não controla o que é gravado no AGHU; mostra apenas o status lido dele.
- Alternativos: Origem Paciente Externo -> a Recepção escolhe o caminho (frasco, revisão ou IHQ externa) e marca as etapas feitas fora; o exame começa na etapa escolhida. Frasco segue o fluxo normal; revisão (bloco ou lâmina, só HP) começa na Microscopia; IHQ externa (bloco e lâmina, só IHQ) começa na fila de IHQ. A referência do exame de origem e o nº do agendamento no CMCE são opcionais. O externo não tem entrada separada: a solicitação aparece na lista como qualquer outra, depois que a AP a cadastra no AGHU.

[CARE-UC005] Número Interno no Recebimento
- Context: Conferência confirmada.
- Action: Gerar o nº interno em transação e registrar o recebimento.
- Result: Exame criado (ex.: CO-0003/26) com urgência e responsável.
- Evaluation: Solicitação com código de tipo Congelação nasce urgente sem ação do técnico, e HP não; recebimentos simultâneos não repetem nº; campo obrigatório vazio impede avançar; um HP externo de revisão começa na Microscopia e uma IHQ externa na fila de IHQ; o caminho externo em solicitação de origem interna é recusado; um CO recebido entra na fila da Congelação, urgente.

### UC006 - Receber Múltiplos Exames
- Ator: Técnico de Recepção. (RF003, RF005, RF013)
- Fluxo: Sistema detecta amostras com exames diferentes (ex.: 001 HP, 002 IHQ; ou 001 HP, 002 CO) -> Técnico recebe um exame ou todos, sempre com todas as amostras de cada exame -> Cada exame ganha o seu nº -> Os não recebidos ficam "aguardando recebimento" e são oferecidos na próxima bipagem -> IHQ fica vinculado ao HP da mesma solicitação. Na congelação, a CO é recebida primeiro; a sobra volta à Recepção depois e é recebida como um HP comum, com número próprio (HP-0000/AA), sem vínculo obrigatório com a CO (vínculo em aberto com o HC).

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
- Alternativos: IHQ de material externo (bloco e lâmina de outra instituição, origem Paciente Externo) -> recebido com o material e o checklist pelo caminho IHQ externa (UC005), sem HP interno, informando a referência do material de origem; vai direto para a fila de IHQ (UC017).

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
- Fluxo: Buscar por nº interno, solicitação, prontuário ou nome -> Ver etapa atual e tempo nela, histórico de movimentações e rejeições, árvore frasco → blocos → lâminas com a descrição de cada amostra (ex.: lâmina A = base direita) e estágio do laudo (sem laudo, pré-laudo, aprovado aguardando liberação no AGHU, liberado) -> Responder a quem ligou.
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

## 2.1 Especificação — Sub-sistema: Fluxo analítico
Filas de trabalho: Congelação, Macroscopia, Processamento, IHQ, Microscopia e Arquivo. Não há fila nem setor de Citopatologia: a parte técnica da citologia é do Processamento (UC016) e a leitura e o laudo, da Microscopia.

### UC014 - Realizar Congelação
- Ator: Residente de plantão / Médico Patologista. (RF008, RF020, RF024)
- Pré-condição: CO recebido na Recepção (UC005), que acionou o residente de plantão, o patologista e o técnico. O CO está na fila da Congelação, separada da Microscopia, sempre urgente.
- Fluxo: Abrir o CO na fila da Congelação -> Sistema mostra, do AGHU e só para leitura, o nº interno (CO-0000/AA), a solicitação, o paciente, o registro (prontuário), o sexo, o material e a data -> Informar o residente, o patologista responsável e a quantidade de lâminas -> Escrever o laudo CO em texto livre -> "Copiar laudo" copia o texto para a área de transferência -> Usuário cola o laudo no AGHU, fora do sistema, e marca "laudo registrado no AGHU" (o sistema grava quem marcou e quando) -> "Concluir congelação" tira o CO da fila e o encerra, seguindo para o Arquivo. Etapas exibidas: Recepção → Congelação → Laudo → Copiado para o AGHU.
- Alternativos: Nova margem enviada pelo cirurgião -> chega como nova solicitação no AGHU e é recebida como um novo CO, pelo recebimento normal (UC001 a UC005); não há margem dentro do CO. Sobra do material -> volta à Recepção e é recebida como um HP comum, com número próprio (HP-0000/AA), sem vínculo obrigatório com o CO. Laudo alterado depois de marcado como registrado no AGHU -> a marcação é desfeita, para ser copiado de novo.
- Regras: No protótipo atual, o CO não passa por Macroscopia nem por Processamento (onde são feitas a coloração e a montagem está em aberto, seção 4). O sistema não escreve no AGHU. Não há horários dos passos, margens, "informado ao cirurgião" nem meta ou contador de 30 minutos. Depois de concluído, o CO não é mais editado.

[CARE-UC014] Congelação com laudo copiado
- Context: CO na fila da Congelação.
- Action: Registrar residente, patologista, lâminas e laudo; copiar o laudo; marcar o registro no AGHU; concluir.
- Result: CO encerrado, fora da fila, com o laudo e a marcação do AGHU gravados.
- Evaluation: O CO não aparece nas filas de Macroscopia, Processamento ou Microscopia; "Copiar laudo" sem texto fica desabilitado; concluir sem residente, patologista, lâminas, laudo ou marcação do AGHU é recusado; depois de concluído, editar é recusado.

### UC015 - Registrar Processamento (HP/HD)
- Ator: Técnico do Processamento. (RF008, RF010, RF025, RF026)
- Pré-condição: Exame HP ou HD encaminhado pela Macroscopia, com os cassetes (blocos) e as colorações especiais ("Col. Esp.") definidos lá.
- Fluxo: Receber o exame na fila do Processamento ("recebi") -> Sistema mostra os blocos só para leitura e propõe, por bloco, 1 lâmina HE + 1 lâmina de cada coloração especial da Macroscopia -> Informar o técnico responsável e ajustar as quantidades; "+ Lâmina" acrescenta outra lâmina (HE ou especial) no bloco -> Sistema calcula "Quantidade de blocos" e "QTDE Lâminas" -> "Encaminhar à Microscopia" grava a data de saída do processamento ("Data Saída do Processamento"; no HD, "SAÍDA") e leva as lâminas para a fila da Microscopia.
- Alternativos: Complemento pedido na Microscopia (novo recorte ou coloração especial) -> chega à fila do Processamento, gera novas lâminas no mesmo bloco e é concluído com a quantidade de lâminas novas e a data de conclusão (RF023).
- Regras: Não há data e responsável de cada etapa interna (histotécnico, inclusão, corte, coloração, montagem) nem laudo nesta etapa (18/11). O Processamento não altera a quantidade de blocos. Não há distribuição de lâminas por pessoa. Lâminas sem etiqueta no MVP.

[CARE-UC015] Lâminas por bloco
- Context: HP com blocos e colorações especiais registrados na Macroscopia.
- Action: Gerar a proposta de lâminas, permitir "+ Lâmina" e encaminhar.
- Result: Lâminas registradas por bloco, totais calculados e data de saída gravada.
- Evaluation: 3 blocos com GI geram por padrão 3 HE + 3 GI (6 lâminas); "+ Lâmina" no bloco A soma 7; o exame só é encaminhado com o técnico informado; depois do encaminhamento, o exame está na fila da Microscopia.

### UC016 - Registrar Processamento de Citologia (CG/CCV)
- Ator: Técnico do Processamento (CG) / Citotécnico (CCV). (RF008, RF014, RF026)
- Pré-condição: Exame CG ou CCV recebido na Recepção (sem Macroscopia).
- Fluxo CCV: Receber o exame na bancada do citopatológico, no Processamento -> Citotécnico cora e faz a triagem prévia, circulando as áreas alteradas -> Informar o citotécnico, a quantidade de lâminas e "triagem feita" -> Encaminhar à Microscopia, que grava a data de saída para o citopatologista.
- Fluxo CG: Receber o exame -> Líquidos são centrifugados -> Informar o técnico responsável, a quantidade de lâminas, "tem cell-block?" (sim/não) e o patologista destinado -> Encaminhar à Microscopia, que grava a data da saída.
- Alternativos: CG com cell-block -> o cell-block é registrado como um bloco, que passa pelas etapas do histopatológico, com as suas lâminas.
- Regras: A leitura e o laudo são feitos na Microscopia; no CCV, pelo citopatologista, com a data de digitação do laudo. Não há fila de Citopatologia nem distribuição de lâminas como registro separado. A citologia não tem revisão de peça.

[CARE-UC016] Citologia no Processamento
- Context: CG ou CCV na fila do Processamento.
- Action: Registrar os campos da aba CG ou CCV e encaminhar.
- Result: Exame na fila da Microscopia com as lâminas e a data de saída.
- Evaluation: Um CCV registra citotécnico, lâminas, triagem feita e a saída para o citopatologista; um CG com cell-block mostra o bloco na árvore da consulta; nenhum CG ou CCV aparece na Macroscopia.

### UC017 - Realizar Rotina da IHQ
- Ator: Técnico da IHQ. (RF008, RF010, RF013)
- Pré-condição: IHQ pedido na Microscopia (recebido na Recepção sem material, UC009) ou IHQ externa recebida na Recepção (UC005).
- Fluxo: Abrir o IHQ na fila de IHQ (situação "a fazer") -> Ver o HP de origem ("Nº HISTO") e a urgência -> Informar os blocos usados do HP, os anticorpos (lista fechada), o responsável e a quantidade de lâminas -> Situação "em andamento" -> Com as lâminas prontas, marcar "lâminas prontas" -> O IHQ segue para a fila da Microscopia (UC018).
- Alternativos: Nova rodada de anticorpos -> mesmo nº IH, nova rodada na fila.
- Regras: Sem etapas internas com data. O envio ao A.C. Camargo é decidido na Microscopia (RF023) e só é exibido aqui. O IHQ se liga só a HP.

[CARE-UC017] Rotina técnica da IHQ
- Context: IHQ na fila de IHQ.
- Action: Registrar blocos, anticorpos, responsável, lâminas e situação.
- Result: IHQ com lâminas prontas, na fila da Microscopia.
- Evaluation: A situação passa por a fazer, em andamento e lâminas prontas; não há campo de data por etapa; um IHQ urgente aparece no topo; o envio ao A.C. Camargo aparece só para leitura.

### UC018 - Laudar IHQ
- Ator: Médico Patologista, na Microscopia. (RF013, RF014)
- Pré-condição: IHQ com lâminas prontas (UC017), na fila da Microscopia.
- Fluxo: Abrir o IHQ na fila da Microscopia -> Ver o HP de origem e os anticorpos -> Registrar o resultado de cada anticorpo e o laudo próprio do IHQ -> Aprovar o laudo; o texto é copiado manualmente para o AGHU -> O HP de origem volta à fila da Microscopia para ser fechado.
- Regras: O IHQ tem nº e laudo próprios, pode ser liberado ou cancelado independentemente do HP, e se liga só a HP. Quem lauda o IHQ (o patologista do HP ou um dedicado) está em aberto (seção 4).

[CARE-UC018] Laudo próprio do IHQ
- Context: IHQ com lâminas prontas.
- Action: Registrar resultados e laudo do IHQ e devolver o HP de origem à fila.
- Result: IHQ laudado; HP de origem pronto para ser fechado.
- Evaluation: O laudo do IHQ fica separado do laudo do HP; cancelar o IHQ não cancela o HP; depois do laudo do IHQ, o HP de origem aparece na fila da Microscopia.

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
| Externo pela regulação aparece na lista como qualquer solicitação; caminho frasco, revisão ou IHQ externa escolhido na conferência (18/11) | UC005, UC009 |
| Urgência com destaque visual e aviso sonoro ou pop-up | UC001, UC005 |
| Congelação com fila própria, sem Macroscopia nem Processamento; laudo em texto livre copiado para o AGHU; sobra recebida como HP comum; nova margem é novo CO (visita de 16/09 e aba "Congela") | UC005, UC006, UC014 |
| Processamento sem data por etapa interna: recebi, lâminas por bloco e encaminhamento; blocos definidos na Macroscopia (18/11) | UC015 |
| Citologia na bancada do citopatológico, dentro do Processamento; leitura e laudo na Microscopia; sem fila de Citopatologia (fluxo TO-BE) | UC016 |
| IHQ com rotina técnica na fila de IHQ e laudo do patologista na Microscopia (fluxo TO-BE e aba IHQ) | UC017, UC018 |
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
- Deve existir vínculo entre o HP da sobra e o CO? Hoje são exames independentes (UC006, UC014).
- Na CCV, quem cora é a mesma pessoa que faz a triagem? A planilha tem uma única coluna "Citotécnico" (UC016).
- Na congelação, a coloração e a montagem são feitas pelo residente na bancada (visita de 16/09) ou no Processamento (fluxo TO-BE)? (UC014)
- O laudo da IHQ é feito pelo patologista que acompanha o HP ou por um patologista dedicado à IHQ? (UC018)
- Lista fechada de colorações especiais e de anticorpos (UC015, UC017).
