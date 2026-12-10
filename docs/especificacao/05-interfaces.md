# Interfaces e Integrações

## 0. Mapa de telas
Menu lateral: Consulta, Recebimento, Filas de trabalho (Congelação, Macroscopia, Processamento, IHQ, Microscopia e Arquivo), Rede terceirizada, Indicadores e urgências e Administração. Não há fila nem tela de Citopatologia nem de escrutínio: a parte técnica da citologia é a tela "Processamento – citologia" e a leitura e o laudo ficam na Microscopia.

As telas não exibem caixas de aviso explicativo; as regras ficam nesta especificação. A tela mostra só dados, estados (ex.: selo "Urgente", situação da fila) e mensagens de erro ou pendência que impedem concluir uma ação.

| Tela | Fila / setor | Requisitos | Situação |
| :--- | :--- | :--- | :--- |
| Recebimento: lista, conferência, não conformidade, recebimento concluído e vários exames | Recepção | RF003 a RF007, RF011, RF021, RF022 | Implementada |
| Exame externo (Paciente Externo): "Como o material chegou", etapas já realizadas fora, referência de origem, nº CMCE e prévia do nº interno e do próximo setor (na conferência do Recebimento) | Recepção | RF006, RF022 | Implementada |
| Estornar ou cancelar exame (rota `/recebimento/exames/:id/estornar-cancelar`): estorno só antes de o material chegar ao setor seguinte ou de a congelação ser iniciada (regra provisória, P7); o estornado sai das filas e é recebido de novo com o mesmo nº; o cancelamento exige observação e vale em qualquer etapa | Recepção | RF011, UC004, UC010 | Implementada |
| Fila de Congelação e Congelação do exame | Congelação | RF020, RF024 | Implementada |
| Macroscopia | Macroscopia | RF014, RF015, RF025 | A implementar |
| Processamento (HP/HD) | Processamento | RF026 | A implementar |
| Processamento – citologia (CG/CCV) | Processamento | RF026 | A implementar |
| IHQ – rotina técnica (rotas `/filas/ihq` e `/filas/ihq/:id`, API `/api/ihq`) | IHQ | RF013 | Implementada |
| Microscopia: fila, laudo, complementos e laudo da IHQ (rotas `/filas/microscopia`, `/filas/microscopia/:id` e `/filas/microscopia/ihq/:id`, API `/api/microscopia`) | Microscopia | RF013, RF014, RF023 | Implementada |
| Arquivo | Arquivo | RF008 | A implementar |
| Consulta e histórico, com a árvore frasco → blocos → lâminas (rota `/consulta`) | — | RF018 | Implementada |
| Rejeitadas e não conformidades, com exportação CSV (rota `/recebimento/nao-conformidades`) | Recepção | RF011, RF019 | Implementada |
| Indicadores e urgências: alerta de nova congelação, cards do mês, painel de urgências e exames por etapa (rota `/indicadores`, API `GET /api/indicadores`). Prazos provisórios em `PRAZO_LAUDO_DIAS` e `PRAZO_CONGELACAO_HORAS`; "Aguardando complemento" fica em 0 até existir o registro de complementos | — | RF019, RF020, RF030 | Implementada |
| Administração: usuários e perfis validados no AD (inativação em vez de exclusão) e escala de plantão da congelação, com auditoria em `audit_logs` (rota `/configuracoes`, API `/api/administracao`) | — | RF002, RF020 | Implementada |

## 1. Telas da Recepção
Rota `/recebimento`, disponível no menu lateral como "Recebimento" para usuários autenticados. Telas do protótipo: lista (1), conferência (2), não conformidade (3), recebimento concluído (4) e vários exames (17).

