Sistema de acompanhamento de exames da Anatomia Patológica do HC-UFPE. Ele lê dados do AGHU (no MVP, pelo arquivo CSV oficial) mas não grava nele, e substitui a planilha do Teams, o livro de protocolo e as pranchetas. Usa a etiquetadora e o leitor de código de barras do setor. Escopo: Histopatológico (HP), Congelação (CO), Imunohistoquímico (IHQ), Citologia Geral (CG) e Cérvico-vaginal (CCV).

Esta versão consolida a Especificação Mínima do HC, os requisitos da equipe, as decisões da visita de 16/09 e das reuniões de validação ao SAP de 11/11 e 18/11, o fluxo TO-BE entregue pelo HC e a planilha interna (abas HP, HPDerm, IHQ, CG, CCV e Congela).

## 1. Requisitos Funcionais (RF)

### 1.1 Acesso

| ID | Título | Descrição | Prioridade |
| :--- | :--- | :--- | :---: |
| RF001 | Autenticação | O sistema deverá permitir o login via AD/LDAP do hospital. | Essencial |
| RF002 | Perfis de acesso | O sistema deverá oferecer perfis de acesso por função, de modo que cada perfil visualize apenas as telas e ações do seu setor. Perfis: recepção, macroscopista, técnico, residente, patologista e citotécnico. O login é validado no AD, e o perfil de cada pessoa é atribuído dentro do sistema por um administrador do próprio setor. A Recepção consulta o estágio do laudo (para informar prazos a pacientes e cirurgiões), sem acesso ao conteúdo de laudos ainda não liberados.<br>No MVP, não há restrição geral do que cada perfil visualiza; a única restrição é a Recepção não ver o texto de laudos ainda não liberados. | Essencial |

### 1.2 Entrada do exame (Recepção)

| ID | Título | Descrição | Prioridade |
| :--- | :--- | :--- | :---: |
| RF003 | Importação do AGHU | O sistema deverá permitir buscar a solicitação no AGHU por código de barras (ou digitação do código) e exibir prontuário, paciente, tipo de exame solicitado, área solicitante, descrição do material e quantidade de amostras. No MVP, os dados vêm do CSV oficial do AGHU (nº da solicitação pelos 7 primeiros dígitos, código do exame, quantidade de amostras e origem interna ou externa), com a descrição de cada amostra. Mostrar só os itens das 5 bancadas, usar os status do AGHU ("A coletar", "Coletado") em vez de "pendente", desmembrar solicitações com exames distintos (ex.: HP e IHQ). Não há recebimento parcial de amostras: se faltar alguma amostra de um exame, a solicitação é devolvida (RF011). | Essencial |
| RF004 | Recebimento e conferência | O sistema deverá permitir confirmar o recebimento do exame e identificar a urgência. A tela lista cada frasco com sua descrição topográfica (ex.: antro, corpo, ápice) e um checklist único do exame (sigla × conteúdo, descrição × frasco e nº de recipientes), com a opção "marcar todos" quando tudo confere. O recebimento só é concluído com o checklist completo e todas as amostras do exame presentes; havendo problema, abre a lista padronizada de não conformidades (RF011). | Essencial |
| RF005 | Identificador interno e etiquetas | O sistema deverá gerar identificador interno único (sigla do tipo + sequencial por ano) e imprimir etiquetas com código de barras/QR Code para a amostra. O número segue exatamente o padrão da planilha do setor: sigla + 4 dígitos + ano com 2 dígitos (ex.: HP-0001/26), com sequência própria por sigla, reiniciada a cada ano. Siglas: HP, HD (HP de dermatologia), IH, CG, CO, CV e RI (revisão), para ser escrito no cassete e usado na ordem do arquivo, e é gerado só na conclusão do recebimento. Exames distintos da mesma solicitação recebem nº e cancelamento próprios. A etiqueta traz o nº interno e o nome do paciente (Norma Zero), com reimpressão avulsa de uma amostra. | Essencial |
| RF006 | Exame externo | O sistema deverá permitir registrar a solicitação externa e indicar o solicitante. O externo chega pela regulação municipal: a AP envia os dados à regulação, que abre o prontuário, e a própria AP cadastra o exame no AGHU. No sistema, ele aparece na lista como qualquer solicitação, com origem Paciente Externo; não há pré-entrada. Na conferência, a Recepção pode informar a referência do exame de origem e o nº do agendamento no CMCE. | Essencial |
| RF007 | Ficha de Trabalho | O sistema deverá permitir a impressão da ficha de trabalho da Anatomia Patológica (versão aprimorada em relação à do AGHU). A ficha traz nº interno, paciente e descrição de cada amostra, e é impressa uma única vez, na Recepção, no recebimento; os demais setores registram o avanço e as anotações no sistema. | Essencial |
| RF021 | Dados complementares | Registrar clínica responsável, classificação de faturamento (geral, mama, colo) e nº de peças. Exames de Congelação entram automaticamente como urgentes, no topo da fila. | Essencial |
| RF022 | Etapa inicial do externo | Na conferência de um exame com origem Paciente Externo, a Recepção escolhe como o material chegou: frasco (fluxo normal), bloco ou lâmina para revisão (direto para a Microscopia, sem Macroscopia e Processamento) ou bloco e lâmina para IHQ (direto para o fila de IHQ), e marca as etapas já realizadas fora. | Importante |

