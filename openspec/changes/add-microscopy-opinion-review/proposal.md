# Proposal

## Why

O fluxo HP termina hoje na fila da Microscopia: o residente não tem onde registrar o parecer preliminar, o patologista não tem como aprová-lo ou devolvê-lo, e nenhum caso chega a `LAUDO_CONCLUIDO`. Sem isso, o Painel da Coordenação não conta laudos concluídos e a demonstração não fecha o fluxo de ponta a ponta. Este change entrega o backend do parecer, da revisão e da conclusão do caso (CARE-RF005, RF010, RF012, RF015 e RF017), seguindo as decisões D-001 a D-003 e a nova D-008 de `docs/desenvolvimento/microscopia/DECISOES.md`.

## What Changes

- **Permissões:** `microscopia:registrar_parecer`, só para `MEDICO_RESIDENTE`, e `microscopia:revisar_parecer`, só para `PATOLOGISTA_PRECEPTOR`. A coordenação/administrador e os perfis combinados sem o patologista não podem revisar (D-002/D-007).
- **Parecer preliminar (D-001)**, em `registro_diagnostico` tipo `PARECER_PRELIMINAR`:
  - consulta do parecer atual e das versões;
  - rascunho que pode ficar vazio ou incompleto e é recuperado depois;
  - envio, que exige texto preenchido e o caso HP em `EM_MICROSCOPIA` na etapa Microscopia. Ele conclui a ocorrência MICROSCOPIA e abre APROVACAO (`AGUARDANDO_APROVACAO`).
- **Revisão pelo patologista (D-002/D-003):**
  - fila de aprovação, com urgentes primeiro;
  - devolução com motivo obrigatório: reabre a Microscopia e preserva a versão devolvida;
  - no reenvio, uma nova versão substitui a devolvida;
  - aprovação.
- **Conclusão do caso (D-008, provisória):** a aprovação conclui APROVACAO, abre ARQUIVO via `proxima_etapa` e leva o caso a `LAUDO_CONCLUIDO`. O parecer aprovado é o laudo. Não há liberação no AGHU (D-006).
- **Transições validadas no servidor** (409 para estado errado), com proteção contra ação concorrente e sem avanço se a persistência ou a auditoria falharem.
- **Migração** com as colunas `revisado_por`, `revisado_em` e `motivo_devolucao` em `ap_registros_diagnostico`.

Fora deste change: telas (frontend), laudo final e documento para impressão (RF025), complementos diagnósticos (D-004), recebimento na etapa (D-005) e qualquer escrita no AGHU.

## Capabilities

### New Capabilities
- `microscopy-opinion-review`: parecer preliminar do residente (rascunho e envio), revisão do patologista (fila, devolução e aprovação), versões do parecer e conclusão do caso HP.

### Modified Capabilities
- `sector-access-control`: o catálogo ganha as permissões de registrar e de revisar o parecer, cada uma restrita a um único perfil.

## Impact

- **Backend:**
  - `src/auth/authorization.py`, `src/models/ap_registro_diagnostico.py` e `src/dependencies.py`;
  - novos: provider de parecer (interface e SQLite), `src/controllers/parecer_controller.py` e `src/schemas/microscopia.py`;
  - `src/controllers/microscopy_controller.py`, generalizado para a fila de aprovação;
  - `src/routers/microscopy.py`, com seis endpoints novos.
- **Banco:** migração Alembic `c7a9e2f4b815` (três colunas anuláveis).
- **Auditoria:** as ações `PARECER_RASCUNHO_SALVO`, `PARECER_ENVIADO`, `PARECER_DEVOLVIDO` e `LAUDO_CONCLUIDO`, na categoria `NEGOCIO_CLINICO`, com os estados anterior e novo.
- **Painel da Coordenação:** passa a contar os casos aprovados como concluídos, sem mudança no painel.
- **Testes:** `tests/test_microscopy_opinion.py`. **Documentação:** `DECISOES.md` (D-008 e complementos da D-003 e da D-005).