### Lista de solicitações (tela 1)
* **Busca:** um único campo aceita a etiqueta do AGHU ou a etiqueta interna (`HP-0001/26-2`), lida ou digitada. O campo recebe foco ao abrir a tela e fica sempre visível.
* **Lista inicial:** aparece ao abrir a tela e mostra **só as solicitações que ainda têm pelo menos uma amostra da AP para receber**: status no AGHU que permite o recebimento (`AC`, `EC`, `CO`, `AE` ou `PE`, tabela `status_item_aghu`) e exame ainda não recebido no sistema. Saem da lista as solicitações com todos os exames já recebidos e as que só têm itens `EX`, `LI` ou `CA`; essas são encontradas pela Consulta. São 10 por página: Congelação ainda não recebida no topo e, depois, da mais antiga para a mais nova (UC001). Mostra código, data, nome, idade, prontuário, origem, clínica, unidade, tipos de exame, amostras recebíveis e situação, além do nº interno quando já existe e do motivo da devolução pendente. Não mostra informações clínicas. Clicar em uma linha abre a conferência, pelo mesmo fluxo da leitura.
* **Filtros e ordenação:** por coluna, aplicados no servidor antes da paginação, assim como a regra das recebíveis: o total e o número de páginas contam só as solicitações que aparecem. Uma ordenação escolhida substitui a prioridade da CO.
* **Paginação da lista:** botões Anterior e Próxima e botões numerados com a primeira e a última página, a atual em destaque e as vizinhas dela; os saltos aparecem como reticências.
* **Situação na lista:** Aguardando recebimento; Recebida em parte (um exame da solicitação já recebido e outro ainda recebível); Devolvida à origem (não conformidade pendente; pode ser recebida de novo). "Recebida" e "Sem exame recebível" aparecem só na conferência, aberta pela leitura da etiqueta.
* **Material sem solicitação:** botão que abre a não conformidade sem solicitação do AGHU (tela 3).

### Conferência (telas 2 e 17)
* **Resumo da solicitação:** código, situação, selo "Urgente", número de exames e todas as colunas da view: paciente, prontuário, nascimento e idade, data da solicitação, origem e unidade, clínica, convênio e informações clínicas. O texto clínico preserva as quebras de linha e, se for longo, começa recolhido, com a opção "Ler tudo". "Voltar para a lista" encerra a conferência sem gravar.
* **Urgente:** aparece quando um exame foi gravado como urgente ou quando há exame de CO (RF021).
* **Um bloco por exame:** cada tipo (HP, CO, IHQ, CG, CCV) tem o seu bloco, com nome, siglas, laboratório e a tabela das amostras (número, descrição do AGHU e status). **O exame é recebido inteiro**: não há caixa por amostra. Se faltar amostra ou alguma estiver bloqueada, o bloco mostra o motivo e o caminho é a não conformidade.
* **Vários exames:** com mais de um exame, cada bloco tem "Receber agora" (marcado nos recebíveis). Com CO e HP, a CO pode ser recebida agora e o HP quando a sobra voltar da congelação. Cada exame recebe o seu número.
* **IHQ e HP da mesma solicitação:** a IHQ fica vinculada ao HP automaticamente (`exame_origem_id`), mesmo que os dois sejam recebidos em momentos diferentes. Recebida junto com o HP, ela usa o material dele: não tem frasco próprio nem checklist. O HP não se vincula à CO: a sobra da congelação é recebida como um HP comum, com número próprio (vínculo em aberto com o HC). Sem HP na solicitação, a IHQ tem o próprio checklist e aceita a referência opcional a um HP anterior ao sistema, no formato `HP-AAAA/N`.
* **Checklist:** um por exame, com três itens (siglas × conteúdo, descrições × frascos e nº de recipientes) e o botão "Marcar todos". Começa desmarcado.
* **Amostra sem descrição no AGHU:** a linha pede o material do frasco, obrigatório para receber.
* **Dados complementares:** urgência em todos os exames (começa em "Não"; a CO é sempre urgente). No HP, quantidade de peças (inteiro a partir de 1) e procedimento, já preenchido quando a sigla indica um só (`siglas_exame`).
* **Como o material chegou (só Paciente Externo, RF006 e RF022):** quando a origem da solicitação é Paciente Externo, cada bloco de exame a receber mostra este painel; nas demais origens ele não aparece. O painel tem:
    * três opções, com só as válidas para o tipo habilitadas: **Frasco** (fluxo normal, qualquer tipo, já marcada), **Bloco ou lâmina para revisão** (só HP; vai direto para a Microscopia, sem Macroscopia e Processamento) e **Bloco e lâmina para IHQ** (só IHQ; vai direto para o fila de IHQ);
    * as etapas feitas fora, em caixas de marcar: Macroscopia e Processamento;
    * a referência do exame de origem (instituição e nº do bloco ou lâmina), opcional, até 200 caracteres;
    * o nº do agendamento no CMCE, opcional, até 30 caracteres.
  Não há botão nem tela de entrada separada para o externo: ele é recebido pela lista, como qualquer solicitação.
