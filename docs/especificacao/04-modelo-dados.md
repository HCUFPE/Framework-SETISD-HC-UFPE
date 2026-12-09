# Modelo de Dados e Dicionário

Modelo do banco local do sistema, alinhado a:
- `02-requisitos.md`: RF001–RF030 e RNF001–RNF008;
- casos de uso da Recepção: UC001–UC013;
- reuniões de validação de 11/11, 18/11 e a reunião final;
- análise da exportação `vw_solicitacao` do AGHU (dez/2026) e da planilha interna (HC2).

O AGHU é a fonte oficial e só é lido (RNF003). Paciente, solicitação e amostras não são tabelas deste sistema. O banco local guarda:

1. **Chaves do AGHU** (`codigo_solicitacao`, `numero_amostra`, `prontuario`), como colunas comuns, sem chave estrangeira.
2. **Retrato do que foi conferido** no recebimento (seção 1.4), gravado uma vez e nunca sincronizado.
3. **Dados produzidos pelo sistema**, que hoje estão na planilha, no livro de protocolo e nas pranchetas.

Nome, nascimento, convênio e informações clínicas não são gravados, nem na auditoria. Etiqueta e ficha leem o nome do paciente do AGHU na hora da impressão (RF005, RF007).

## 1. Dados lidos do AGHU

### 1.1 View `vw_solicitacao`
Uma linha por amostra, das solicitações a partir de 2025 dos 5 laboratórios da Anatomia Patológica. Os números são da exportação de dez/2026: 32.134 linhas e 21.176 solicitações. O CSV real fica fora do Git.

| Coluna | Origem no AGHU | Observação | Uso |
| :--- | :--- | :--- | :--- |
| `codigo_solicitacao` | `ael_solicitacao_exames.seq` | 6 ou 7 dígitos. São os 7 primeiros dígitos lidos pela pistola | Gravado em `exames` e `nao_conformidades` |
| `numero_amostra` | `ael_amostras.seqp` | 1 a 30, único na solicitação, com lacunas em 460 solicitações. É o sufixo da etiqueta (001, 002…) | Gravado em `amostras` |
| `cod_status_item` | `ael_item_solicitacao_exames.sit_codigo` | 8 códigos (seção 1.2) | Regra de recebimento |
| `status_item_exame` | `ael_sit_item_solicitacoes.descricao` | Nome do status | Exibido como vem do AGHU (RF003) |
| `data_solicitacao` | `ael_solicitacao_exames.criado_em` | `DD/MM/AAAA` | Exibida; ordem da lista (UC001) |
| `nome_paciente` | `aip_pacientes.nome` | Só iniciais na exportação | Exibido, etiqueta e ficha |
| `data_nascimento` | `aip_pacientes.dt_nascimento` | `DD/MM/AAAA` | Exibida; cálculo da idade |
| `sexo` | `aip_pacientes.sexo` | Opcional: a acrescentar na view; o CSV exportado ainda não traz | Exibido na Congelação (aba "Congela"); não gravado |
| `prontuario` | `aip_pacientes.prontuario` | Vazio em 1.509 linhas, todas de Paciente Externo | Gravado em `exames` |
| `especialidade` | `agh_especialidades.nome_especialidade` | Vazia em Paciente Externo | Gravada em `exames` |
| `convenio` | `fat_convenios_saude.descricao` | Sempre `SUS` | Exibido |
| `origem` | `agh_atendimentos.origem` | Ambulatório (14.291), Internação (10.118), Paciente Externo (4.135), Cirurgia (3.590) | Gravada em `exames` |
| `unidade` | `agh_unidades_funcionais.descricao` | Tem caracteres invisíveis, limpos na leitura | Gravada em `exames` |
| `codigo_lab` | `ael_item_solicitacao_exames.ufe_unf_seq` | 207, 205, 209, 203, 139 | Define o tipo do exame (seção 1.2) |
| `informacoes_clinica` | `ael_solicitacao_exames.informacoes_clinicas` | Até 500 caracteres | Exibidas; não gravadas |
| `sigla_exame` | `ael_item_solicitacao_exames.ufe_ema_exa_sigla` | 12 siglas (seção 1.2) | Gravada em `amostras`; define o procedimento |
| `nome_exame` | `ael_exames.descricao` | | Gravado em `amostras` |
| `descricao_material` | `ael_item_solicitacao_exames.desc_material_analise` | Topografia **por amostra**. Vazia em todas as 380 linhas da sigla `CITO` | Gravada em `amostras`; se vazia, a Recepção informa |

### 1.2 Códigos do AGHU usados como regra

**Laboratório → tipo do exame.** Cada sigla de nº interno tem a sua sequência, reiniciada a cada ano. Formato exatamente igual ao da planilha: `SIGLA-0000/AA` (4 dígitos e ano com 2), ex.: `HP-0001/26`.

| `codigo_lab` | Tipo | Prefixo | Linhas |
| :--- | :--- | :--- | ---: |
| 207 | HP | `HP` | 26.192 |
| 205 | CO | `CO` | 480 |
| 209 | IHQ | `IH` | 1.968 |
| 203 | CG | `CG` | 1.038 |
| 139 | CCV | `CV` | 2.456 |

Também da planilha: a sigla `HPDER` (lab. 207, HP de dermatologia) tem sequência própria com prefixo `HD`, e a revisão de caso tem prefixo `RI` (aba "Rev. Int.", que registra o caso revisado, ex.: `HP-5621/25`).

**Siglas → procedimento.** O procedimento de faturamento vem do AGHU pela sigla; a Recepção não digita (UC002).

| Sigla | Lab. | Nome no AGHU | Procedimento | Descrição |
| :--- | :--- | :--- | :--- | :--- |
| `APECR` | 207 | Anatomopatológico – peça cirúrgica | Anatomopatológico geral | Vem |
| `HPDER` | 207 | Histopatológico dermatologia | Anatomopatológico geral | Vem |
| `MBIOP` | 207 | Anatomopatológico – mama | Biópsia de mama | Vem |
| `MPCIR` | 207 | Anatomopatológico – mama | Peça de mama | Vem |
| `COLUT` | 207 | Anatomopatológico – colo uterino | Colo uterino (biópsia ou peça: a confirmar) | Vem |
| `COUT2` | 207 | Anatomopatológico – colo uterino | Colo uterino (biópsia ou peça: a confirmar) | Vem |
| `CITO` | 207 | Citologia oncótica | A confirmar (seção 7) | **Nunca vem** |
| `CONGE` | 205 | Exame transoperatório de congelação | — | Vem |
| `IMUHI` | 209 | Imuno-histoquímica | — | Vem |
| `CITOP` | 203 | Citopatológico | — | Vem |
| `CPMAM` | 203 | Citopatológico de mama | — | Vem |
| `CCVM` | 139 | Citopatológico cérvico-vaginal/microflora | — | Vem |

**Status do item.** O nome exibido é o do AGHU, inclusive "PENDENTE", que é um status nativo. O sistema não cria nomes próprios para itens ainda não recebidos.

| Código | Nome no AGHU | Linhas | Permite receber |
| :--- | :--- | ---: | :---: |
| `AC` | A COLETAR | 4.567 | Sim |
| `EC` | EM COLETA | 40 | Sim |
| `CO` | COLETADO | 418 | Sim |
| `AE` | ÁREA EXECUTORA | 732 | Sim |
| `PE` | PENDENTE | 11 | Sim |
| `EX` | EXECUTANDO | 763 | Não |
| `LI` | LIBERADO | 24.959 | Não |
| `CA` | CANCELADO | 644 | Não |

### 1.3 O que a exportação mostra
- **Vários exames na mesma solicitação:** 316 solicitações. As combinações mais comuns são CO + HP (156), HP + IHQ (107), CG + HP (29) e CCV + HP (16). Também aparecem CG + IHQ (2). Cada tipo vira um exame (UC006).
- **A CO e o HP gerado por ela chegam na mesma solicitação**, como itens separados. A CO é recebida primeiro; a sobra volta à Recepção cerca de 30 minutos depois e é recebida como HP, com nº próprio e apontando para a CO (`exame_origem_id`).
- **O IHQ quase sempre chega em solicitação própria:** 1.534 das 1.643 solicitações com IHQ não têm HP junto. Por isso, o vínculo com o HP é informado na Recepção (UC009).
- **Lacunas na numeração das amostras:** 460 solicitações. A quantidade de amostras é uma contagem, nunca o maior número.

### 1.4 O que é copiado do AGHU
Gravado uma vez, no recebimento, como registro do que foi conferido. O status atual é sempre relido do AGHU.