### 1.3 Fluxo do exame

| ID | Título | Descrição | Prioridade |
| :--- | :--- | :--- | :---: |
| RF008 | Fluxo por tipo de exame | O sistema deverá conduzir o caso apenas pelas etapas previstas para o tipo específico de exame, conforme o fluxo de processo mapeado, incluindo a Revisão de Lâmina (direto para a Microscopia) e o IHQ solicitado pela Recepção. Caminhos: HP/HD: Recepção → Macroscopia → Processamento → Microscopia → Arquivo; CG/CCV: Recepção → Processamento (bancada do citopatológico) → Microscopia → Arquivo, sem Macroscopia; IHQ: Microscopia (pedido) ou Recepção (externo) → IHQ (rotina técnica) → Microscopia (laudo da IHQ e fechamento do HP) → Arquivo; CO: Recepção → Congelação → Arquivo, com a sobra recebida na Recepção como HP comum. | Essencial |
| RF009 | Registro das etapas | O sistema deverá permitir que cada setor/área registre a sua etapa com data/hora e responsável. O registro é por setor, não por passo interno: no Processamento, não há data e responsável de cada etapa técnica (RF026). | Essencial |
| RF010 | Encaminhamento e filas de trabalho | O sistema deverá disponibilizar a cada setor/área uma fila de casos pendentes, com as urgências identificadas no topo, e registrar o encaminhamento entre setores/áreas (envio e recebimento). Filas de trabalho: Congelação, Macroscopia, Processamento, IHQ, Microscopia e Arquivo. Não há fila nem setor de Citopatologia: a parte técnica da citologia é feita no Processamento e a leitura, na Microscopia. Em cada grupo (urgente / comum), a fila segue a ordem de chegada; o envio e o recebimento são feitos pelo leitor ou pelo nº digitado, substituindo o livro de protocolo e as pranchetas. | Essencial |
| RF011 | Não conformidade e devolução | O sistema deverá permitir o registro de não conformidades com motivo padronizado e a devolução do material à origem, em qualquer etapa. Os motivos vêm de uma lista (ex.: falta de formol, recipiente violado, volume divergente), com "Outros" e texto livre como opção secundária. Emitir termo impresso de não conformidade. A rejeição fica no histórico mesmo que a amostra volte corrigida com o mesmo nº de solicitação. Antes do início da digitação na macroscopia, a devolução estorna o recebimento (a solicitação volta a "Coletado"); depois, o exame precisa ser cancelado e uma nova solicitação aberta. Um exame estornado, quando a amostra volta corrigida, é recebido de novo com o mesmo nº interno. Material que chega sem solicitação ou sem etiqueta do AGHU também é registrado, com um identificador próprio da ocorrência. | Essencial |
| RF012 | Encaminhamentos e retornos | O sistema deverá permitir encaminhamentos e retornos a setores/áreas anteriores, para ajustes/correções ou conforme o fluxo de processo mapeado. Os retornos técnicos (RF023) são separados dos retornos por falha física ou de identificação, que bloqueiam o exame até a reanálise. | Essencial |
| RF013 | IHQ-HP vinculado | O sistema deverá permitir vincular exame do tipo IHQ a um HP, sendo que o IHQ possui laudo próprio. O IHQ tem nº próprio (IH-0000/AA), mesmo quando usa blocos do HP, se liga só a HP e pode ser liberado ou cancelado sem depender do HP. A rotina técnica é feita na fila de IHQ, com os campos da aba IHQ: HP de origem ("Nº HISTO"), blocos usados do HP, anticorpos (lista; a planilha tem até 19), responsável, quantidade de lâminas e urgência; a situação na fila é a fazer, em andamento ou lâminas prontas, sem etapas internas com data. O envio ao A.C. Camargo é decidido na Microscopia (RF023) e só é exibido na IHQ. Com as lâminas prontas, o IHQ vai à fila da Microscopia, onde o patologista escreve o laudo do IHQ (resultado de cada anticorpo); depois, o HP de origem volta para ser fechado. Novas rodadas mantêm o mesmo nº. IHQ de material externo (bloco ou lâmina de outra instituição) é recebido sem HP interno, com a referência do material de origem; o IHQ pedido depois, com o bloco já no serviço, é recebido sem conferência física. | Essencial |
| RF014 | Laudo e conclusão | O sistema deverá permitir o registro do laudo da Macroscopia e do laudo final (residente → aprovação do patologista) e o encerramento do caso com data e patologista responsável. Residentes redigem e salvam laudos preliminares de macroscopia e microscopia (estados: pré-laudo, em discussão, aprovado; desfechos: amostra insuficiente, laudo provisório); só o patologista libera. Com vários frascos, a descrição e a conclusão ficam na primeira amostra e as demais recebem "idem amostra 1". O laudo é escrito no sistema, em texto livre, e enviado ao AGHU por cópia do texto ou como PDF anexado. O exame só é encerrado quando o laudo aparece liberado no AGHU (status lido do AGHU). A tela de microscopia mostra a macroscopia de cada amostra para conferência; o patologista pode corrigir a macroscopia ou devolvê-la ao técnico. Na citologia (CG/CCV), a leitura e o laudo são feitos na Microscopia; no CCV, pelo citopatologista, com a data de digitação do laudo registrada.<br>A liberação é a aprovação do patologista no sistema; a assinatura digital fica fora do MVP. | Essencial |
| RF015 | Máscaras de laudo | O sistema deverá permitir que os laudos da Macroscopia sejam registrados com base em máscaras pré-configuráveis. As máscaras são por tipo de material (ex.: próstata, mama, gástrico), e o usuário altera só as medidas. | Essencial |
| RF016 | Impressão dos laudos | O sistema deverá permitir copiar e colar os laudos emitidos e imprimi-los em formato PDF. O PDF exportado pode ser anexado no AGHU pela opção "incluir documento". | Essencial |
| RF017 | Laudo externo | O sistema deverá permitir a inserção do PDF recebido do laudo realizado por empresa externa. | Essencial |
| RF023 | Solicitação de complementos | Na Microscopia, pedir complemento do tipo novo recorte, coloração especial, revisão da peça (só HP/HD), IHQ ou rede terceirizada. Cada pedido tem tipo, detalhe (bloco e coloração), quem pediu, data do pedido, quantidade de lâminas novas e data de conclusão. Novo recorte e coloração especial são feitos no Processamento e geram novas lâminas no mesmo bloco; a revisão da peça vai para a Macroscopia; o IHQ vai para a fila de IHQ. A data de conclusão corresponde às colunas "Material complementa?" / "Data saída complemento" e "Novo Recorte/coloração esp." / "Data Saída do Recorte" da planilha. Enquanto há pedido aberto, o exame fica "aguardando complemento". | Essencial |
| RF024 | Fluxo de congelação | A Congelação (CO, laboratório 205) tem fila própria, CONGELACAO, separada da Microscopia e sempre urgente. Ao receber um CO, a Recepção aciona o residente de plantão, o patologista e o técnico. No protótipo atual, o CO não passa por Macroscopia nem por Processamento. Os campos são os da aba "Congela": do AGHU, só para leitura, o nº interno (CO-0000/AA), a solicitação, o paciente, o registro (prontuário), o sexo, o material e a data; no sistema, o residente, o patologista responsável e a quantidade de lâminas. O laudo CO é escrito em texto livre no sistema; "Copiar laudo" copia o texto para a área de transferência, o usuário o cola no AGHU e marca "laudo registrado no AGHU" (o sistema guarda quem marcou e quando). "Concluir congelação" tira o CO da fila e o encerra. Não há horários dos passos, margens dentro do CO, "informado ao cirurgião" nem meta ou contador de 30 minutos. Uma nova margem é uma nova solicitação no AGHU, recebida como novo CO. A sobra volta à Recepção e é recebida como HP comum (HP-0000/AA), sem vínculo obrigatório com o CO. | Essencial |
| RF025 | Registro da macroscopia | Registrar os cassetes, identificados por letra sequencial (A, B, C…) ou por letra e número conforme a topografia (B1 a B8), com fragmentos de 1 a 10 ou "vários"; o tipo de processamento (histotécnico ou manual); a coloração especial; e se houve sobra. A quantidade de cassetes/blocos é definida na Macroscopia (18/11) e chega ao Processamento só para leitura. A coloração especial anotada na Macroscopia (coluna "Col. Esp.", ex.: GI = Giemsa) vale para todos os cassetes do exame e vem de uma lista fechada, a ser enviada pelo HC. | Essencial |
| RF026 | Registro do processamento | No HP/HD, o técnico registra só que recebeu o exame, as lâminas geradas por bloco e o encaminhamento (18/11); não há data e responsável de cada etapa interna (histotécnico, inclusão, corte, coloração, montagem) nem laudo nesta etapa. Campos: técnico responsável e, por bloco, a lista de lâminas, cada uma com coloração (HE ou especial) e quantidade. Padrão automático: 1 lâmina HE por bloco + 1 lâmina por bloco para cada coloração especial pedida na Macroscopia; "+ Lâmina" acrescenta outra no bloco. Os totais ("Quantidade de blocos" e "QTDE Lâminas") são calculados. "Encaminhar à Microscopia" grava a data de saída do processamento ("Data Saída do Processamento"; na aba HPDerm, "SAÍDA"), e as lâminas vão para a fila da Microscopia, sem distribuição por pessoa (o antigo RF027, "Distribuição de lâminas", foi absorvido por este requisito). Na citologia, a parte técnica é feita na bancada do citopatológico, dentro do Processamento: no CCV, citotécnico (cora e faz a triagem prévia, circulando as áreas alteradas), quantidade de lâminas, triagem feita e data de saída para o citopatologista, gravada ao encaminhar; no CG, técnico responsável, quantidade de lâminas, "tem cell-block?", data da saída e patologista destinado. Líquidos são centrifugados, e o cell-block passa pelas etapas do histopatológico.<br>No MVP, as lâminas não têm etiqueta; o nº é escrito à mão. | Essencial |
| RF029 | Responsável pela etapa | Ao abrir um exame para registrar uma etapa, o profissional passa a ser o responsável por ela. Quem abrir o mesmo exame vê o aviso "em edição por [nome]" e fica só com leitura até a edição ser concluída, cancelada ou transferida. | Importante |