* **Exame já recebido:** o bloco mostra o nº interno, quem recebeu e quando, os dados gravados e o link para as etiquetas e a ficha.
* **Barra de ações:** fixa no rodapé, com o resumo ("HP: 3 amostras · checklist 2 de 3 · próximo setor: Macroscopia") ou a primeira pendência; o próximo setor segue o caminho do tipo ou, no externo, o caminho escolhido (ex.: "próximo setor: Microscopia" na revisão), "Registrar não conformidade" e "Concluir recebimento" (ou "Concluir recebimento dos N exames"). Concluir grava todos os exames marcados numa só transação e abre a tela 4.
* **Não conformidades da solicitação:** abaixo dos exames, cada registro mostra tipo, motivo, detalhamento, nº no CMCE, médico solicitante, quem registrou e a situação (aguardando nova amostra ou recebida depois, por quem e quando). As pendentes também aparecem num alerta acima dos exames.

### Não conformidade (tela 3)
Modal com a origem do material: **Solicitação do AGHU** (a aberta, não editável; devolve os exames ainda não recebidos, um registro por exame) ou **Material sem solicitação** (identificação do material obrigatória e tipo de exame opcional). Motivo obrigatório; detalhamento obrigatório só no motivo "Outra"; nº no CMCE e médico solicitante opcionais. A ação é sempre a devolução à origem, sem gerar nº interno. Ao confirmar, o termo de não conformidade é impresso e a lista volta atualizada.

### Recebimento concluído (tela 4)
Rota `/recebimento/concluido?exames=1,2`. Mostra, para cada exame, o nº interno em destaque, o resumo (amostras, peças, procedimento, origem e clínica) e os botões "Imprimir etiquetas (N)" e "Imprimir ficha de trabalho". A ficha é impressa uma única vez: depois, o botão fica desabilitado. A prévia mostra a etiqueta da primeira amostra; uma etiqueta avulsa pode ser reimpressa. O campo "Próxima solicitação" recebe o foco, e a leitura abre direto a conferência. Com um CO entre os recebidos, a tela oferece o link para a fila da Congelação; o acionamento do residente de plantão, do patologista e do técnico é feito pela Recepção, fora do sistema (RF020, RF024).

**Etiqueta:** uma por frasco, com o código de barras Code 128 de `HP-0001/26-2` (nº interno e amostra), o nº interno, a amostra ("Amostra 2 de 3") e a descrição, o nome do paciente e o prontuário. **Ficha de trabalho:** nº interno com código de barras, urgência, dados do paciente e da clínica, peças, procedimento, exame de origem, informações clínicas, amostras e um espaço para a macroscopia. O nome do paciente e as informações clínicas são lidos do AGHU na hora da impressão e não são gravados.

## 1.1 Fila de Congelação (RF024, UC014)
Item "Congelação" no grupo "Filas de trabalho" do menu, antes de Macroscopia. A fila de Microscopia não mostra CO.

### Fila da Congelação
Rota `/filas/congelacao`. Lista os CO com `etapa_atual = CONGELACAO`, todos urgentes, do recebido há mais tempo para o mais recente: nº interno (CO-0000/AA), nº da solicitação, prontuário, recebido em e por quem, residente, patologista e a etapa atual. Os concluídos saem da fila. Clicar na linha abre o CO. Sem dados clínicos nem nome do paciente (a fila não consulta o AGHU).

