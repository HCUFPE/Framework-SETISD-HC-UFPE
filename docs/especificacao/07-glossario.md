# Glossário e Referências

## 1. Termos Técnicos
* **HIS**: Hospital Information System.
* **TISS**: Troca de Informação de Saúde Suplementar.
* **AGHU**: Aplicação de Gestão para Hospitais Univesitários
* **AD**: Active Directory

## 2. Termos da Anatomia Patológica
* **Bancada**: área de trabalho por tipo de exame. A Anatomia Patológica tem 5: HP, CO, IHQ, CG e CCV.
* **HP**: exame histopatológico, feito em fragmentos ou peças de tecido.
* **CO**: congelação, exame intraoperatório de resposta rápida ao Bloco Cirúrgico.
* **IHQ**: imuno-histoquímica, exame com anticorpos feito a partir de um bloco. O nº interno usa o prefixo `IH`.
* **CG**: citologia geral, feita em líquidos ou lâminas.
* **CCV**: citologia cérvico-vaginal.
* **Solicitação**: pedido de exame criado no AGHU, identificado por `codigo_solicitacao` (6 ou 7 dígitos).
* **Número da amostra (`numero_amostra`)**: número de cada amostra dentro da solicitação no AGHU. Pode ter lacunas.
* **Laboratório (`codigo_lab`)**: código do AGHU que define a bancada: 207 = HP, 203 = CG, 139 = CCV, 205 = CO, 209 = IHQ.
* **Sigla do exame (`sigla_exame`)**: identifica o exame no AGHU (ex.: APECR, CCVM, CONGE, IMUHI). Só o descreve; não define a bancada.
* **Status do item**: situação do item no AGHU: A COLETAR (AC), EM COLETA (EC), COLETADO (CO), AREA EXECUTORA (AE), PENDENTE (PE), EXECUTANDO (EX), LIBERADO (LI) e CANCELADO (CA).
* **Especialidade**: clínica responsável pelo pedido. Corresponde à coluna "clínica" da planilha.
* **Unidade**: andar ou ambulatório de origem do pedido.
* **Paciente Externo**: origem no AGHU. Sempre vem sem especialidade e pode vir sem prontuário.
* **Referência ao HP**: indicação do HP de origem em uma IHQ, no formato `HP-AAAA/N` (ex.: `HP-2025/24`).
* **CMCE**: sistema de agendamento da SES-PE. O nº da solicitação no CMCE não vem do AGHU.
* **SISCAN**: sistema de informação do câncer, do Ministério da Saúde.
* **Nº interno**: identificador do exame na Anatomia Patológica, no formato da planilha `SIGLA-0000/AA` (ex.: `HP-0001/26`, `HD-0001/26`, `CO-0001/26`, `IH-0001/26`, `CG-0001/26`, `CV-0001/26`). A sequência é independente por sigla e reinicia a cada ano.
* **Não conformidade**: problema encontrado na conferência (ex.: amostra sem etiqueta do AGHU) que faz o material ser devolvido ao setor de origem, sem gerar nº interno.
* **Macroscopia**: etapa de avaliação a olho nu da peça, com sua descrição e a seleção dos fragmentos a processar.
* **Cassete / bloco**: pequeno recipiente identificado que guarda os fragmentos de tecido; depois da inclusão, é o bloco. A quantidade é definida na Macroscopia.
* **Cell-block**: bloco feito a partir do sedimento de uma amostra líquida (CG), processado como um bloco de tecido.
* **Filas de trabalho**: Congelação, Macroscopia, Processamento, IHQ, Microscopia e Arquivo. Não há fila nem setor de Citopatologia.
* **Congelação (fila)**: fila própria do CO, separada da Microscopia, sempre urgente.
* **Processamento**: setor técnico. No HP/HD, registra o recebimento, as lâminas por bloco e o encaminhamento, sem data por etapa interna. A parte técnica da citologia (CG/CCV) é feita na bancada do citopatológico, dentro do Processamento.
* **Microscopia**: leitura das lâminas e laudo (HP/HD, CG, CCV e IHQ) e pedido de complementos.
* **IHQ (fila)**: rotina técnica da imuno-histoquímica (blocos, anticorpos, lâminas). O laudo do IHQ é feito na Microscopia.
* **Coloração especial**: coloração além do HE (ex.: GI = Giemsa), anotada na Macroscopia ("Col. Esp.") e aplicada a todos os blocos do exame. Lista fechada.
* **Lâmina HE**: lâmina de rotina, corada com hematoxilina-eosina; uma por bloco, por padrão.
* **Complemento**: pedido feito na Microscopia: novo recorte, coloração especial, revisão da peça, IHQ ou rede terceirizada.
* **Citotécnico**: no CCV, cora as lâminas e faz a triagem prévia, circulando as áreas alteradas.
* **Citopatologista**: patologista que lê as lâminas do CCV e lauda, na Microscopia.

## 3. Referências
* Normas da ANS, CFM e manuais internos.