### 1.4 Consulta, indicadores e alertas

| ID | Título | Descrição | Prioridade |
| :--- | :--- | :--- | :---: |
| RF018 | Consulta e histórico | O sistema deverá permitir buscar o exame por identificador interno, código de barras, nº da solicitação, nome ou prontuário e visualizar a etapa atual e o histórico completo de movimentações (quem, quando, onde). A consulta também mostra a árvore frasco → blocos → lâminas (pedida em 11/11). | Essencial |
| RF019 | Indicadores | O sistema deverá fornecer indicadores relevantes de acompanhamento, tais como: quantidade de amostras em análise, quantidade de exames realizados dentro e fora do prazo e quantidade de solicitações rejeitadas/canceladas. Inclui o relatório de não conformidades por motivo. | Essencial |
| RF020 | Alertas | O sistema deverá emitir alertas relevantes, como, por exemplo, novas solicitações do tipo Congelação. No MVP, o alerta é o destaque da Congelação no topo da lista da Recepção; ao receber o CO, a Recepção aciona o residente de plantão, o patologista e o técnico, como hoje. | Essencial |
| RF030 | Painel de urgências | Lista das urgências ainda não liberadas, com etapa atual e tempo decorrido, visível para todos os perfis. | Importante |

### 📌 Legenda de Níveis de Prioridade:
- **Essencial (Alta):** Funcionalidade indispensável para o funcionamento básico da aplicação. Sem ela, o sistema não pode ir para produção (ex: autenticação, cadastros base).
- **Importante (Média):** Funcionalidade que agrega valor significativo ao negócio e melhora o fluxo de trabalho, mas cuja ausência temporária não impede a operação mínima (ex: relatórios, filtros avançados).
- **Desejável (Baixa):** Funcionalidade complementar, melhoria estética ou recurso secundário que pode ser implementado em sprints futuras (ex: temas visuais, atalhos de teclado).