### Congelação do exame
Rota `/filas/congelacao/{exame_id}`.
* **Etapas:** Recepção → Congelação → Laudo → Copiado para o AGHU, com a etapa atual destacada. Laudo fica feito quando há texto; Copiado, quando "laudo registrado no AGHU" está marcado.
* **Dados do AGHU (somente leitura):** nº interno, nº da solicitação AGHU, nome do paciente, registro (prontuário), sexo, material (descrição de cada amostra) e data da solicitação. Lidos na hora; o nome e o sexo não são gravados.
* **Dados da congelação:** residente, patologista responsável e quantidade de lâminas (inteiro a partir de 1). "Salvar" grava sem concluir.
* **Laudo:** campo de texto livre, escrito pelo patologista. "Copiar laudo" copia o texto para a área de transferência (desabilitado sem texto) e confirma "Laudo copiado". O registro no AGHU é manual: o usuário cola o texto lá e marca "Laudo registrado no AGHU"; a tela mostra quem marcou e quando. Mudar o texto depois desfaz a marcação.
* **Concluir congelação:** habilitado com residente, patologista, lâminas, laudo e a marcação do AGHU. Tira o CO da fila e o encerra (segue para o Arquivo); depois, a tela fica só para leitura.
* Não há campos de horários dos passos, margens, "informado ao cirurgião" nem contador de 30 minutos. Nova margem é um novo CO, recebido pela Recepção.

## 1.2 Processamento (HP/HD) (RF026, UC015)
Fila do Processamento, com urgentes no topo e depois por chegada.
* **Recebi:** registra a chegada do exame ao Processamento.
* **Blocos (só leitura):** os cassetes definidos na Macroscopia, com letra e topografia, e as colorações especiais anotadas lá ("Col. Esp."), que valem para todos os blocos.
* **Técnico responsável:** obrigatório para encaminhar.
* **Lâminas por bloco:** lista de lâminas com coloração (HE ou especial) e quantidade, já preenchida com 1 HE + 1 de cada coloração especial da Macroscopia. "+ Lâmina" acrescenta outra no bloco.
* **Totais calculados:** "Quantidade de blocos" e "QTDE Lâminas".
* **Encaminhar à Microscopia:** grava a data de saída do processamento ("Data Saída do Processamento"; no HD, "SAÍDA") e leva o exame à fila da Microscopia.
* **Complementos:** novo recorte e coloração especial pedidos na Microscopia aparecem na fila; ao concluir, informam a quantidade de lâminas novas no mesmo bloco, e a data de conclusão é gravada.
* Não há campos de data por etapa interna (histotécnico, inclusão, corte, coloração, montagem), laudo nem distribuição de lâminas por pessoa.

## 1.3 Processamento – citologia (CG/CCV) (RF026, UC016)
Na mesma fila do Processamento (bancada do citopatológico). CG e CCV não passam pela Macroscopia.
* **CCV:** citotécnico, quantidade de lâminas e "triagem feita"; "Encaminhar à Microscopia" grava a data de saída para o citopatologista.
* **CG:** técnico responsável, quantidade de lâminas, "tem cell-block?" (sim/não) e patologista destinado; "Encaminhar à Microscopia" grava a data da saída. Com cell-block, o bloco aparece com as suas lâminas, como no histopatológico.
* Na Microscopia, o laudo do CCV registra o citopatologista e a data de digitação.

## 1.4 IHQ – rotina técnica (RF013, UC017)
Fila de IHQ, com urgentes no topo e a situação de cada IHQ: a fazer, em andamento ou lâminas prontas.
* **Do exame (só leitura):** nº interno (IH-0000/AA), HP de origem ("Nº HISTO") e urgência; o envio ao A.C. Camargo, quando decidido na Microscopia.
* **Rotina:** blocos usados do HP, anticorpos (lista fechada; a planilha tem até 19), responsável e quantidade de lâminas.
* **Lâminas prontas:** leva o IHQ à fila da Microscopia, onde o patologista escreve o laudo do IHQ (UC018); depois, o HP de origem volta à fila da Microscopia para ser fechado.
* Não há campos de data por etapa interna.