| Campos | Tabela | Motivo |
| :--- | :--- | :--- |
| `codigo_solicitacao`, `numero_amostra`, `prontuario` | `exames`, `amostras` | Chaves e busca (RF018) |
| `origem`, `especialidade`, `unidade` | `exames` | Filas e indicadores (RF010, RF019) |
| `sigla_exame`, `nome_exame`, `descricao_material`, `cod_status_item` | `amostras` | Prova do que foi conferido (RF004); ficha, etiquetas e árvore de materiais (RF005, RF007, RF018) |

## 2. Modelo Entidade-Relacionamento
Os campos de cada entidade estão na seção 3. Linhas pontilhadas são vínculos sem chave estrangeira.

### 2.1 Recepção
```mermaid
erDiagram
    EXAME ||--|{ AMOSTRA : possui
    AMOSTRA ||--|| CONFERENCIA_AMOSTRA : "conferida em"
    EXAME ||--o{ IMPRESSAO : imprime
    AMOSTRA |o--o{ IMPRESSAO : "etiqueta de"
    EXAME |o--o{ NAO_CONFORMIDADE : "apos recebimento"
    MOTIVO_NAO_CONFORMIDADE ||--o{ NAO_CONFORMIDADE : classifica
    BANCADA_LABORATORIO ||--o{ SIGLA_EXAME : agrupa
    PROCEDIMENTO |o--o{ SIGLA_EXAME : fatura
    SIGLA_EXAME ||..o{ AMOSTRA : classifica
    STATUS_ITEM_AGHU ||..o{ AMOSTRA : "regra de recebimento"
    SEQUENCIA_NUMERO_INTERNO ||..o{ EXAME : numera
    EXAME |o--o{ EXAME : "origem de"
```

### 2.2 Fluxo analítico
```mermaid
erDiagram
    EXAME ||--o| CONGELACAO : "se CO"
    EXAME ||--o| MACROSCOPIA : "se HP/HD"
    MODELO_MACROSCOPIA |o--o{ MACROSCOPIA : gera
    MACROSCOPIA ||--o{ CASSETE : "define os blocos"
    MACROSCOPIA ||--o{ COLORACAO_MACROSCOPIA : "Col. Esp."
    COLORACAO ||--o{ COLORACAO_MACROSCOPIA : especial
    AMOSTRA ||--o{ CASSETE : "origem de"
    EXAME ||--o| PROCESSAMENTO : "se HP/HD, CG ou CCV"
    CASSETE |o--o{ LAMINA : "lâminas do bloco"
    AMOSTRA |o--o{ LAMINA : "lâminas da amostra (cito)"
    EXAME ||--o{ LAMINA : gera
    COLORACAO ||--o{ LAMINA : cora
    EXAME ||--o{ LAUDO : recebe
    EXAME ||--o{ PEDIDO_COMPLEMENTO : pede
    PEDIDO_COMPLEMENTO |o--o{ LAMINA : "lâminas novas"
    PEDIDO_COMPLEMENTO |o--o{ CASSETE : "revisão da peça"
    PEDIDO_COMPLEMENTO |o--o| EXAME : "gera IHQ"
    EXAME ||--o{ RODADA_IHQ : "se IHQ"
    RODADA_IHQ ||--o{ RODADA_IHQ_BLOCO : "blocos do HP"
    RODADA_IHQ ||--|{ RODADA_IHQ_ANTICORPO : usa
    ANTICORPO ||--o{ RODADA_IHQ_ANTICORPO : aplicado
```

### 2.3 Rastreabilidade e controle
```mermaid
erDiagram
    EXAME ||--o{ MOVIMENTACAO : "livro de protocolo"
    EXAME ||--o{ RESERVA_EDICAO : "em edicao"
    EXAME |o--o{ NOTIFICACAO : sobre
    AUDIT_LOG ||--o| RETIFICACAO : justifica
    USUARIO ||..o{ MOVIMENTACAO : assina
    USUARIO ||--o{ USUARIO_PERFIL : tem
```

## 3. Dicionário do banco local

Convenções:
* Todas as tabelas, exceto `sequencias_numero_interno`, têm `created_at` (criação da linha) e `deleted_at` (exclusão lógica).
* Todo registro operacional tem `registrado_por` e `registrado_em`: quem fez o registro e quando. É a assinatura eletrônica do registro. Eventos seguintes do mesmo registro usam o par do evento (ex.: `recebido_por`/`recebido_em`, `cancelado_por`/`cancelado_em`).
* Todo campo que guarda login (`*_por`, `residente`, `patologista`, `destinatario` etc.) é chave estrangeira para `usuarios.login`.
* Dados que podem ser contados ou calculados não são gravados: quantidade de amostras, blocos e lâminas, procedimento, situação do exame, idade, dias até a liberação.
* Datas em UTC; o ano do nº interno usa o fuso `America/Recife`. Os valores das listas fechadas estão na seção 3.10.

### 3.1 Recepção

#### `exames`
Um exame por tipo de cada solicitação (RF003, UC006), sempre com todas as suas amostras. Só existe depois do recebimento: uma devolução antes do recebimento não cria exame (fica em `nao_conformidades`). A situação não é gravada; é calculada (seção 3.10).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `numero_interno` | String | Não | `SIGLA-0000/AA`, exatamente como na planilha (ex.: `HP-0001/26`, `HD-0001/26`, `IH-0001/26`, `CV-0001/26`, `RI-0001/26`) (RF005) |
| `tipo` | String | Não | `HP`, `CO`, `IHQ`, `CG` ou `CCV`, pelo `codigo_lab` |
| `ano` | Integer | Não | Ano do recebimento |
| `sequencial` | Integer | Não | Número na sequência do tipo e do ano |
| `codigo_solicitacao` | String | Não | Solicitação no AGHU |
| `prontuario` | String | Sim | Nulo só em Paciente Externo |
| `origem` | String | Não | Origem no AGHU |
| `especialidade` | String | Sim | Nula em Paciente Externo |
| `unidade` | String | Sim | Andar ou ambulatório no AGHU |
| `etapa_atual` | String | Não | Base das filas (RF010) |
| `urgente` | Boolean | Não | Sempre verdadeiro na CO; nos demais, só se a Recepção marcar (UC005). Sem motivo, como na planilha |
| `observacoes` | Text | Sim | Observação opcional do recebimento |
| `exame_origem_id` | Integer | Sim | IHQ → HP (RF013). O HP da sobra da congelação não aponta para o CO (P14) |
| `referencia_hp` | String | Sim | HP anterior ao sistema, `HP-AAAA/N`, informado na Recepção. Só quando não há `exame_origem_id` |
| `referencia_externa` | String | Sim | Referência do exame de origem do externo (instituição e nº do bloco ou lâmina), ex.: IHQ de bloco de outro hospital. Só em Paciente Externo |
| `recebido_sem_material` | Boolean | Não | IHQ pedido depois, com o bloco já no serviço (UC009) |
| `externo` | Boolean | Não | Verdadeiro quando a origem da solicitação é Paciente Externo (RF006) |
| `caminho_externo` | String | Sim | `FRASCO`, `REVISAO` ou `IHQ_EXTERNA`; nulo se não for externo. No externo, sem escolha vale `FRASCO` (RF022) |
| `etapa_inicial` | String | Sim | Etapa de entrada do externo: `MICROSCOPIA` na revisão, `IHQ` na IHQ externa; nula no frasco e no exame interno (RF022) |
| `etapas_realizadas_fora` | JSON | Sim | Lista com `MACROSCOPIA` e/ou `PROCESSAMENTO` feitas na instituição de origem (RF022) |
| `numero_cmce` | String | Sim | Nº do agendamento na regulação (CMCE), opcional (RF006) |
| `patologista_designado` | String | Sim | "Patologista Designado" da planilha |
| `recebido_por` | String | Não | Login de quem confirmou o recebimento (UC005) |
| `recebido_em` | DateTime | Não | "ENTRADA" da planilha |
| `cancelado_por` | String | Sim | Login (UC010) |
| `cancelado_em` | DateTime | Sim | Cancelamento do exame; não afeta exames vinculados |
| `motivo_cancelamento` | Text | Sim | Obrigatório quando cancelado |
| `liberado_em` | DateTime | Sim | Liberação oficial: quando o laudo aparece liberado no AGHU (status `LI`, detectado na leitura). Encerra o exame e é a base de "Dias Liberação". A aprovação local fica em `laudos.aprovado_em` |
| `arquivado_em` | DateTime | Sim | Saída para o Arquivo (forma: P12) |