## 2. Requisitos Não Funcionais (RNF)

| ID | Categoria | Descrição |
| :--- | :--- | :--- |
| RNF001 | Segurança | O sistema deverá autenticar os usuários por token com expiração e controlar o acesso por perfil (RBAC). |
| RNF002 | Auditoria / LGPD | O sistema deverá registrar auditoria das alterações (usuário, data/hora, valor anterior e posterior). |
| RNF003 | Integração | O sistema deverá utilizar o AGHU exclusivamente para leitura e continuar operando em caso de indisponibilidade do AGHU, com nova tentativa posterior. |
| RNF004 | Rastreabilidade | O sistema deverá manter o histórico de movimentações imutável, registrando em toda transição de etapa o usuário autenticado e a data/hora. |
| RNF005 | Integridade | O sistema deverá garantir identificadores únicos (sem duplicidade, mesmo com uso simultâneo) e controlar a edição concorrente do mesmo registro. |
| RNF006 | Desempenho | O sistema deverá responder a consultas e leituras de código em poucos segundos, com uso simultâneo dos setores. |
| RNF007 | Usabilidade | O sistema deverá apresentar interface com as siglas e os termos do setor, destaque visual das urgências e campos obrigatórios que impeçam concluir a etapa incompleta. |
| RNF008 | Compatibilidade | O sistema deverá funcionar com leitor de código de barras/QR, impressora térmica de etiquetas do setor e navegadores atuais. |

## 3. Detalhamento SDD (CARE)
Para cada requisito, a implementação deve seguir o padrão:

### 3.1 Acesso

#### [CARE-RF001] Autenticação
* **Context (Contexto)**: LDAP/AD do hospital acessível com credencial de serviço.
* **Action (Ação)**: Criar middleware de autenticação que valide usuário e senha no AD.
* **Result (Resultado)**: Token com expiração gerado em caso de sucesso (RNF001); código 401 em falha.
* **Evaluation (Avaliação)**: Testes de login válido, senha inválida, token expirado e AD indisponível.