## 1.5 Microscopia (RF013, RF014, RF023)
Fila da Microscopia com HP/HD, CG, CCV, IHQ (para laudo) e o HP de origem que volta depois do laudo do IHQ. Não recebe CO.
* **Complementos:** tipo (novo recorte, coloração especial, revisão da peça, IHQ ou rede terceirizada), detalhe (bloco e coloração), quem pediu e data do pedido; a quantidade de lâminas novas e a data de conclusão vêm do setor que atende.
* **Laudo:** texto livre, copiado manualmente para o AGHU.

## 2. Hardware

### Leitor de código de barras
A pistola funciona como teclado: envia os caracteres do código e depois Enter. A tela foi feita para esse uso, sem mouse:

* Enter dispara a busca; leituras repetidas durante uma busca são ignoradas.
* Depois de cada busca, o foco permanece no campo com o texto selecionado, então a próxima leitura substitui o valor anterior.
* Ler outro frasco da solicitação aberta rola até a amostra lida, marca a linha com "Lida agora" e **mantém o que já foi preenchido**. O foco continua no campo.

### Formato do código lido
Interpretado por `interpretar_codigo_lido()`, em `src/helpers/etiqueta_helper.py` (RNF002). O código da solicitação tem 6 ou 7 dígitos, e os exemplos abaixo são inventados. O formato real da etiqueta ainda será confirmado.

| Entrada | Exemplo | Resultado |
| :--- | :--- | :--- |
| Só o código | `9000101` | Solicitação |
| Código + amostra em 3 dígitos | `9000101001` | Solicitação e amostra 1 |
| Código, hífen e amostra | `9000101-1` | Solicitação e amostra 1 |
| Etiqueta interna | `HP-0001/26-2` | Exame HP-0001/26, amostra 2 (abre a solicitação dele) |
| Amostra zero, 8 dígitos ou outro formato | `99000101` | HTTP 422 |

Oito dígitos são recusados por serem ambíguos e por terem o tamanho do prontuário, que pode ser bipado por engano. A etiqueta interna é interpretada por `interpretar_etiqueta_interna()` e montada por `montar_codigo_etiqueta()`, no mesmo arquivo; a busca dela usa `GET /busca?codigo=`, porque a barra não cabe no caminho.

### Etiquetadora e impressoras térmicas
Etiquetas, ficha e termo são impressos pela impressão do navegador (`window.print()`), com uma área própria para o papel (`AreaDeImpressao.vue`). O código de barras é Code 128 B, gerado em SVG sem dependência externa (`frontend/src/helpers/code128.ts`). O tamanho da etiqueta e o driver da etiquetadora ainda serão confirmados com o setor (RF008, RF009).

## 3. Software: integração com o AGHU
O sistema só **lê** o AGHU (RN-01, RNF001). Não existem endpoint, método ou SQL de escrita no AGHU.

### Contrato da `SolicitacaoProviderInterface`
Arquivo: `src/providers/interfaces/solicitacao_provider_interface.py`.

```python
async def obter_solicitacao_por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]
```

Retorna `None` quando o código não existe. Quando existe, retorna o formato abaixo, com dados inventados:

```json
{
  "codigo": "9000101",
  "data_solicitacao": "2026-03-02",
  "nome_paciente": "Z.Y.X.",
  "data_nascimento": "1980-05-14",
  "prontuario": "99000101",
  "especialidade": "CIRURGIA GERAL",
  "origem": "Internação",
  "unidade": "9º SUL",
  "informacoes_clinica": "Texto clínico fictício para teste.",
  "itens": [
    {
      "numero_amostra": 1,
      "codigo_lab": "207",
      "sigla_exame": "APECR",
      "nome_exame": "ANATOMOPATOLÓGICO - PEÇA CIRÚRGICA",
      "descricao_material": "Fragmento fictício de cólon",
      "cod_status_item": "CO",
      "status_item_exame": "COLETADO"
    }
  ]
}
```