#### `amostras`
Uma linha por amostra do exame. Todas as amostras do tipo na solicitação são recebidas juntas.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame |
| `numero_amostra` | Integer | Não | Sufixo da etiqueta no AGHU |
| `sigla_exame` | String | Não | Sigla no AGHU; define o procedimento |
| `nome_exame` | String | Não | Nome no AGHU |
| `descricao_material` | Text | Sim | Topografia vinda do AGHU. Nula se vier vazia |
| `descricao_informada` | Text | Sim | Informada na Recepção quando o AGHU vem sem descrição (sigla `CITO`) |
| `cod_status_item` | String | Não | Status no AGHU no momento do recebimento |

#### `conferencias_amostra`
Conferência do recebimento (RF004, UC003). O checklist é único para o exame, com "marcar todos" na tela; a tabela, já implementada, grava uma linha por amostra com os mesmos valores do checklist. O exame só é recebido com o checklist completo e todas as suas amostras presentes: não há recebimento parcial.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `amostra_id` | Integer | Não | Amostra conferida (única) |
| `sigla_confere` | Boolean | Não | Identificação e sigla × conteúdo do frasco |
| `descricao_confere` | Boolean | Não | Descrição do AGHU × frasco |
| `recipientes_confere` | Boolean | Não | Recipiente íntegro e adequado |
| `conferido_por` | String | Não | Login |
| `conferido_em` | DateTime | Não | Data e hora |

#### `nao_conformidades`
Substitui a aba "Rejeição" (RF011, UC004, UC013). Cobre os dois momentos:
- **antes do recebimento:** devolução; nada é registrado no AGHU e não existe exame;
- **depois do recebimento:** estorno no AGHU ou cancelamento do exame.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `codigo_solicitacao` | String | Sim | Solicitação no AGHU. Nula quando o material chega sem solicitação ou sem etiqueta do AGHU |
| `identificacao_material` | Text | Sim | Paciente, origem e material como vieram, obrigatória sem `codigo_solicitacao` |
| `tipo_exame` | String | Sim | "Exame" da planilha: `HP`, `CO`, `IHQ`, `CG` ou `CCV`. Nulo se não for possível identificar |
| `exame_id` | Integer | Sim | Só depois do recebimento |
| `momento` | String | Não | `ANTES_RECEBIMENTO` ou `APOS_RECEBIMENTO` |
| `acao` | String | Não | `DEVOLUCAO`, `ESTORNO` ou `CANCELAMENTO` |
| `motivo_id` | Integer | Não | Motivo da lista |
| `detalhamento` | Text | Sim | Obrigatório só com o motivo "Outra" |
| `numero_cmce` | String | Sim | "Nº solicitação CMCE" da planilha |
| `medico_solicitante` | String | Sim | Da planilha |
| `situacao` | String | Não | `AGUARDANDO_NOVA_AMOSTRA`, `RECEBIDA_DEPOIS` ou `NOVA_SOLICITACAO` ("Resolveu?" da planilha) |
| `resolvida_por` | String | Sim | Login de quem recebeu de novo |
| `resolvida_em` | DateTime | Sim | Data do novo recebimento |
| `registrado_por` | String | Não | Login |
| `registrado_em` | DateTime | Não | Data e hora |

#### `motivos_nao_conformidade`
Carga inicial: os 14 motivos da lista "Inconformidade" da planilha, sendo o último "Outra".

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `descricao` | String | Não | Texto do motivo (único) |
| `exige_detalhamento` | Boolean | Não | Verdadeiro só em "Outra" |
| `ativo` | Boolean | Não | Disponível para seleção |

#### `impressoes`
Etiquetas, ficha de trabalho e termo de não conformidade (RF005, RF007, RF011).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `tipo` | String | Não | `ETIQUETA`, `FICHA` ou `TERMO_NC` |
| `exame_id` | Integer | Sim | Exame (etiqueta e ficha) |
| `amostra_id` | Integer | Sim | Amostra da etiqueta. Nula quando imprime todas |
| `nao_conformidade_id` | Integer | Sim | Termo de não conformidade |
| `reimpressao` | Boolean | Não | Reimpressão avulsa de etiqueta |
| `registrado_por` | String | Não | Login |
| `registrado_em` | DateTime | Não | Data e hora |

#### `siglas_exame`
Carga inicial: as 12 siglas da seção 1.2.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `sigla` | String | Não | Chave primária: sigla no AGHU |
| `codigo_lab` | String | Não | Laboratório |
| `procedimento_id` | Integer | Sim | Procedimento de faturamento (só HP) |
| `exige_descricao` | Boolean | Não | Verdadeiro quando o AGHU não traz descrição (`CITO`) |
| `prefixo` | String | Sim | Substitui o prefixo do laboratório: `HD` para `HPDER` |
| `ativo` | Boolean | Não | Inativa fica fora do recebimento |

#### `procedimentos`
Carga inicial: a lista "Procedimento" da planilha: peça de mama, biópsia de mama, peça de colo uterino, biópsia de colo uterino e anatomopatológico geral.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `descricao` | String | Não | Procedimento (único) |
| `ativo` | Boolean | Não | Disponível |

#### `bancadas_laboratorio`
Carga inicial: 207 HP (prefixo `HP`), 205 CO (`CO`), 209 IHQ (`IH`), 203 CG (`CG`), 139 CCV (`CV`).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `codigo_lab` | String | Não | Chave primária: laboratório no AGHU |
| `tipo` | String | Não | Tipo do exame (único) |
| `prefixo` | String | Não | Prefixo do nº interno |
| `ativo` | Boolean | Não | Inativo fica fora do recebimento |

#### `status_item_aghu`
Carga inicial: os 8 status da seção 1.2.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `codigo` | String | Não | Chave primária: status no AGHU |
| `descricao` | String | Não | Nome no AGHU, exibido como vem |
| `permite_recebimento` | Boolean | Não | Se o item pode ser recebido |

#### `sequencias_numero_interno`

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `tipo` | String | Não | Tipo do exame (parte da chave primária) |
| `ano` | Integer | Não | Ano (parte da chave primária) |
| `ultimo_numero` | Integer | Não | Último número usado |

### 3.2 Exame externo
O externo não tem tabela própria. Ele chega pela regulação municipal: a AP envia os dados à regulação, que abre o prontuário, e a própria AP cadastra o exame no AGHU. A solicitação aparece na lista com origem Paciente Externo, como qualquer outra; o material espera na Recepção até ela aparecer (RF006). Na conferência, a Recepção escolhe o caminho e marca as etapas feitas fora (RF022); tudo é gravado em `exames` (`externo`, `caminho_externo`, `etapa_inicial`, `etapas_realizadas_fora`, `referencia_externa`, `numero_cmce`). Só material de HP e IHQ vem pela regulação.

| Caminho (`caminho_externo`) | Material | Tipo aceito | `etapa_inicial` |
| :--- | :--- | :--- | :--- |
| `FRASCO` | Frasco com a peça | Qualquer | Nula: segue o caminho normal do tipo |
| `REVISAO` | Bloco ou lâmina para revisão | Só HP | `MICROSCOPIA` (sem Macroscopia e Processamento) |
| `IHQ_EXTERNA` | Bloco e lâmina para IHQ | Só IHQ | `IHQ` (direto para o fila de IHQ) |

Blocos e lâminas recebidos prontos são registrados em `cassetes` e `laminas`, com origem `EXTERNO`, quando a feature de cada setor for implementada.

### 3.3 Rastreabilidade

#### `movimentacoes`
Livro de Protocolo Eletrônico (RF009, RF010, RF012, UC011). Quem envia registra a saída; quem recebe completa com o próprio login.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame |
| `tipo` | String | Não | `ENCAMINHAMENTO`, `RETORNO_ERRO` (à Recepção, com bloqueio), `RETORNO_CORRECAO` (da Microscopia ao técnico da Macroscopia, sem bloqueio) ou `RETORNO_APOS_CORRECAO` |
| `etapa_origem` | String | Não | Etapa de saída |
| `etapa_destino` | String | Não | Etapa de chegada |
| `etapa_retorno` | String | Sim | Para onde volta após a correção |
| `motivo` | Text | Sim | Obrigatório no retorno por erro |
| `registrado_por` | String | Não | Login de quem enviou |
| `registrado_em` | DateTime | Não | Saída |
| `recebido_por` | String | Sim | Login de quem recebeu. Nulo em trânsito |
| `recebido_em` | DateTime | Sim | Entrada |
| `observacao` | Text | Sim | Livre |