#### [CARE-RF002] Perfis de acesso
* **Context (Contexto)**: RF001 implementado; perfis cadastrados. No MVP, sem restrição geral do que cada perfil vê; só o texto de laudos não liberados é escondido da Recepção.
* **Action (Ação)**: Associar perfis aos usuários e restringir telas e ações; dar à Recepção a consulta do estágio do laudo sem o conteúdo.
* **Result (Resultado)**: Ação fora do perfil retorna 403.
* **Evaluation (Avaliação)**: Cada perfil acessa as rotas permitidas e é barrado nas demais; a Recepção vê o estágio de um laudo em digitação, mas não o texto.

### 3.2 Entrada do exame (Recepção)

#### [CARE-RF003] Importação do AGHU
* **Context (Contexto)**: Arquivo CSV oficial do AGHU disponível para leitura (RNF003).
* **Action (Ação)**: Importar o CSV, mapear solicitação, exame, amostras e origem, e criar a tela de recebimento com a lista de amostras.
* **Result (Resultado)**: Exames criados com as amostras recebidas, data, hora e usuário, um por tipo de exame da solicitação.
* **Evaluation (Avaliação)**: A busca por código de barras e pela digitação do código retorna a mesma solicitação, com prontuário, paciente, tipo de exame, área solicitante, descrição do material e quantidade de amostras; uma solicitação com HP, IHQ e sorologia gera um HP e um IHQ e ignora a sorologia; com 3 amostras esperadas e só 2 presentes, o recebimento não é concluído e a solicitação segue para devolução; todas as linhas da mesma solicitação são carregadas; o status exibido é o do AGHU.

#### [CARE-RF004] Recebimento e conferência
* **Context (Contexto)**: Tela de recebimento disponível (RF003).
* **Action (Ação)**: Exibir cada frasco com a descrição topográfica e o checklist único do exame, com "marcar todos" e acesso à lista de não conformidades.
* **Result (Resultado)**: Recebimento concluído com o checklist completo e urgência definida.
* **Evaluation (Avaliação)**: Um pedido com 3 frascos mostra as 3 descrições; "marcar todos" marca os 3 itens do checklist; com um item desmarcado, o recebimento não é concluído; ao indicar problema, o fluxo segue para o RF011.

#### [CARE-RF005] Identificador interno e etiquetas
* **Context (Contexto)**: Tabela de sequências por tipo e ano criada; layout de etiqueta validado com a equipe.
* **Action (Ação)**: Gerar o próximo número na conclusão do recebimento, dentro de uma transação, e enviar a etiqueta à etiquetadora.
* **Result (Resultado)**: Número no padrão da planilha (ex.: HP-0001/26, HD-0001/26, CV-0001/26); etiqueta com código legível, nº interno e nome do paciente.
* **Evaluation (Avaliação)**: 50 recebimentos simultâneos sem números repetidos; teste da virada de ano; reimpressão de uma única amostra; cancelar o IHQ não altera o HP da mesma solicitação; a etiqueta, quando lida, abre o exame correto.

#### [CARE-RF006] Exame externo
* **Context (Contexto)**: A AP cadastrou o exame no AGHU depois que a regulação abriu o prontuário; o material espera na Recepção até a solicitação aparecer.
* **Action (Ação)**: Receber a solicitação com origem Paciente Externo pela lista, como qualquer outra, informando, se houver, a referência do exame de origem e o nº do agendamento no CMCE.
* **Result (Resultado)**: Exame recebido e marcado como externo, com a referência de origem e o nº CMCE gravados.
* **Evaluation (Avaliação)**: Uma solicitação externa aparece na lista sem nenhum cadastro prévio no sistema; referência e nº CMCE enviados para uma origem que não é Paciente Externo são recusados.

#### [CARE-RF007] Ficha de Trabalho
* **Context (Contexto)**: Modelo de ficha validado com a equipe.
* **Action (Ação)**: Gerar a ficha em PDF na conclusão do recebimento e bloquear a impressão nos demais setores.
* **Result (Resultado)**: Ficha com nº interno, paciente e descrição de cada amostra.
* **Evaluation (Avaliação)**: A ficha de um exame com várias amostras confere com os dados recebidos; o perfil da Macroscopia não tem a opção de imprimir.

#### [CARE-RF021] Dados complementares
* **Context (Contexto)**: Exame recebido.
* **Action (Ação)**: Incluir os campos de clínica, faturamento e nº de peças.
* **Result (Resultado)**: Dados usados nas filas e na consulta; CO já entra como urgente.
* **Evaluation (Avaliação)**: Um exame CO é criado urgente e no topo da fila; edições ficam registradas (RNF002).