A conversão de `codigo_lab` em bancada e a regra de status são regras de negócio e ficam no controller.

Para a lista, `listar_solicitacoes(pagina, por_pagina, codigos_status, codigos_lab)` retorna `{"total": int, "solicitacoes": [...]}`, com cada solicitação nesse mesmo formato. O CSV é relido a cada consulta e só a página pedida é montada, sem guardar dados de pacientes em memória.

| Implementação | Situação |
| :--- | :--- |
| `SolicitacaoCsvProvider` | Em uso. Lê o arquivo indicado em `SOLICITACAO_CSV_PATH` (padrão: `data/solicitacoes_aghu_exemplo.csv`) |
| `SolicitacaoPostgresProvider` | Consulta `vw_solicitacao` com `src/providers/sql/solicitacao/obter_solicitacao.sql`. Testado com sessão simulada, ainda não no banco real; o schema e os tipos estão como `TODO` |

A fonte de dados é escolhida pela constante `STRATEGY` em `src/routers/recebimento.py`. Os dois providers usam `montar_solicitacao()`, de `solicitacao_mapeamento.py`, que remove caracteres invisíveis e espaços repetidos e converte as datas. Nas informações clínicas, as quebras de linha são preservadas.

### Layout do CSV (`vw_solicitacao`)
> **O arquivo real tem dados de pacientes e nunca vai para o Git.** `data/vw_solicitacao_atualizado.csv` está no `.gitignore`. Para usá-lo, aponte `SOLICITACAO_CSV_PATH` para ele no `.env`. Os testes usam `data/solicitacoes_aghu_exemplo.csv`, com o mesmo cabeçalho e dados inventados.

Formato: separado por vírgula, UTF-8 (com ou sem BOM), com cabeçalho e **uma linha por amostra**. Os dados do paciente se repetem em cada linha. Se faltar coluna, a API responde 503. O dicionário das colunas está em `04-modelo-dados.md`.

### Mapeamento de bancadas
Fica na tabela `bancadas_laboratorio`, sem regra no código. Laboratório sem mapeamento ou inativo não é recebível.

| `codigo_lab` | Bancada | Prefixo do nº interno | Siglas no CSV atual |
| :--- | :--- | :--- | :--- |
| 207 | HP | `HP` (`HD` para HPDER) | APECR, HPDER, MBIOP, MPCIR, COLUT, COUT2, CITO |
| 203 | CG | `CG` | CITOP, CPMAM |
| 139 | CCV | `CV` | CCVM |
| 205 | CO | `CO` | CONGE |
| 209 | IHQ | `IH` | IMUHI |

O nº interno é **por tipo de exame**, no formato `SIGLA-0000/AA` (ex.: `HP-0001/26`), com sequência por prefixo e por ano de Recife: uma solicitação com dois tipos gera dois exames e dois números. Duas siglas do mesmo tipo ficam em um só exame. O prefixo da sigla (`siglas_exame.prefixo`, hoje só `HD` para HPDER) substitui o do laboratório quando todas as amostras do exame usam a mesma sigla.

### Status do item
Fica na tabela `status_item_aghu`, com os nomes do AGHU (RNF003). A regra vale por item, e status desconhecido bloqueia. A não conformidade é aceita em qualquer status.

| Código | Nome no AGHU | Permite o recebimento |
| :--- | :--- | :---: |
| `AC` | A COLETAR | Sim |
| `EC` | EM COLETA | Sim |
| `CO` | COLETADO | Sim |
| `AE` | AREA EXECUTORA | Sim |
| `PE` | PENDENTE | Sim |
| `EX` | EXECUTANDO | Não |
| `LI` | LIBERADO | Não |
| `CA` | CANCELADO | Não |

