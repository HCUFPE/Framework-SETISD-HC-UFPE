## Why

Na macroscopia, grande parte do texto descritivo se repete para materiais comuns, como biópsia gástrica e útero. As fontes:

- **HC5 RF015:** pede que os laudos da Macroscopia sejam registrados com base em máscaras pré-configuráveis.
- **`02-requisitos.md` RF014:** o patologista ou a chefia cadastra as máscaras por tipo de material. O responsável seleciona a máscara e ajusta o texto, sem alterar o original. As alterações ficam na auditoria com a categoria `CONFIGURACAO`.
- **`03-casos-uso.md` UC035:** “Gerenciar máscaras” tem como ator a Coordenação/Administrador. O UC035 e o RF014 divergem quanto ao ator.
- **11/11:** o AGHU só tem máscaras para mama, colo de útero e “geral”, porque cada tipo de material exigiria uma máscara própria.
- **18/11:** o Turmina descreveu o cadastro em Configurações, com seleção da máscara no registro.
- **04/12:** a máscara é um texto pré-preenchido em que se digitam tamanho, peso e outros dados. O conteúdo é definido pela equipe do SAP. Pode haver campos de seleção e campos obrigatórios dentro dela.

## What Changes

- **Modelo `ApMascaraTexto`** conforme `mascara_texto` em `04-modelo-dados.md`. Campos: nome, tipo de material, etapa (`MACROSCOPIA`), texto, ativo, autor e horários.
- **Lacunas no texto.** O texto aceita lacunas no formato `{{nome}}` (para digitar) e `{{nome: opção 1 | opção 2}}` (para escolher). Ao aplicar a máscara, o sistema mostra um campo para cada lacuna e monta o texto. Lacunas não preenchidas ficam destacadas e impedem a conclusão.
- **Cadastro de máscaras** com a nova permissão `mascaras:gerenciar`, concedida a `COORDENACAO_ADMINISTRADOR` (a extensão a `PATOLOGISTA_PRECEPTOR` aguarda o SAP):
  - `GET /api/ap/mascaras` lista inclusive as desativadas;
  - `POST /api/ap/mascaras` cria, e `PUT /api/ap/mascaras/{id}` edita (a máscara desativada precisa ser reativada antes);
  - `PATCH /api/ap/mascaras/{id}/situacao` desativa ou reativa. Não há exclusão física, para preservar a referência em registros antigos;
  - nome, tipo de material e texto são obrigatórios. Marcação mal escrita responde 422, e nome repetido no mesmo tipo de material, entre as ativas, responde 409;
  - cada alteração grava auditoria `CONFIGURACAO` (`MASCARA_CRIADA`, `MASCARA_ALTERADA`, `MASCARA_DESATIVADA`, `MASCARA_REATIVADA`) com os valores anterior e novo.
- **Consulta pela bancada:** `GET /api/ap/macroscopia/mascaras` (exige `macroscopia:registrar`) lista só as ativas.
- **Uso no registro.** Em `MacroscopiaCaso.vue`, o botão “Usar máscara” aparece em cada amostra quando há máscara ativa. O modal lista primeiro as do tipo de material informado, com um campo para cada lacuna e o texto montado. Ao aplicar, o texto é copiado para a descrição; se ela não estiver vazia, o botão vira “Substituir descrição” e há um aviso. O registro guarda `mascaraTextoId` apenas como referência. A conclusão responde 422 se a descrição de uma amostra ou o texto do laudo ainda tiver lacuna `{{…}}`.
- **Tela de administração** `MascarasTexto.vue` (`/configuracoes/mascaras`, item “Máscaras de texto” no menu, condicionado à permissão), com busca, desativadas opcionais e pré-visualização dos campos gerados.

## Capabilities

### New Capabilities

- `macroscopy-text-masks`: cadastro auditado de máscaras com lacunas por tipo de material e sua aplicação editável no registro de macroscopia.

### Modified Capabilities

- `sector-access-control`: nova permissão `mascaras:gerenciar`.
- `macroscopy-record`: o registro aceita a referência opcional à máscara usada em cada amostra.

## Impact

- **Backend:** modelo, migração, router e controller de máscaras, e alteração no catálogo de permissões (área compartilhada).
- **Frontend:** `MascarasTexto.vue`, o seletor com os campos das lacunas no registro e o menu de configurações (área compartilhada).