#### [CARE-RF022] Etapa inicial do externo
* **Context (Contexto)**: RF006 implementado.
* **Action (Ação)**: Na conferência de um exame com origem Paciente Externo, escolher como o material chegou (frasco, revisão ou IHQ externa) e marcar as etapas feitas fora.
* **Result (Resultado)**: Frasco segue o fluxo normal; revisão (só HP) entra direto na Microscopia; IHQ externa (só IHQ) entra direto no fila de IHQ.
* **Evaluation (Avaliação)**: Um HP externo de revisão começa na Microscopia; uma IHQ externa começa no fila de IHQ; o caminho enviado para origem interna, ou revisão em exame que não é HP, é recusado com 422.

### 3.3 Fluxo do exame

#### [CARE-RF008] Fluxo por tipo de exame
* **Context (Contexto)**: Caminhos por tipo definidos em `04-modelo-dados.md` ("Caminho por tipo").
* **Action (Ação)**: Definir as transições permitidas por tipo.
* **Result (Resultado)**: O exame só avança para as etapas do seu tipo.
* **Evaluation (Avaliação)**: Um CCV ou CG não passa pela Macroscopia; um CO não passa por Macroscopia, Processamento nem Microscopia; uma Revisão de Lâmina vai direto para a Microscopia; um IHQ volta à Microscopia para o laudo.

#### [CARE-RF009] Registro das etapas
* **Context (Contexto)**: Exame com etapa atual definida.
* **Action (Ação)**: Registrar a conclusão da etapa com data/hora e o usuário autenticado.
* **Result (Resultado)**: Etapa registrada no histórico (RNF004).
* **Evaluation (Avaliação)**: Cada etapa concluída aparece no histórico com data, hora e responsável.

#### [CARE-RF010] Encaminhamento e filas de trabalho
* **Context (Contexto)**: Exames com nº interno, etapa atual e urgência.
* **Action (Ação)**: Criar as ações "Encaminhar" e "Receber" (pelo leitor ou pelo nº digitado) e as filas Congelação, Macroscopia, Processamento, IHQ, Microscopia e Arquivo.
* **Result (Resultado)**: Passagem registrada dos dois lados; fila ordenada por urgência e depois por chegada.
* **Evaluation (Avaliação)**: O histórico aparece correto na consulta (RF018); ordem correta com exames urgentes e comuns de datas diferentes; não existe fila de Citopatologia, e um CCV aparece no Processamento e depois na Microscopia.

#### [CARE-RF011] Não conformidade e devolução
* **Context (Contexto)**: Lista de motivos cadastrada; exame em qualquer etapa.
* **Action (Ação)**: Registrar a não conformidade com motivo (ou "Outros" com texto), emitir o termo e aplicar estorno ou cancelamento conforme a etapa.
* **Result (Resultado)**: Exame devolvido ou cancelado, com a rejeição mantida no histórico.
* **Evaluation (Avaliação)**: Devolução antes da macroscopia volta a "Coletado" sem consumir nº interno; depois da digitação na macroscopia, só o cancelamento é oferecido; um exame estornado é recebido de novo com o mesmo nº; um material sem solicitação gera ocorrência com identificador próprio; a rejeição continua no histórico quando a amostra retorna corrigida.

#### [CARE-RF012] Encaminhamentos e retornos
* **Context (Contexto)**: Exame em etapa posterior à Recepção.
* **Action (Ação)**: Criar as ações de retorno técnico e de retorno por erro.
* **Result (Resultado)**: O retorno por erro bloqueia o exame até a reanálise; o retorno técnico segue o RF023.
* **Evaluation (Avaliação)**: Um retorno por troca de peça bloqueia o exame; um pedido de recorte não bloqueia.

#### [CARE-RF013] IHQ-HP vinculado
* **Context (Contexto)**: IHQ pedido na Microscopia ou recebido como externo na Recepção.
* **Action (Ação)**: Gerar o nº do IHQ ligado ao HP; na fila de IHQ, registrar blocos, anticorpos, responsável, quantidade de lâminas e situação; na Microscopia, registrar o laudo próprio do IHQ e devolver o HP de origem para ser fechado.
* **Result (Resultado)**: IHQ com nº e laudo próprios, ligado só ao HP.
* **Evaluation (Avaliação)**: Duas rodadas de anticorpos mantêm o mesmo nº; a rotina passa por a fazer, em andamento e lâminas prontas, sem datas por etapa; com as lâminas prontas, o IHQ aparece na fila da Microscopia; o HP é liberado com o IHQ ainda em análise; cancelar o IHQ não cancela o HP; o envio ao A.C. Camargo aparece na IHQ só para leitura.

#### [CARE-RF014] Laudo e conclusão
* **Context (Contexto)**: Exame na Macroscopia ou na Microscopia. A liberação é a aprovação do patologista no sistema.
* **Action (Ação)**: Registrar o texto e os estados do laudo, exibir a macroscopia de cada amostra na tela de microscopia, e registrar a aprovação do patologista e o encerramento.
* **Result (Resultado)**: Exame encerrado com data de liberação e patologista responsável.
* **Evaluation (Avaliação)**: Um residente não consegue liberar o laudo; com 6 amostras, as amostras 2 a 6 recebem "idem amostra 1"; a tela de microscopia mostra a macroscopia de cada amostra; o laudo de um CCV registra o citopatologista e a data de digitação.