#### `reservas_edicao`
Responsável pela etapa e edição concorrente (RF029, RNF005).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame |
| `etapa` | String | Não | Etapa em edição |
| `registrado_por` | String | Não | Login de quem está editando |
| `registrado_em` | DateTime | Não | Início |
| `expira_em` | DateTime | Não | Fim do prazo |
| `encerrada_em` | DateTime | Sim | Nulo se ativa |
| `motivo_encerramento` | String | Sim | `SALVA`, `CANCELADA`, `EXPIRADA` ou `TRANSFERIDA` |
| `transferida_para` | String | Sim | Login que assumiu |

#### `retificacoes`
Correção de registro assinado, mantendo o histórico imutável (RNF002, RNF004).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `tabela` | String | Não | Tabela corrigida |
| `registro_id` | Integer | Não | Registro corrigido |
| `justificativa` | Text | Não | Motivo |
| `audit_log_id` | Integer | Não | Auditoria com antes e depois |
| `registrado_por` | String | Não | Login |
| `registrado_em` | DateTime | Não | Data e hora |

### 3.4 Congelação
Substitui a aba "Congela" da planilha (RF024, UC014), com base na visita de 16/09. O CO tem fila própria (`etapa_atual = CONGELACAO`), separada da Microscopia, sempre urgente. No protótipo atual, não passa por Macroscopia nem por Processamento; se a coloração e a montagem são feitas pelo residente na bancada (visita de 16/09) ou no Processamento (fluxo TO-BE) está em aberto (P16).

Dados da aba "Congela" e onde ficam:
* do AGHU, só leitura e não gravados aqui: nº interno (`exames.numero_interno`, CO-0000/AA), nº da solicitação (`exames.codigo_solicitacao`), nome do paciente, registro (`exames.prontuario`), sexo, material (`amostras.descricao_material`) e data da solicitação;
* informados no sistema: residente, patologista responsável e quantidade de lâminas, nesta tabela.

Não há campos de horário dos passos, de margens, de "informado ao cirurgião" nem meta ou contador de 30 minutos. Uma nova margem é uma nova solicitação no AGHU, recebida como um novo CO. A sobra volta à Recepção e é recebida como um HP comum, com número próprio (HP-0000/AA), sem vínculo obrigatório com o CO (pendência P14).

#### `congelacoes`
Uma linha por exame CO, criada na mesma transação do recebimento.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame CO (único) |
| `residente_id` | String | Sim | Login do residente ("RESIDENTE" da planilha). Chave para `usuarios.login` quando o RBAC local existir |
| `patologista_id` | String | Sim | Login do "PATOLOGISTA RESPONSÁVEL". Idem |
| `qtde_laminas` | Integer | Sim | Quantidade de lâminas, a partir de 1 |
| `laudo_texto` | Text | Sim | Laudo da congelação em texto livre, escrito pelo patologista |
| `laudo_copiado_aghu` | Boolean | Não | "Laudo registrado no AGHU", marcado pelo usuário depois de colar o texto no AGHU. Começa falso |
| `laudo_copiado_por` | String | Sim | Login de quem marcou |
| `laudo_copiado_em` | DateTime | Sim | Quando marcou |
| `concluido_em` | DateTime | Sim | "Concluir congelação": tira o CO da fila e o encerra |

### 3.5 Macroscopia

#### `macroscopias`
Registro e laudo da macroscopia do HP e do HD (RF014, RF015, RF025). A quantidade de cassetes (blocos) é definida aqui (18/11) e chega ao Processamento só para leitura. Com várias amostras, a descrição fica na primeira e as demais recebem "idem amostra 1" no texto copiado para o AGHU. A tela de microscopia mostra a macroscopia de cada amostra; o patologista pode corrigi-la (por `retificacoes`) ou devolvê-la ao técnico (`RETORNO_CORRECAO`).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame HP (único) |
| `modelo_id` | Integer | Sim | Máscara usada |
| `campos_modelo` | JSON | Sim | Medidas preenchidas |
| `descricao_macroscopica` | Text | Não | Laudo da macroscopia |
| `tem_sobra` | Boolean | Não | "Sobra?" da planilha |
| `registrado_por` | String | Não | "Macro (Resp.)" |
| `registrado_em` | DateTime | Não | "DATA da Macro" |

#### `modelos_macroscopia`
Máscaras por tipo de material (ex.: próstata, mama, gástrico), enviadas pelo setor.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `tipo_material` | String | Não | Tipo de material (único) |
| `texto_modelo` | Text | Não | Texto com marcadores, ex.: `{medida}` |
| `campos` | JSON | Não | Campos: nome, rótulo e unidade |
| `ativo` | Boolean | Não | Disponível |

#### `coloracoes_macroscopia`
"Col. Esp." da planilha (ex.: `GI` = Giemsa). A coloração especial anotada na Macroscopia vale para **todos** os cassetes do exame (RF025). Só colorações especiais da lista fechada de `coloracoes`, a ser enviada pelo HC.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `macroscopia_id` | Integer | Não | Macroscopia |
| `coloracao_id` | Integer | Não | Coloração especial (única por macroscopia) |

#### `cassetes`
Blocos definidos na Macroscopia; o Processamento os vê só para leitura. Depois da inclusão, o cassete é o bloco. Substitui "Nº Fragmentos" e "Quantidade de blocos" (contagem) da planilha.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame |
| `amostra_id` | Integer | Sim | Frasco de origem; leva a topografia para a árvore (RF018) |
| `macroscopia_id` | Integer | Sim | Macroscopia de origem |
| `letra` | String | Não | Letra sequencial (`A`, `B`…) ou letra e número pela topografia (`B1`…`B8`) |
| `numero_fragmentos` | Integer | Sim | 1 a 10. Nulo quando "vários" |
| `varios_fragmentos` | Boolean | Não | "VÁRIOS" da planilha |
| `tipo_processamento` | String | Sim | `HISTOTECNICO` ou `MANUAL` ("H/M"). Nulo em bloco externo |
| `origem` | String | Não | `MACROSCOPIA`, `REVISAO_PECA`, `CELL_BLOCK` (CG) ou `EXTERNO` |
| `pedido_complemento_id` | Integer | Sim | Revisão da peça que gerou o cassete |

### 3.6 Processamento e lâminas
Decisão de 18/11: o Processamento não registra data e responsável de cada etapa interna (histotécnico, inclusão, corte, coloração, montagem). O técnico só registra que recebeu, quantas lâminas gerou por bloco e o encaminhamento. Não há laudo nesta etapa. Na citologia (CG e CCV), a parte técnica é feita na bancada do citopatológico, dentro do Processamento; a leitura e o laudo são feitos na Microscopia. As lâminas seguem com o exame para a fila da Microscopia; não há distribuição por pessoa.

#### `processamentos`
Um por exame HP, HD, CG ou CCV (RF026). Campos das abas HP, HPDerm, CG e CCV.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame (único) |
| `tecnico_id` | String | Sim | "Técnico Responsável" (HP, HD e CG) |
| `citotecnico_id` | String | Sim | "Citotécnico" (CCV): cora e faz a triagem prévia, circulando as áreas alteradas (P15) |
| `triagem_feita` | Boolean | Não | CCV: triagem prévia feita. Falso nos demais |
| `tem_cell_block` | Boolean | Sim | CG: "Tem Cell Block?". Nulo nos demais |
| `patologista_destinado_id` | String | Sim | CG: patologista a quem as lâminas são destinadas |
| `recebido_por` | String | Sim | Login de quem registrou "recebi" |
| `recebido_em` | DateTime | Sim | Chegada ao Processamento |
| `encaminhado_por` | String | Sim | Login de quem encaminhou à Microscopia |
| `encaminhado_em` | DateTime | Sim | Gravada em "Encaminhar à Microscopia": "Data Saída do Processamento" (HP), "SAÍDA" (HPDerm), data da saída (CG) e saída para o citopatologista (CCV) |

#### `laminas`
Lâminas por bloco (HP, HD, cell-block) ou por amostra (citologia sem bloco), agrupadas por coloração: cada linha tem a coloração e a quantidade (RF026). Padrão automático no HP e no HD: 1 lâmina HE por bloco + 1 lâmina por bloco para cada coloração de `coloracoes_macroscopia`. "+ Lâmina" acrescenta outra no bloco. Totais calculados, sem campo próprio: "Quantidade de blocos" (contagem de `cassetes`) e "QTDE Lâminas" (soma de `quantidade`). Sem etiqueta no MVP: o nº é escrito à mão.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame |
| `cassete_id` | Integer | Sim | Bloco de origem |
| `amostra_id` | Integer | Sim | Amostra de origem. Obrigatória quando não há cassete (citologia sem cell-block) |
| `coloracao_id` | Integer | Não | `HE` ou coloração especial |
| `quantidade` | Integer | Não | Quantidade de lâminas, a partir de 1 |
| `origem` | String | Não | Origem da lâmina |
| `pedido_complemento_id` | Integer | Sim | Novo recorte ou coloração especial que gerou as lâminas |
| `rodada_ihq_id` | Integer | Sim | Rodada de IHQ que gerou as lâminas |
| `registrado_por` | String | Não | Login |
| `registrado_em` | DateTime | Não | Data e hora |