### Planilha substituída (RN-07)
| Coluna da planilha | Origem | Destino |
| :--- | :--- | :--- |
| Nº interno | Sistema | `exames.numero_interno` |
| Código AGHU | AGHU | `exames.codigo_solicitacao` |
| Data de entrada | Sistema | `exames.recebido_em` |
| Nome | AGHU (só iniciais) | Lido do AGHU, não gravado |
| Registro | AGHU | `exames.prontuario` |
| Idade | Calculada de `data_nascimento` | Não gravada |
| A/E | Derivada de `origem` (a definir) | `exames.origem` |
| Clínica | AGHU (`especialidade`) | `exames.especialidade` |
| Material | AGHU, ou recepção se vazio | `amostras.descricao_material` ou `descricao_informada` |
| Quantidade de peças (HP) | Recepção | `exames.quantidade_pecas` |
| Urgência (HP) | Recepção, Sim ou Não | `exames.urgente` |
| Procedimento (HP) | Recepção, lista | `exames.procedimento_id` |
| Referência ao HP (IHQ) | Recepção | `exames.referencia_hp` |

| Registro de rejeição | Origem | Destino |
| :--- | :--- | :--- |
| Data | Sistema | `nao_conformidades.registrado_em` |
| Nº no AGHU, exame | AGHU | `nao_conformidades.codigo_solicitacao` e `tipo_exame` (um registro por exame devolvido) |
| Material sem solicitação | Recepção | `nao_conformidades.identificacao_material` |
| Paciente, prontuário, origem, especialidade | AGHU | Lidos do AGHU no termo, não gravados |
| Nº no CMCE | Recepção, opcional | `nao_conformidades.numero_cmce` |
| Médico solicitante | Recepção, opcional | `nao_conformidades.medico_solicitante` |
| Inconformidade | Recepção, lista | `nao_conformidades.motivo_id` |
| Detalhamento | Recepção, obrigatório só no motivo "Outra" | `nao_conformidades.detalhamento` |
| Resolveu? | Sistema, ao receber de novo | `nao_conformidades.situacao` (`RECEBIDA_DEPOIS`), `resolvida_por` e `resolvida_em` |

## 4. API REST
Prefixo `/api/recebimento`. Todas as rotas exigem token (Default-Private Router) e respondem 401 sem ele. Os erros seguem o formato `{"detail": "mensagem"}`. Os esquemas JSON estão em [04-modelo-dados.md](04-modelo-dados.md).

**Perfil:** o perfil `RECEPCAO` (RF002) depende do RBAC local, que será uma feature própria. Hoje, qualquer usuário autenticado acessa estas rotas.