#### [CARE-RF015] Máscaras de laudo
* **Context (Contexto)**: Exemplos de máscaras enviados pelo setor.
* **Action (Ação)**: Permitir escolher a máscara pelo tipo de material e preencher as medidas.
* **Result (Resultado)**: Texto da descrição macroscópica gerado.
* **Evaluation (Avaliação)**: O texto gerado para próstata, mama e gástrico confere com os exemplos do setor.

#### [CARE-RF016] Impressão dos laudos
* **Context (Contexto)**: Laudo liberado.
* **Action (Ação)**: Gerar o PDF do laudo e oferecer a cópia do texto.
* **Result (Resultado)**: PDF disponível para impressão e para anexar no AGHU; texto pronto para colar.
* **Evaluation (Avaliação)**: O PDF e o texto copiado conferem com o laudo registrado.

#### [CARE-RF017] Laudo externo
* **Context (Contexto)**: Exame enviado à rede terceirizada (RF023).
* **Action (Ação)**: Permitir anexar o PDF recebido ao exame.
* **Result (Resultado)**: PDF disponível na consulta do exame.
* **Evaluation (Avaliação)**: O PDF anexado abre a partir da consulta do exame.

#### [CARE-RF023] Solicitação de complementos
* **Context (Contexto)**: Diagnóstico não fechado, na Microscopia.
* **Action (Ação)**: Criar o pedido com tipo, detalhe (bloco e coloração), quem pediu e data; concluir com a quantidade de lâminas novas e a data de conclusão.
* **Result (Resultado)**: Pedido na fila do setor de destino; exame aguardando complemento até a conclusão.
* **Evaluation (Avaliação)**: Um novo recorte e uma coloração especial vão ao Processamento e geram lâminas no mesmo bloco; a revisão da peça vai à Macroscopia; a citologia não oferece revisão de peça; a data de conclusão aparece na consulta.

#### [CARE-RF024] Fluxo de congelação
* **Context (Contexto)**: Exame CO recebido na Recepção; equipe de plantão acionada pela Recepção.
* **Action (Ação)**: Registrar residente, patologista e quantidade de lâminas; escrever o laudo, copiar o texto, colar no AGHU e marcar o registro; concluir a congelação.
* **Result (Resultado)**: CO encerrado, fora da fila da Congelação, seguindo para o Arquivo. A sobra, quando volta, é recebida como um HP comum, com número próprio.
* **Evaluation (Avaliação)**: Um CO recebido entra na fila da Congelação, urgente, e nunca na de Macroscopia, Processamento ou Microscopia; os dados do AGHU aparecem só para leitura; "Copiar laudo" leva o texto à área de transferência; a conclusão sem laudo ou sem a marcação do AGHU é recusada; uma nova margem é um novo CO, recebido pela lista.

#### [CARE-RF025] Registro da macroscopia
* **Context (Contexto)**: Exame HP ou HD na Macroscopia; lista fechada de colorações especiais cadastrada.
* **Action (Ação)**: Criar o formulário de cassetes, fragmentos, processamento, coloração especial do exame e sobra.
* **Result (Resultado)**: Cassetes e colorações especiais disponíveis para o Processamento, só para leitura.
* **Evaluation (Avaliação)**: Exame com cassetes A, B1 e B2, um deles com "vários" fragmentos, e sobra registrada; um GI anotado vale para os 3 cassetes; o Processamento não altera a quantidade de cassetes.

#### [CARE-RF026] Registro do processamento
* **Context (Contexto)**: Cassetes e colorações especiais registrados na Macroscopia, ou exame de citologia recebido. Lâminas sem etiqueta no MVP.
* **Action (Ação)**: Registrar o recebimento, o técnico e as lâminas por bloco (ou, na citologia, os campos de CG e CCV) e encaminhar à Microscopia.
* **Result (Resultado)**: Lâminas registradas com coloração e quantidade, totais calculados e data de saída gravada; exame na fila da Microscopia.
* **Evaluation (Avaliação)**: Um HP com 3 blocos e GI na Macroscopia gera por padrão 6 lâminas (3 HE + 3 GI); "+ Lâmina" acrescenta uma no bloco; não há campos de data por etapa interna; "Encaminhar à Microscopia" grava a data de saída; um CCV registra citotécnico, triagem feita e saída para o citopatologista; um CG com cell-block registra o bloco com as suas lâminas.