### 3.7 Microscopia, laudo e complementos

#### `laudos`
Decisão da equipe: o laudo é escrito no sistema, em texto livre sem limite, e copiado manualmente para o AGHU (cópia do texto ou PDF anexado com "incluir documento") (RF014, RF016). O residente redige e salva; só o patologista aprova. A Recepção vê apenas a `situacao` (UC012). Na citologia, a leitura e o laudo são feitos na Microscopia; no CCV, pelo citopatologista. O IHQ tem laudo próprio, porque é outro exame, escrito pelo patologista a partir da fila da Microscopia (UC018).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame |
| `tipo` | String | Não | `DEFINITIVO`, `PROVISORIO` ou `ADENDO` |
| `situacao` | String | Não | `EM_ELABORACAO`, `PRE_LAUDO`, `EM_DISCUSSAO` ou `APROVADO` |
| `desfecho` | String | Sim | `DIAGNOSTICO` ou `AMOSTRA_INSUFICIENTE` |
| `texto` | Text | Sim | Conclusão na amostra 1; "idem amostra 1" nas demais ao copiar |
| `residente` | String | Sim | Login |
| `patologista` | String | Não | Login. No CCV, o citopatologista |
| `digitado_em` | DateTime | Sim | Data de digitação do laudo (coluna da aba CCV) |
| `pre_laudo_em` | DateTime | Sim | Pré-laudo |
| `aprovado_em` | DateTime | Sim | Aprovação pelo patologista no sistema, sem assinatura digital no MVP. O exame só se encerra com a liberação no AGHU (`exames.liberado_em`) |
| `registrado_por` | String | Não | Login |
| `registrado_em` | DateTime | Não | Data e hora |

#### `pedidos_complemento`
Complementos pedidos na Microscopia (RF023) e pedidos de IHQ (RF013). Novo recorte e coloração especial são feitos no Processamento e geram novas lâminas no mesmo bloco (`laminas.pedido_complemento_id`); a revisão da peça vai para a Macroscopia; o IHQ vai para a fila de IHQ; o envio à rede terceirizada (ex.: A.C. Camargo) é decidido aqui. A conclusão corresponde a "Material complementa?" / "Data saída complemento" e "Novo Recorte/coloração esp." / "Data Saída do Recorte".

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame que pediu |
| `tipo` | String | Não | `NOVO_RECORTE`, `COLORACAO_ESPECIAL`, `REVISAO_PECA` (só HP/HD), `IHQ` ou `REDE_TERCEIRIZADA` |
| `etapa_destino` | String | Sim | `PROCESSAMENTO` (recorte e coloração), `MACROSCOPIA` (revisão da peça) ou `IHQ`. Nula na rede terceirizada |
| `cassete_id` | Integer | Sim | Detalhe: bloco |
| `coloracao_id` | Integer | Sim | Detalhe: coloração pedida |
| `instituicao_externa` | String | Sim | Rede terceirizada (ex.: A.C. Camargo, "Enviado ao AC Camargo?") |
| `descricao` | Text | Sim | Detalhe livre |
| `qtde_laminas_novas` | Integer | Sim | Quantidade de lâminas novas, informada na conclusão |
| `situacao` | String | Não | `ABERTO`, `CONCLUIDO` ou `CANCELADO` |
| `exame_gerado_id` | Integer | Sim | IHQ recebido a partir do pedido (UC009) |
| `registrado_por` | String | Não | Quem pediu |
| `registrado_em` | DateTime | Não | Data do pedido |
| `concluido_por` | String | Sim | Login |
| `concluido_em` | DateTime | Sim | Data de conclusão ("Data saída complemento" / "Data Saída do Recorte") |

#### `rodadas_ihq`
Rotina técnica da IHQ, na fila de IHQ (RF013, UC017), com os campos da aba IHQ. Sem etapas internas com data. O HP de origem ("Nº HISTO") é `exames.exame_origem_id` ou `exames.referencia_hp`; a urgência é `exames.urgente`. O envio ao A.C. Camargo é decidido na Microscopia (`pedidos_complemento`, `REDE_TERCEIRIZADA`) e só é exibido aqui. Novas rodadas mantêm o mesmo nº IH.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `exame_id` | Integer | Não | Exame IHQ |
| `numero` | Integer | Não | 1, 2, 3… |
| `pedido_complemento_id` | Integer | Sim | Pedido que abriu a rodada |
| `situacao` | String | Não | `A_FAZER`, `EM_ANDAMENTO` ou `LAMINAS_PRONTAS` |
| `tecnico_id` | String | Sim | "Responsável" |
| `qtde_laminas` | Integer | Sim | Quantidade de lâminas, a partir de 1 |
| `concluida_em` | DateTime | Sim | "Reações Saída": lâminas prontas; o IHQ segue para a fila da Microscopia |
| `registrado_por` | String | Não | Login |
| `registrado_em` | DateTime | Não | Data e hora |

#### `rodadas_ihq_blocos`
Blocos do HP usados na rodada ("BLOCOS" da aba IHQ).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `rodada_id` | Integer | Não | Rodada |
| `cassete_id` | Integer | Sim | Bloco do HP no sistema |
| `identificacao` | String | Sim | Bloco de HP anterior ao sistema ou externo, como escrito no bloco. Obrigatória sem `cassete_id` |

#### `rodadas_ihq_anticorpos`
Substitui as colunas de anticorpos da aba IHQ (até 19 na planilha). Lista fechada de `anticorpos`, a ser enviada pelo HC.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `rodada_id` | Integer | Não | Rodada |
| `anticorpo_id` | Integer | Não | Anticorpo |
| `resultado` | Text | Sim | Positividade/percentual, preenchido pelo patologista ao laudar o IHQ (UC018) |

### 3.8 Avisos

#### `notificacoes`
Avisos para os setores, como o de complemento pedido (RF023). O alerta de Congelação do MVP é o destaque da Congelação no topo da lista da Recepção (RF020); o acionamento da equipe de plantão é feito pela Recepção e não gera registro aqui.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `destinatario` | String | Não | Login de quem recebe o aviso |
| `tipo` | String | Não | `COMPLEMENTO` |
| `codigo_solicitacao` | String | Sim | Solicitação que gerou o alerta |
| `exame_id` | Integer | Sim | Exame relacionado, quando já existe |
| `mensagem` | String | Não | Texto curto, sem dados clínicos |
| `lida_em` | DateTime | Sim | Nula até ser lida |

### 3.9 Cadastros e usuários

#### `anticorpos`
Carga inicial: os anticorpos da aba IHQ. Cerca de 105 no setor; lista fechada a ser enviada pelo HC (P18).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `nome` | String | Não | Nome (único) |
| `ativo` | Boolean | Não | Disponível |

#### `coloracoes`
Carga inicial: `HE` e `GI` (Giemsa, a mais usada na planilha). As demais vêm da lista fechada de cerca de 20 colorações especiais, a ser enviada pelo HC (P18).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `sigla` | String | Não | Sigla (única) |
| `nome` | String | Não | Nome |
| `especial` | Boolean | Não | Falso só em `HE` |
| `ativo` | Boolean | Não | Disponível |

#### `usuarios`
Dados do AD. Os perfis ficam em `usuarios_perfis` (RF002).

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `login` | String | Não | Chave primária |
| `nome` | String | Não | Nome completo |
| `matricula` | String | Sim | Matrícula |
| `email` | String | Sim | E-mail |
| `lotacao` | String | Sim | Lotação |
| `ativo` | Boolean | Não | Aparece nas listas |
| `ultimo_acesso_em` | DateTime | Sim | Último login |

`refresh_tokens` e `audit_logs` são do framework e não mudam.

#### `usuarios_perfis`
O login é validado no AD; o perfil é atribuído dentro do sistema por um administrador do setor, sem chamado para a TI (RF002). Quem sai do hospital perde o login no AD; quem muda de setor perde o perfil aqui.