| Método e rota | Entrada | Saída | Erros |
| :--- | :--- | :--- | :--- |
| `GET /motivos-nao-conformidade` | Nenhuma | 200: lista de motivos ativos, com `exige_detalhamento` | 401 |
| `GET /procedimentos-hp` | Nenhuma | 200: lista de procedimentos ativos | 401 |
| `GET /solicitacoes` | `pagina` (padrão 1), `por_pagina` (padrão 10, máximo 100), `somente_recebiveis` (padrão `true`, que a tela usa: só solicitações com amostra em status recebível e exame ainda não recebido no sistema, situação `AGUARDANDO`, `PARCIAL` ou `DEVOLVIDA`; `false` traz todas, com as situações do detalhe), filtros `filtro_*` e `ordenar_por`/`direcao` | 200: página com total, total de páginas e resumo das solicitações. Página além do fim vem vazia | 400 parâmetro inválido; 401; 503 falha ao ler o CSV ou layout inválido |
| `GET /busca?codigo=` | Etiqueta do AGHU ou interna (`HP-0001/26-2`) | 200: o mesmo da rota abaixo | Os mesmos da rota abaixo; 404 nº interno não encontrado |
| `GET /solicitacoes/{codigo}` | Código lido ou digitado | 200: paciente, clínica, situação (as três da lista, mais `RECEBIDA` e `BLOQUEADA`), urgência, um bloco por exame (amostras, recebível, motivo do bloqueio, procedimento sugerido e o exame gravado) e as não conformidades | 400 caractere não permitido; 401; 404 solicitação ou amostra não encontrada; 422 código em formato inválido ou sem itens dos 5 tipos; 503 falha ao ler o CSV ou layout inválido |
| `POST /solicitacoes/{codigo}/recebimentos` | `exames`: para cada um, `tipo`, `checklist`, `urgente`, `descricoes` e, no HP, `quantidade_pecas` e `procedimento_id`; na IHQ sem origem, `referencia_hp`; só em Paciente Externo, `caminho_externo` (`FRASCO`, `REVISAO` ou `IHQ_EXTERNA`), `etapas_realizadas_fora` (`MACROSCOPIA`, `PROCESSAMENTO`), `referencia_externa` e `numero_cmce` | 201: exames com id e nº interno, gravados numa só transação | 400 corpo inválido ou valor fora do controle; 401; 404; 409 já recebido, informando o nº; 422 tipo repetido ou fora da solicitação, amostra bloqueada, checklist incompleto, material ausente, dados de HP ausentes, procedimento ou referência inválidos, dados de externo em origem que não é Paciente Externo, `REVISAO` fora do HP ou `IHQ_EXTERNA` fora da IHQ; 503 banco ocupado, sem nada gravado |
| `POST /solicitacoes/{codigo}/nao-conformidades` | `motivo_id`, `detalhamento`, `numero_cmce` e `medico_solicitante` | 201: id, motivo e tipos devolvidos, sem número | 400 corpo inválido; 401; 404; 409 todos os exames já recebidos; 422 motivo inválido ou detalhamento ausente no motivo "Outra"; 503 |
| `POST /nao-conformidades` | `identificacao_material`, `tipo_exame` opcional e os campos acima | 201: id e motivo | 400 corpo inválido; 401; 422 identificação vazia, motivo inválido ou detalhamento ausente |
| `GET /nao-conformidades/{id}` | Nenhuma | 200: dados do termo, com os tipos devolvidos juntos e o paciente lido do AGHU | 401; 404 |
| `POST /nao-conformidades/{id}/impressoes` | Nenhuma | 201: registro da impressão do termo (pode ser repetida) | 401; 404 |
| `GET /exames/{id}` | Nenhuma | 200: dados das etiquetas e da ficha, com o paciente lido do AGHU, `ficha_impressa` e `etiquetas_impressas` | 401; 404 |
| `POST /exames/{id}/impressoes` | `tipo` (`ETIQUETA` ou `FICHA`) e `numero_amostra` opcional (etiqueta avulsa) | 201: registro, com `reimpressao` | 400; 401; 404 exame ou amostra; 409 ficha já impressa; 422 ficha com amostra |

Os erros de validação de formato respondem 400 pelo handler global do framework. As regras de negócio respondem 422.

### Congelação
Prefixo `/api/congelacao`, também Default-Private. Mutações registradas em `audit_logs` (`NEGOCIO_CLINICO`) com o antes e o depois. O sistema não escreve no AGHU.

| Método e rota | Entrada | Saída | Erros |
| :--- | :--- | :--- | :--- |
| `GET /fila` | Nenhuma | 200: CO na etapa `CONGELACAO`, do mais antigo ao mais novo | 401 |
| `GET /exames/{id}` | Nenhuma | 200: nº interno, solicitação, prontuário, recebimento, amostras (material), dados lidos do AGHU (nome, sexo, data), residente, patologista, lâminas, laudo, marcação do AGHU (com quem e quando), `concluido_em` e `etapa_atual` | 401; 404 exame não encontrado ou não é CO |
| `PUT /exames/{id}` | `residente_id`, `patologista_id`, `qtde_laminas` (≥ 1) e `laudo_texto`, todos opcionais | 200: a congelação atualizada; laudo alterado desfaz a marcação do AGHU | 400; 401; 404; 409 já concluída |
| `PUT /exames/{id}/laudo-registrado-aghu` | `registrado` (booleano) | 200: marcação com `laudo_copiado_por` e `laudo_copiado_em` | 400; 401; 404; 409 já concluída; 422 marcar sem laudo |
| `POST /exames/{id}/conclusao` | Nenhuma | 200: congelação concluída, `etapa_atual = ARQUIVO` | 401; 404; 409 já concluída; 422 falta residente, patologista, lâminas, laudo ou a marcação do AGHU |