#### [CARE-RF029] Responsável pela etapa
* **Context (Contexto)**: Usuários autenticados (RF001) e exames com etapas registráveis.
* **Action (Ação)**: Ao iniciar uma edição, reservar a etapa para o usuário; mostrar aos demais quem está editando; liberar a reserva ao salvar, cancelar, expirar o tempo configurado ou transferir a responsabilidade.
* **Result (Resultado)**: Só uma pessoa edita a etapa por vez; os demais veem o responsável e acessam em modo leitura.
* **Evaluation (Avaliação)**: Com dois usuários abrindo o mesmo exame, o segundo vê o aviso com o nome do primeiro e não consegue salvar; após o primeiro salvar, o segundo consegue editar.

### 3.4 Consulta, indicadores e alertas

#### [CARE-RF018] Consulta e histórico
* **Context (Contexto)**: Exames com histórico de etapas e materiais registrados.
* **Action (Ação)**: Criar a busca pelos cinco identificadores e a árvore frasco → blocos → lâminas.
* **Result (Resultado)**: Etapa atual, histórico completo e árvore dos materiais.
* **Evaluation (Avaliação)**: As cinco formas de busca retornam o mesmo exame; a árvore de um HP com 3 blocos, cada um com 1 HE, e uma coloração especial em um deles mostra os 3 blocos e as 4 lâminas.

#### [CARE-RF019] Indicadores
* **Context (Contexto)**: Datas das etapas e não conformidades registradas.
* **Action (Ação)**: Calcular os indicadores por período.
* **Result (Resultado)**: Relatório com amostras em análise, prazos, rejeições/cancelamentos e não conformidades por motivo.
* **Evaluation (Avaliação)**: Indicadores conferidos contra dados de teste calculados à mão.

#### [CARE-RF020] Alertas
* **Context (Contexto)**: Solicitação de Congelação lida do AGHU.
* **Action (Ação)**: Destacar a Congelação no topo da lista da Recepção.
* **Result (Resultado)**: A Recepção vê a Congelação primeiro e aciona a equipe de plantão.
* **Evaluation (Avaliação)**: Uma Congelação não recebida aparece antes das demais solicitações, com o selo de urgente.

#### [CARE-RF030] Painel de urgências
* **Context (Contexto)**: Exames marcados como urgentes.
* **Action (Ação)**: Criar o painel com etapa atual e tempo decorrido.
* **Result (Resultado)**: Visível para todos os perfis.
* **Evaluation (Avaliação)**: Urgências liberadas saem do painel.

## 4. Fora do MVP (candidatos a versões futuras)
- Impressão de etiquetas para blocos e lâminas.
- Painel avançado de KPIs (tempo médio por etapa, produtividade por setor/profissional, exames fora do prazo por tipo).
- Alertas de estagnação e de prazo próximo do vencimento (incluindo os limites de 20 dias internos e 60 dias do Ministério da Saúde).
- Localização física e controle de armazenamento de blocos, lâminas, fichas e sobras (arquivo).
- Assinatura digital do laudo.
- Controle geral do que cada perfil visualiza (restrição de telas por perfil, RF002). No MVP, só o texto de laudos não liberados é escondido da Recepção.
- Notificações por e-mail ou mensagem de laudos emitidos e liberados.
- Busca avançada e exportação de dados para pesquisa e estatística.
- Preenchimento do Siscan, que continua manual, feito pela Recepção após o laudo.

## 5. Pendências a validar com a equipe
- Com que frequência ler as novas solicitações do AGHU sem sobrecarregar o banco de produção? (RF003, RNF003)
- Deve existir vínculo entre o HP da sobra e o CO? Hoje são exames independentes, cada um com o seu número. (RF024)
- A revisão de lâmina ou bloco externo (regulação) recebe nº RI, como a revisão de caso do HC na planilha, ou nº HP? (RF008)
- A passagem da Recepção para a bancada usa bipagem de saída e de entrada, senha do técnico ou tela de distribuição? Há leitor de código de barras fora da Recepção? (RF010)
- Em que momento exato a devolução deixa de ser estorno e passa a exigir cancelamento: mudança para a área executora ou início da digitação na macroscopia? (RF011)
- Como tratar a falta ou inversão de peça percebida só na macroscopia? (RF011, RF012)
- Lista fechada de colorações especiais (cerca de 20) e de anticorpos (cerca de 105), e os exemplos de máscaras macroscópicas. (RF013, RF015, RF025)
- Na CCV, quem cora é a mesma pessoa que faz a triagem? A planilha tem uma única coluna "Citotécnico". (RF026)
- Na congelação, a coloração e a montagem são feitas pelo residente na bancada (visita de 16/09) ou no Processamento (fluxo TO-BE)? (RF024)
- O laudo da IHQ é feito pelo patologista que acompanha o HP ou por um patologista dedicado à IHQ? (RF013)
- O laudo do IHQ usa lista suspensa com os cerca de 105 anticorpos ou texto padrão com inserção guiada dos resultados? (RF013)
- A etapa ARQUIVAR do fluxo deve ser registrada no MVP como status final, mesmo sem a localização física? (RF014)