| Campo | Tipo | Nulo | Descrição |
| :--- | :--- | :---: | :--- |
| `id` | Integer | Não | Chave primária |
| `login` | String | Não | Usuário |
| `perfil` | String | Não | `ADMIN_SETOR`, `RECEPCAO`, `MACROSCOPISTA`, `TECNICO`, `RESIDENTE`, `PATOLOGISTA` ou `CITOTECNICO` |
| `ativo` | Boolean | Não | Perfil em uso |
| `registrado_por` | String | Não | Administrador que atribuiu |
| `registrado_em` | DateTime | Não | Data e hora |

### 3.10 Valores controlados

| Domínio | Valores |
| :--- | :--- |
| Etapa | `RECEPCAO`, `CONGELACAO`, `MACROSCOPIA`, `PROCESSAMENTO`, `IHQ`, `MICROSCOPIA`, `ARQUIVO` |
| Fila de trabalho | Congelação, Macroscopia, Processamento, IHQ, Microscopia e Arquivo (uma por etapa, exceto a Recepção, que tem a lista de solicitações). Não há fila nem setor de Citopatologia: a parte técnica da citologia é do Processamento e a leitura, da Microscopia |
| Situação do exame (calculada, nesta ordem) | `CANCELADO` se `cancelado_em`; `ARQUIVADO` se `arquivado_em`; `LIBERADO` se `liberado_em`; `AGUARDANDO_LIBERACAO_AGHU` se há laudo `APROVADO` e o AGHU ainda não mostra `LI`; `ESTORNADO` se há não conformidade `ESTORNO` aguardando nova amostra; `BLOQUEADO` se há `RETORNO_ERRO` sem retorno; `EM_TRANSITO` se há movimentação sem `recebido_em`; `AGUARDANDO_COMPLEMENTO` se há pedido `ABERTO`; senão `EM_ANDAMENTO` |
| Situação da solicitação na lista (calculada) | `AGUARDANDO_RECEBIMENTO`, `PARCIAL` (algum tipo recebido), `RECEBIDA`, `DEVOLVIDA` (não conformidade aguardando nova amostra), `BLOQUEADA` (nenhum item recebível). O status de cada item é o nome do AGHU |
| Origem da lâmina | `ROTINA` (HE e colorações da Macroscopia), `RECORTE`, `COLORACAO_ESPECIAL` (complemento), `IHQ`, `EXTERNO` |
| Origem do cassete | `MACROSCOPIA`, `REVISAO_PECA`, `CELL_BLOCK`, `EXTERNO` |
| Tipo de complemento | `NOVO_RECORTE`, `COLORACAO_ESPECIAL`, `REVISAO_PECA`, `IHQ`, `REDE_TERCEIRIZADA` |
| Situação do complemento | `ABERTO`, `CONCLUIDO`, `CANCELADO` |
| Situação da rotina de IHQ | `A_FAZER`, `EM_ANDAMENTO`, `LAMINAS_PRONTAS` |
| Caminho por tipo | HP/HD: Recepção → Macroscopia → Processamento → Microscopia → Arquivo. CG/CCV: Recepção → Processamento (bancada do citopatológico) → Microscopia → Arquivo, sem Macroscopia. IHQ: Microscopia (pedido) ou Recepção (externo) → IHQ (rotina técnica) → Microscopia (laudo da IHQ e fechamento do HP) → Arquivo. CO: Recepção → Congelação → Arquivo; a sobra volta à Recepção como HP comum. Externo (só Paciente Externo): `FRASCO` segue o caminho do tipo; `REVISAO` (HP): Recepção → Microscopia → Arquivo; `IHQ_EXTERNA` (IHQ): Recepção → IHQ → Microscopia → Arquivo |
| Caminho do externo | `FRASCO`, `REVISAO`, `IHQ_EXTERNA` |
| Etapa feita fora | `MACROSCOPIA`, `PROCESSAMENTO` |

### 3.11 Fora do MVP
Ficam para versões futuras, como na Especificação Mínima do HC:
- `localizacoes_material` e `locais_armazenamento` (arquivo físico e local da sobra);
- `prazos_etapa` (alertas de prazo e estagnação);
- etiquetas de blocos e lâminas, inclusive a da lâmina de coloração especial;
- assinatura digital do laudo;
- controle geral do que cada perfil visualiza (no MVP, só o texto do laudo não liberado é escondido da Recepção). Os perfis existem (`usuarios_perfis`) para as ações, como só o patologista aprovar o laudo;
- Siscan.

## 4. Esquemas JSON
Esquemas da API da Recepção.

### [SCHEMA] Saída - Lista de solicitações (UC001)
`GET /api/recebimento/solicitacoes?pagina=1&por_pagina=10`

Congelação no topo; as demais da mais antiga para a mais recente. Sem informações clínicas.
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ListaSolicitacoes",
  "type": "object",
  "properties": {
    "pagina": { "type": "integer", "minimum": 1 },
    "por_pagina": { "type": "integer", "minimum": 1, "maximum": 100 },
    "total": { "type": "integer" },
    "solicitacoes": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "codigo": { "type": "string" },
          "data_solicitacao": { "type": ["string", "null"], "format": "date" },
          "paciente": {
            "type": "object",
            "properties": {
              "nome": { "type": "string" },
              "prontuario": { "type": ["string", "null"] },
              "idade": { "type": ["integer", "null"] }
            },
            "required": ["nome", "prontuario", "idade"]
          },
          "origem": { "type": "string" },
          "unidade": { "type": ["string", "null"] },
          "tipos": { "type": "array", "items": { "type": "string", "enum": ["HP", "CO", "IHQ", "CG", "CCV"] } },
          "urgente": { "type": "boolean" },
          "total_amostras": { "type": "integer" },
          "numeros_internos": { "type": "array", "items": { "type": "string" } },
          "situacao": { "type": "string", "enum": ["AGUARDANDO_RECEBIMENTO", "PARCIAL", "RECEBIDA", "DEVOLVIDA", "BLOQUEADA"] }
        },
        "required": ["codigo", "data_solicitacao", "paciente", "origem", "unidade", "tipos", "urgente", "total_amostras", "numeros_internos", "situacao"]
      }
    }
  },
  "required": ["pagina", "por_pagina", "total", "solicitacoes"]
}
```

### [SCHEMA] Saída - Solicitação para conferência (UC002, UC003, UC006)
`GET /api/recebimento/solicitacoes/{codigo}`. O código pode vir com o sufixo da amostra; o sistema usa os 7 primeiros dígitos.
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "SolicitacaoConferencia",
  "type": "object",
  "properties": {
    "codigo": { "type": "string" },
    "numero_amostra_lida": { "type": ["integer", "null"] },
    "paciente": {
      "type": "object",
      "properties": {
        "nome": { "type": "string" },
        "prontuario": { "type": ["string", "null"] },
        "data_nascimento": { "type": ["string", "null"], "format": "date" }
      },
      "required": ["nome", "prontuario", "data_nascimento"]
    },
    "origem": { "type": "string" },
    "especialidade": { "type": ["string", "null"] },
    "unidade": { "type": ["string", "null"] },
    "data_solicitacao": { "type": ["string", "null"], "format": "date" },
    "nao_conformidades_anteriores": { "type": "array", "items": { "type": "object" } },
    "exames": {
      "type": "array",
      "description": "Um item por tipo de exame da AP na solicitação",
      "items": {
        "type": "object",
        "properties": {
          "tipo": { "type": "string", "enum": ["HP", "CO", "IHQ", "CG", "CCV"] },
          "urgente": { "type": "boolean" },
          "procedimento": { "type": ["string", "null"] },
          "numero_interno": { "type": ["string", "null"], "description": "Preenchido se já recebido" },
          "amostras": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "numero_amostra": { "type": "integer" },
                "sigla_exame": { "type": "string" },
                "descricao_material": { "type": ["string", "null"] },
                "exige_descricao": { "type": "boolean" },
                "status_aghu": { "type": "string" },
                "recebivel": { "type": "boolean" }
              },
              "required": ["numero_amostra", "sigla_exame", "descricao_material", "exige_descricao", "status_aghu", "recebivel"]
            }
          }
        },
        "required": ["tipo", "urgente", "procedimento", "numero_interno", "amostras"]
      }
    }
  },
  "required": ["codigo", "numero_amostra_lida", "paciente", "origem", "exames"]
}
```

