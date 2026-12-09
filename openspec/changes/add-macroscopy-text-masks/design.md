## Decisions

1. **Cópia, não vínculo vivo.** O texto aplicado é copiado para o registro. Editar a máscara depois nunca altera registros existentes.
2. **Lacunas no próprio texto.** Evita um editor de formulário separado. A coordenação escreve o texto com as marcações, e o sistema gera os campos.
3. **Auditoria `CONFIGURACAO`.** A criação, a edição e a desativação gravam o texto anterior e o novo.
4. **Seed só com textos do SAP.** As máscaras iniciais só entram quando o SAP fornecer os textos. O sistema não inventa textos clínicos.

5. **Filtro por tipo de material sem catálogo.** O tipo de material é texto livre no registro e na máscara, por isso o modal ordena por correspondência parcial (sem diferenciar maiúsculas), em vez de esconder as demais. Um catálogo de tipos de material depende do SAP.
6. **Consulta da auditoria.** A consulta `/api/ap/auditoria` (Recepção) só lista recursos de caso; as alterações de máscara ficam em `audit_logs` com o recurso `mascara_texto:{id}`. Expor essa consulta fica para a tela de auditoria de configuração.

## Risks / Trade-offs

- **Marcação mal escrita.** Uma lacuna com sintaxe errada vira texto comum. Mitigação: pré-visualização no cadastro, que mostra os campos gerados.

## Open Questions

- Quem cadastra as máscaras: só a coordenação, ou também o patologista (D5)?
- O SAP pode fornecer os textos-padrão mais usados para o seed (biópsia de próstata, de mama, gástrica e peça geral)?
- As máscaras da Microscopia entram neste mesmo cadastro, com `etapa = MICROSCOPIA`, em um change da Dupla C?