### [SCHEMA] Entrada - Recebimento (UC005, UC009)
`POST /api/recebimento/solicitacoes/{codigo}/recebimentos`. Uma chamada por tipo de exame, com todas as amostras do tipo e o checklist único completo. "Marcar todos" é só da tela.
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "RecebimentoEntrada",
  "type": "object",
  "properties": {
    "tipo": { "type": "string", "enum": ["HP", "CO", "IHQ", "CG", "CCV"] },
    "amostras": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "properties": {
          "numero_amostra": { "type": "integer", "minimum": 1 },
          "descricao_informada": { "type": ["string", "null"], "maxLength": 200 }
        },
        "required": ["numero_amostra"]
      }
    },
    "sigla_confere": { "type": "boolean" },
    "descricao_confere": { "type": "boolean" },
    "recipientes_confere": { "type": "boolean" },
    "urgente": { "type": "boolean", "description": "Ignorado na CO, que é sempre urgente" },
    "observacoes": { "type": ["string", "null"], "maxLength": 1000 },
    "exame_origem_id": { "type": ["integer", "null"] },
    "referencia_hp": { "type": ["string", "null"], "pattern": "^HP-[0-9]{1,4}/([0-9]{2}|[0-9]{4})$" },
    "referencia_externa": { "type": ["string", "null"], "maxLength": 200, "description": "Só Paciente Externo" },
    "caminho_externo": { "type": ["string", "null"], "enum": ["FRASCO", "REVISAO", "IHQ_EXTERNA", null], "description": "Só Paciente Externo; REVISAO só HP; IHQ_EXTERNA só IHQ" },
    "etapas_realizadas_fora": { "type": "array", "items": { "enum": ["MACROSCOPIA", "PROCESSAMENTO"] }, "uniqueItems": true },
    "numero_cmce": { "type": ["string", "null"], "maxLength": 30, "description": "Só Paciente Externo" },
    "recebido_sem_material": { "type": "boolean", "default": false }
  },
  "required": ["tipo", "amostras"],
  "if": { "properties": { "recebido_sem_material": { "const": true } }, "required": ["recebido_sem_material"] },
  "then": { "description": "Checklist físico não se aplica" },
  "else": {
    "properties": {
      "sigla_confere": { "const": true },
      "descricao_confere": { "const": true },
      "recipientes_confere": { "const": true }
    },
    "required": ["sigla_confere", "descricao_confere", "recipientes_confere"]
  }
}
```

### [SCHEMA] Saída - Recebimento
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "RecebimentoSaida",
  "type": "object",
  "properties": {
    "numero_interno": { "type": "string", "pattern": "^(HP|HD|CO|IH|CG|CV|RI)-[0-9]{4}/[0-9]{2}$" },
    "tipo": { "type": "string" },
    "urgente": { "type": "boolean" },
    "recebido_por": { "type": "string" },
    "recebido_em": { "type": "string", "format": "date-time" },
    "tipos_aguardando_recebimento": { "type": "array", "items": { "type": "string" } }
  },
  "required": ["numero_interno", "tipo", "urgente", "recebido_por", "recebido_em", "tipos_aguardando_recebimento"]
}
```

### [SCHEMA] Entrada - Não conformidade (UC004)
`POST /api/recebimento/solicitacoes/{codigo}/nao-conformidades`. Antes do recebimento, sem `exame_id`. Material sem solicitação: `POST /api/recebimento/nao-conformidades`, com `identificacao_material`.
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "NaoConformidadeEntrada",
  "type": "object",
  "properties": {
    "tipo_exame": { "type": ["string", "null"], "enum": ["HP", "CO", "IHQ", "CG", "CCV", null] },
    "identificacao_material": { "type": ["string", "null"], "maxLength": 2000, "description": "Obrigatória quando não há solicitação" },
    "exame_id": { "type": ["integer", "null"] },
    "acao": { "type": "string", "enum": ["DEVOLUCAO", "ESTORNO", "CANCELAMENTO"] },
    "motivo_id": { "type": "integer" },
    "detalhamento": { "type": ["string", "null"], "maxLength": 2000, "description": "Obrigatório se o motivo exige" },
    "numero_cmce": { "type": ["string", "null"], "maxLength": 30 },
    "medico_solicitante": { "type": ["string", "null"], "maxLength": 200 }
  },
  "required": ["acao", "motivo_id"]
}
```

### [SCHEMA] Entrada - Cancelamento de exame (UC010)
`POST /api/exames/{id}/cancelamento`
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "CancelamentoEntrada",
  "type": "object",
  "properties": { "motivo": { "type": "string", "minLength": 1, "maxLength": 2000 } },
  "required": ["motivo"]
}
```

O esquema de `AuditLog` (usuário, categoria, ação, recurso, dados anteriores e novos, IP) é do framework e não muda.

## 5. Regras de Integridade

**Recepção**
* `tipo` + `ano` + `sequencial` são únicos. Todo exame tem número, gerado só na confirmação do recebimento.
* No máximo um exame não cancelado por `codigo_solicitacao` + `tipo`. Um exame estornado não gera outro: quando a amostra volta corrigida, o mesmo exame é recebido de novo, **mantém o nº interno**, e a não conformidade passa a `RECEBIDA_DEPOIS`. O estorno continua no histórico.
* O checklist físico não se aplica ao IHQ recebido sem material (`recebido_sem_material`).
* A sequência é incrementada dentro da transação do exame, sem número repetido nem pulado (RNF005).
* `exame_id` + `numero_amostra` são únicos em `amostras`.
* O exame só é recebido com **todas** as amostras do seu tipo na solicitação, e com os três itens do checklist verdadeiros (gravados em `conferencias_amostra`). Faltando amostra, cabe só a não conformidade.
* O servidor relê o AGHU antes de gravar e recusa itens com status `EX`, `LI` ou `CA`. Do cliente vêm só as marcações e os dados da Recepção.
* `descricao_informada` é obrigatória quando a sigla tem `exige_descricao`.
* Paciente interno sem prontuário não é recebido; Paciente Externo pode vir sem prontuário.
* **Externo (RF006, RF022):** `caminho_externo`, `etapa_inicial`, `etapas_realizadas_fora`, `referencia_externa` e `numero_cmce` só são preenchidos quando a origem da solicitação é Paciente Externo; nos demais, o recebimento é recusado (422). `REVISAO` só em HP, com `etapa_inicial = MICROSCOPIA`. `IHQ_EXTERNA` só em IHQ, com `etapa_inicial = IHQ`. `FRASCO` mantém o caminho normal (`etapa_inicial` nula). `externo` é verdadeiro em toda solicitação Paciente Externo, e `etapa_atual` começa na `etapa_inicial` quando ela existe.
* `urgente` é sempre verdadeiro na CO.
* Uma única impressão de `FICHA` por exame. Etiquetas podem ser reimpressas por amostra.
* `nao_conformidades`: `exame_id` nulo em `ANTES_RECEBIMENTO` (só `DEVOLUCAO`) e preenchido em `APOS_RECEBIMENTO` (`ESTORNO` ou `CANCELAMENTO`). O registro nunca é apagado (RNF004).

**Fluxo do exame**
* **Sem pular etapa (RF008):** `etapa_atual` só muda por `movimentacoes`, seguindo o caminho do tipo. Exceções: retorno por erro, retorno à `etapa_retorno` e o externo, que já nasce na `etapa_inicial` (`MICROSCOPIA` na revisão, `IHQ` na IHQ externa), sem passar pelas etapas do meio.
* **Congelação (RF024):** todo CO recebido nasce com `etapa_atual = CONGELACAO`, urgente e com a sua linha em `congelacoes`. Só sai da fila por "Concluir congelação", que exige residente, patologista, `qtde_laminas` ≥ 1, `laudo_texto` e `laudo_copiado_aghu`; grava `concluido_em` e leva o exame a `ARQUIVO`. Mudar o laudo desfaz `laudo_copiado_aghu`. Depois de concluída, a congelação não é editada. O sistema não escreve no AGHU.
* **Trava de registro (RNF007):**
    * Recepção: só sai com o recebimento confirmado.
    * Macroscopia: só sai com cassete registrado; a quantidade de cassetes não é alterada no Processamento.
    * Processamento (HP/HD): só sai por "Encaminhar à Microscopia", com técnico responsável e, em cada bloco, a lâmina HE e uma lâmina de cada coloração especial da Macroscopia. Não há registro de etapas internas nem laudo.
    * Processamento (citologia): CCV com citotécnico, lâminas e triagem feita; CG com técnico, lâminas e "tem cell-block?" respondido. O cell-block é um cassete (`CELL_BLOCK`) com as suas lâminas.
    * IHQ: só segue para a Microscopia com a rodada em `LAMINAS_PRONTAS`.
    * Microscopia: só segue para o Arquivo com laudo `APROVADO`. Retornos técnicos (recorte, revisão, coloração, correção da macro) não exigem laudo. Depois do laudo do IHQ, o HP de origem volta à fila da Microscopia para ser fechado; os dois continuam independentes (cada um pode ser liberado ou cancelado sem o outro).
* **Unicidade:** uma movimentação em trânsito por exame; uma reserva ativa por exame + etapa; uma macroscopia, um processamento e uma congelação por exame; `exame_id` + `letra` em `cassetes`; `macroscopia_id` + `coloracao_id` em `coloracoes_macroscopia`; `exame_id` + `numero` em `rodadas_ihq`.
* **Vínculos:** IHQ se liga só a HP: aponta para um HP interno (`exame_origem_id` ou `referencia_hp`), ou, se o material for externo, tem `referencia_externa`. O HP da sobra da congelação é um exame independente, sem vínculo com o CO (P14). Toda lâmina tem `cassete_id` ou `amostra_id`. `REVISAO_PECA` só em HP/HD; a citologia não tem revisão de peça. `referencia_hp` e `exame_origem_id` não são preenchidos juntos. Cancelar um exame não cancela os vinculados.

**Gerais**
* Todo login é chave estrangeira para `usuarios`.
* Urgência booleana e listas controladas, sem texto livre onde há lista; texto livre só em "Outra".
* Registro assinado só muda por `retificacoes`, com justificativa.
* Sem exclusão física; `audit_logs` nunca é excluído (RNF002).
* Só o perfil de patologista aprova laudo.
* A Recepção lê `laudos.situacao`, nunca `laudos.texto` de laudo ainda não liberado. É a única restrição de visibilidade no MVP; o controle geral do que cada perfil vê fica fora.

## 6. Cobertura da planilha interna
Só a aba HP tem dados reais (6.490 linhas de 2024). As demais são modelos com uma linha de exemplo.

| Aba | Destino |
| :--- | :--- |
| HP e HP_ | Recepção em `exames` e `amostras`; "Urg.?" em `urgente`; "Procedimento" pela sigla; macro em `macroscopias` e `cassetes` ("Nº Fragmentos", "H/M", "Col. Esp.", "Sobra?"); "Col. Esp." em `coloracoes_macroscopia`; processamento em `processamentos` ("Técnico Responsável", "Data Saída do Processamento" em `encaminhado_em`) e `laminas` ("QTDE Lâminas" e "Quantidade de blocos" calculados); "Novo Recorte/coloração esp." / "Data Saída do Recorte" e "Material complementa?" / "Data saída complemento" em `pedidos_complemento`; "Retirada/Saída" em `movimentacoes`; laudo em `laudos` e `liberado_em` |
| HPDerm | `exames` tipo HP com prefixo `HD` e sequência própria (sigla `HPDER`); mesmo fluxo do HP; "SAÍDA" em `processamentos.encaminhado_em` |
| IHQ | `exames` tipo IHQ (`exame_origem_id` ou `referencia_hp` no lugar de "Nº HISTO"; "Urgente" em `urgente`); blocos em `rodadas_ihq_blocos`; anticorpos (até 19) em `rodadas_ihq_anticorpos`; responsável, quantidade de lâminas e "Reações Saída" em `rodadas_ihq`; "Enviado ao AC Camargo?" em `pedidos_complemento` (`REDE_TERCEIRIZADA`), só exibido na IHQ |
| CCV | `exames`; "Citotécnico", triagem feita e saída para o citopatologista em `processamentos`; quantidade de lâminas em `laminas`; citopatologista e data de digitação em `laudos` (`patologista`, `digitado_em`) |
| CG | `exames`; técnico responsável, "Tem Cell Block?", data da saída e patologista destinado em `processamentos`; quantidade de lâminas em `laminas`; o cell-block é um cassete `CELL_BLOCK` |
| Congela | `exames` tipo CO ("Nº CONGELA" é o nº interno CO-0000/AA) e `congelacoes` (residente, patologista, qtde. de lâminas, laudo e marcação do AGHU); nome, registro, sexo, material e data vêm do AGHU. Horários, margens e "informado ao cirurgião" não são registrados |
| Rev. Int. | Revisão com nº próprio `RI` e "Caso p/ revisão" (nº do caso revisado) |
| CASOS REVISAO | Revisões externas com decisão de abrir IHQ: `exames`, `pedidos_complemento` (`IHQ`) e cancelamento (UC010) |
| Rejeição | `nao_conformidades` |
| Caixas de listagem | `procedimentos`, `motivos_nao_conformidade`; origens e médicos vêm do AGHU |
| sss | Vazia |

Colunas calculadas, sem campo próprio: nome e idade (AGHU), A/E (de `origem`), "QTDE Peças" (contagem de amostras), quantidade de blocos e lâminas, "Dias Liberação", "Status", "Tem IHQ?" e "Quant Anticorpos".

## 7. Pendências que afetam o modelo

| Código | Pendência | Efeito no modelo |
| :--- | :--- | :--- |
| P3 | Revisão de material externo: nº `RI` ou `HP` | Novo tipo de exame ou só `pedidos_complemento` |
| P7 | Quando a devolução vira cancelamento | Regra entre `ESTORNO` e `CANCELAMENTO`. Hipótese pelos dados: estorno até `AE` (área executora), cancelamento a partir de `EX` (executando) |
| P12 | Arquivamento como status final | Etapa `ARQUIVO` com ou sem registro próprio |
| P13 | Ordem sistema × AGHU no recebimento | Nenhum: o recebimento no AGHU é feito fora do sistema |
| P14 | O HP da sobra da congelação deve ser vinculado ao CO? | Hoje não há vínculo; se houver, o HP passa a apontar para o CO por `exame_origem_id` |
| P15 | Na CCV, quem cora é a mesma pessoa que faz a triagem? A planilha tem uma única coluna "Citotécnico" | Hoje um só `processamentos.citotecnico_id`; se forem pessoas diferentes, um campo a mais |
| P16 | Na congelação, a coloração e a montagem são feitas pelo residente na bancada (16/09) ou no Processamento (TO-BE)? | Hoje o CO não passa pelo Processamento; se passar, o caminho do CO ganha a etapa `PROCESSAMENTO` |
| P17 | O laudo do IHQ é feito pelo patologista que acompanha o HP ou por um patologista dedicado à IHQ? | Define quem vê o IHQ na fila da Microscopia (`laudos.patologista`) |
| P18 | Lista fechada de colorações especiais e de anticorpos | Carga de `coloracoes` e `anticorpos` |
| — | Sigla `CITO` (citologia oncótica) no laboratório 207 | Hoje tratada como HP, com descrição informada na Recepção |
| — | `COLUT` × `COUT2` | Qual é biópsia e qual é peça de colo uterino |

## 8. Migração
A migração `b7d4c1e9a2f0` criou as tabelas da Recepção com o checklist e a devolução gravada como exame. A próxima migração Alembic:
* cria `usuarios` e preenche com os logins já gravados, antes das chaves estrangeiras de login;
* mantém `conferencias_amostra` como está (checklist único replicado por amostra; "marcar todos" é só da tela);
* cria `usuarios_perfis`;
* move as linhas de `exames` com `status = DEVOLVIDO` para `nao_conformidades` (`momento = ANTES_RECEBIMENTO`) e remove a coluna `status`;
* em `exames`: torna `numero_interno` e `sequencial` obrigatórios, com `numero_interno` no formato `SIGLA-0000/AA`; acrescenta `etapa_atual = 'RECEPCAO'`, `observacoes`, `recebido_sem_material`, `cancelado_*`, `liberado_em`, `arquivado_em`; remove `quantidade_pecas` e `procedimento_id`;
* cria `siglas_exame` e renomeia `procedimentos_hp` para `procedimentos`;
* em `nao_conformidades`: acrescenta `codigo_solicitacao`, `tipo_exame`, `momento`, `acao` e `situacao`; troca `observacao` por `detalhamento` opcional;
* acrescenta `exige_detalhamento` em `motivos_nao_conformidade`;
* cria `impressoes`;
* em `nao_conformidades`: acrescenta `identificacao_material`; torna `codigo_solicitacao` e `tipo_exame` opcionais;
* acrescenta `amostra_id` em `laminas`;
* remove `amostras.bancada` e `amostras.recebida`, que repetem dados do exame.
* cria `congelacoes` (RF024) e uma linha para cada CO já recebido; os CO ainda na Recepção passam a `etapa_atual = 'CONGELACAO'`;
* em `exames` (migração do exame externo, RF006/RF022): acrescenta `externo`, `caminho_externo`, `etapa_inicial`, `etapas_realizadas_fora`, `referencia_externa` e `numero_cmce`.

Cada feature seguinte cria as suas tabelas na própria migração.