<template>
  <div class="space-y-4">
    <p v-if="carregando" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-gray-500">
      Carregando exame na Microscopia...
    </p>
    <p v-else-if="erro" class="px-4 py-6 bg-white shadow-paper rounded-lg text-center text-red-700">
      {{ erro }}
    </p>

    <template v-else-if="detalhe">
      <CabecalhoExame
        voltar-para="/filas/microscopia"
        voltar-texto="Voltar para a fila da Microscopia"
        :numero-interno="detalhe.numero_interno"
        :resumo-inline="resumoCabecalho"
        :status-pill-texto="statusCabecalhoPill"
        :urgente="detalhe.urgente"
        :externo="detalhe.externo"
        :caminho-externo="detalhe.caminho_externo"
        :etapas="detalhe.etapas"
        :situacao-badge="badgeCabecalho"
        :responsavel-edicao="detalhe.responsavel_edicao"
        :bloqueado-por-outro="detalhe.bloqueado_por_outro"
        header-test-id="cabecalho-microscopia"
        etapas-test-id="etapas-microscopia"
      >
        <template #acoes>
          <button
            v-if="detalhe.bloqueado_por_outro && !encerrado"
            type="button"
            class="px-3 py-1 rounded border border-amber-400 bg-amber-50 text-xs font-bold text-amber-900 hover:bg-amber-100"
            @click="alternarReserva(true)"
          >
            Assumir edição
          </button>
          <button
            v-else-if="detalhe.responsavel_edicao && !encerrado"
            type="button"
            class="px-3 py-1 rounded border border-gray-300 bg-white text-xs font-semibold text-gray-700 hover:bg-gray-50"
            @click="alternarReserva(false)"
          >
            Liberar edição
          </button>
        </template>
      </CabecalhoExame>

      <p
        v-if="detalhe.bloqueado_por_outro"
        class="px-4 py-3 rounded-lg border border-amber-200 bg-amber-50 text-sm text-amber-900"
        data-testid="aviso-bloqueio"
      >
        Este exame está em edição por <strong>{{ detalhe.responsavel_edicao }}</strong>. Você está em modo somente
        leitura (clique em "Assumir edição" se precisar assumir a etapa).
      </p>

      <!-- Estrutura principal em 2 colunas (Tela 8 do protótipo) -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        <!-- Coluna esquerda: Card Laudo (Macroscopia + Microscopia + Diagnóstico + Comentário) -->
        <section
          class="lg:col-span-7 px-5 py-4 bg-white shadow-paper rounded-lg space-y-4"
          data-testid="secao-laudo"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-base font-bold text-gray-900">Laudo</h2>
            <span
              class="px-3 py-1 rounded-full text-xs font-semibold"
              :class="laudoAprovado ? 'bg-green-100 text-green-800' : 'bg-blue-50 text-blue-700'"
            >
              {{ rotuloSituacaoLaudo(detalhe.laudo?.situacao || formLaudo.situacao) }}
            </span>
          </div>

          <!-- MACROSCOPIA (conferência somente leitura + ações sutis de retificação) -->
          <div class="space-y-1.5" data-testid="macroscopia-conferencia">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h3 class="text-[11px] font-bold uppercase tracking-wider text-gray-500">MACROSCOPIA</h3>
              <div v-if="!somenteLeitura" class="flex flex-wrap items-center gap-2 text-xs">
                <button
                  v-if="podeAprovar"
                  type="button"
                  class="font-semibold text-paper-primary hover:underline"
                  @click="abrirCorrecaoMacro"
                >
                  Corrigir
                </button>
                <button
                  v-if="detalhe.tipo === 'HP'"
                  type="button"
                  class="font-semibold text-amber-700 hover:underline"
                  @click="abrirRetorno('RETORNO_CORRECAO')"
                >
                  Devolver à Macro
                </button>
                <button
                  type="button"
                  class="font-semibold text-red-700 hover:underline"
                  @click="abrirRetorno('RETORNO_ERRO')"
                >
                  Erro Recepção
                </button>
              </div>
            </div>
            <p class="text-sm text-gray-700 whitespace-pre-line leading-relaxed">
              {{ detalhe.macroscopia.descricao_macroscopica || resumoAmostrasTexto || 'Sem descrição macroscópica registrada.' }}
            </p>
            <div v-if="detalhe.macroscopia.retificacoes.length" class="space-y-0.5 text-xs text-gray-500">
              <p v-for="ret in detalhe.macroscopia.retificacoes" :key="ret.id">
                Retificado em {{ formatarMomento(ret.registrado_em) }} por {{ ret.registrado_por }}: "{{ ret.justificativa }}"
              </p>
            </div>
          </div>

          <!-- MICROSCOPIA -->
          <div class="space-y-1">
            <label for="microscopiaTexto" class="block text-[11px] font-bold uppercase tracking-wider text-gray-500">
              MICROSCOPIA
            </label>
            <textarea
              id="microscopiaTexto"
              v-model="formLaudo.microscopia_texto"
              rows="4"
              class="form-control text-sm"
              placeholder="Descreva os achados microscópicos..."
              :disabled="laudoSomenteLeitura"
            />
          </div>

          <!-- DIAGNÓSTICO -->
          <div class="space-y-1">
            <label for="textoLaudo" class="block text-[11px] font-bold uppercase tracking-wider text-gray-500">
              DIAGNÓSTICO
            </label>
            <textarea
              id="textoLaudo"
              v-model="formLaudo.texto"
              rows="4"
              class="form-control text-sm"
              placeholder="Conclusão diagnóstica..."
              :disabled="laudoSomenteLeitura"
              data-testid="texto-laudo"
            />
          </div>

          <!-- Regra "idem amostra 1" para múltiplos frascos (RF014) -->
          <div
            v-if="detalhe.amostras.length > 1 && formLaudo.texto.trim()"
            class="p-3 rounded border border-cyan-200 bg-cyan-50/60 text-xs space-y-1"
            data-testid="previa-idem"
          >
            <p class="font-bold text-paper-primary-hover">
              {{ detalhe.amostras.length }} amostras — prévia com “idem amostra 1”:
            </p>
            <pre class="whitespace-pre-wrap font-sans text-gray-800">{{ textoComIdem }}</pre>
          </div>

          <!-- Comentário ao residente (opcional) -->
          <div class="space-y-1">
            <label for="comentarioResidente" class="block text-xs font-semibold text-gray-700">
              Comentário ao residente (opcional)
            </label>
            <input
              id="comentarioResidente"
              v-model="formLaudo.comentario_residente"
              type="text"
              maxlength="2000"
              class="form-control text-sm"
              placeholder="Orientações de revisão ou ajustes..."
              :disabled="laudoSomenteLeitura"
            />
          </div>

          <!-- Metadados do laudo + cópia / AGHU -->
          <details class="pt-2 border-t border-gray-100 text-xs text-gray-600">
            <summary class="cursor-pointer font-semibold text-gray-700 select-none">
              Opções do laudo (tipo, desfecho, equipe) e registro no AGHU
            </summary>
            <div class="mt-3 space-y-3">
              <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                <div class="form-group !mb-0">
                  <label for="tipoLaudo" class="form-label">Tipo</label>
                  <select id="tipoLaudo" v-model="formLaudo.tipo" class="form-control text-xs" :disabled="laudoSomenteLeitura">
                    <option value="DEFINITIVO">Definitivo</option>
                    <option value="PROVISORIO">Provisório</option>
                    <option value="ADENDO">Adendo</option>
                  </select>
                </div>
                <div class="form-group !mb-0">
                  <label for="desfechoLaudo" class="form-label">Desfecho</label>
                  <select id="desfechoLaudo" v-model="formLaudo.desfecho" class="form-control text-xs" :disabled="laudoSomenteLeitura">
                    <option value="DIAGNOSTICO">Diagnóstico fechado</option>
                    <option value="AMOSTRA_INSUFICIENTE">Amostra insuficiente</option>
                  </select>
                </div>
                <div class="form-group !mb-0">
                  <label for="situacaoLaudo" class="form-label">Estágio</label>
                  <select id="situacaoLaudo" v-model="formLaudo.situacao" class="form-control text-xs" :disabled="laudoSomenteLeitura">
                    <option value="EM_ELABORACAO">Em elaboração</option>
                    <option value="PRE_LAUDO">Pré-laudo</option>
                    <option value="EM_DISCUSSAO">Em discussão</option>
                  </select>
                </div>
                <div class="form-group !mb-0">
                  <label for="residenteLaudo" class="form-label">Residente</label>
                  <input
                    id="residenteLaudo"
                    v-model="formLaudo.residente"
                    list="lista-residentes-micro"
                    type="text"
                    class="form-control text-xs"
                    placeholder="Login do residente"
                    :disabled="laudoSomenteLeitura"
                  />
                  <datalist id="lista-residentes-micro">
                    <option v-for="p in residentes" :key="p.login" :value="p.login">{{ p.nome }}</option>
                  </datalist>
                </div>
                <div class="form-group !mb-0">
                  <label for="patologistaLaudo" class="form-label">
                    {{ detalhe.tipo === 'CCV' ? 'Citopatologista' : 'Patologista' }}
                  </label>
                  <input
                    id="patologistaLaudo"
                    v-model="formLaudo.patologista"
                    list="lista-patologistas-micro"
                    type="text"
                    class="form-control text-xs"
                    placeholder="Login do patologista"
                    :disabled="laudoSomenteLeitura"
                  />
                  <datalist id="lista-patologistas-micro">
                    <option v-for="p in patologistas" :key="p.login" :value="p.login">{{ p.nome }}</option>
                  </datalist>
                </div>
              </div>

              <div class="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  class="px-3 py-1.5 rounded border border-paper-primary bg-white text-xs font-bold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50"
                  :disabled="!formLaudo.texto.trim()"
                  data-testid="copiar-laudo-micro"
                  @click="copiarLaudo"
                >
                  Copiar laudo
                </button>
                <button
                  type="button"
                  class="px-3 py-1.5 rounded border border-gray-300 bg-white text-xs font-bold text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                  :disabled="!formLaudo.texto.trim()"
                  data-testid="exportar-pdf-micro"
                  @click="exportarPdf"
                >
                  Exportar PDF
                </button>
                <label class="inline-flex items-center gap-2 text-xs font-bold text-gray-800">
                  <input
                    type="checkbox"
                    class="h-4 w-4 accent-paper-primary"
                    :checked="Boolean(detalhe.laudo?.laudo_copiado_aghu)"
                    :disabled="somenteLeitura || !detalhe.laudo?.texto"
                    data-testid="laudo-aghu-micro"
                    @change="alternarAghu(($event.target as HTMLInputElement).checked)"
                  />
                  Laudo registrado no AGHU
                </label>
                <span v-if="copiado" class="text-xs font-bold text-green-700">Laudo copiado!</span>
              </div>
              <p v-if="detalhe.laudo?.laudo_copiado_aghu" class="text-xs text-gray-600">
                Marcado por {{ detalhe.laudo.laudo_copiado_por }} em {{ formatarMomento(detalhe.laudo.laudo_copiado_em) }}.
              </p>
              <p v-if="detalhe.tipo === 'CCV' && detalhe.laudo?.digitado_em" class="text-xs text-gray-600">
                Data de digitação (CCV): <strong>{{ formatarMomento(detalhe.laudo.digitado_em) }}</strong>
              </p>
            </div>
          </details>
        </section>

        <!-- Coluna direita: Solicitar complemento + Lâminas -->
        <div class="lg:col-span-5 space-y-4">
          <!-- Card: Solicitar complemento -->
          <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-3" data-testid="secao-complementos">
            <h2 class="text-base font-bold text-gray-900">Solicitar complemento</h2>

            <form v-if="!somenteLeitura" class="space-y-3" @submit.prevent="solicitarComplemento">
              <div class="form-group !mb-0">
                <label class="form-label">Tipo</label>
                <select v-model="novoComp.tipo" class="form-control text-sm">
                  <option value="IHQ">IHQ</option>
                  <option value="NOVO_RECORTE">Novo recorte</option>
                  <option value="COLORACAO_ESPECIAL">Coloração especial</option>
                  <option v-if="detalhe.tipo === 'HP'" value="REVISAO_PECA">Revisão da peça</option>
                  <option value="REDE_TERCEIRIZADA">Rede terceirizada</option>
                </select>
              </div>

              <div
                v-if="novoComp.tipo === 'NOVO_RECORTE' || novoComp.tipo === 'COLORACAO_ESPECIAL'"
                class="form-group !mb-0"
              >
                <label class="form-label">Bloco / Cassete</label>
                <select v-model="novoComp.cassete_id" class="form-control text-sm">
                  <option :value="null">Selecione o bloco</option>
                  <option v-for="c in detalhe.cassetes" :key="c.id" :value="c.id">
                    Bloco {{ c.codigo }} · {{ c.topografia }}
                  </option>
                </select>
              </div>

              <div v-if="novoComp.tipo === 'COLORACAO_ESPECIAL'" class="form-group !mb-0">
                <label class="form-label">Coloração especial</label>
                <select v-model="novoComp.coloracao_id" class="form-control text-sm">
                  <option :value="null">Selecione</option>
                  <option v-for="cor in detalhe.coloracoes_especiais" :key="cor.id" :value="cor.id">
                    {{ cor.sigla }} · {{ cor.nome }}
                  </option>
                </select>
              </div>

              <div v-if="novoComp.tipo === 'REDE_TERCEIRIZADA'" class="form-group !mb-0">
                <label class="form-label">Instituição externa</label>
                <input
                  v-model="novoComp.instituicao_externa"
                  type="text"
                  class="form-control text-sm"
                  placeholder="Ex.: A.C. Camargo"
                />
              </div>

              <div class="form-group !mb-0">
                <label class="form-label">Painel / detalhe</label>
                <input
                  v-model="novoComp.descricao"
                  type="text"
                  class="form-control text-sm"
                  placeholder="Ex.: TTF-1, Napsina A, PD-L1"
                />
              </div>

              <button
                type="submit"
                class="w-full px-4 py-2 rounded border border-paper-primary bg-white text-sm font-bold text-paper-primary-hover hover:bg-cyan-50 disabled:opacity-50"
                :disabled="ocupado === 'complemento'"
              >
                {{ ocupado === 'complemento' ? 'Enviando...' : 'Enviar pedido' }}
              </button>
            </form>

            <!-- Pedidos já registrados -->
            <div v-if="detalhe.complementos.length" class="pt-3 border-t border-gray-100 space-y-2">
              <div
                v-for="comp in detalhe.complementos"
                :key="comp.id"
                class="p-2.5 rounded border border-gray-200 bg-gray-50 text-xs space-y-1.5"
              >
                <div class="flex items-center justify-between gap-2">
                  <span class="font-bold text-gray-900">
                    {{ rotuloComplemento(comp.tipo) }}
                    <template v-if="comp.exame_gerado_numero"> · {{ comp.exame_gerado_numero }}</template>
                  </span>
                  <span
                    class="px-2 py-0.5 rounded-full text-[11px] font-bold"
                    :class="
                      comp.situacao === 'CONCLUIDO'
                        ? 'bg-green-100 text-green-800'
                        : comp.situacao === 'CANCELADO'
                          ? 'bg-gray-100 text-gray-600'
                          : 'bg-amber-100 text-amber-900'
                    "
                  >
                    {{ comp.situacao }}
                  </span>
                </div>
                <p v-if="comp.descricao || comp.coloracao_sigla || comp.cassete_codigo" class="text-gray-600">
                  {{ [comp.cassete_codigo ? `Bloco ${comp.cassete_codigo}` : '', comp.coloracao_sigla, comp.descricao].filter(Boolean).join(' · ') }}
                </p>
                <div class="flex flex-wrap items-center gap-2">
                  <button
                    v-if="comp.arquivo_pdf_nome"
                    type="button"
                    class="font-bold text-paper-primary hover:underline"
                    @click="microscopiaService.baixarPdfRede(comp.id, comp.arquivo_pdf_nome)"
                  >
                    Baixar PDF ({{ comp.arquivo_pdf_nome }})
                  </button>
                  <template v-if="comp.situacao === 'ABERTO' && !somenteLeitura">
                    <button
                      v-if="comp.tipo === 'REDE_TERCEIRIZADA'"
                      type="button"
                      class="px-2 py-1 rounded bg-paper-primary text-white font-bold hover:bg-paper-primary-hover"
                      @click="abrirModalRede(comp.id)"
                    >
                      Inserir PDF / Retorno
                    </button>
                    <button
                      v-else
                      type="button"
                      class="px-2 py-1 rounded bg-emerald-600 text-white font-bold hover:bg-emerald-700"
                      @click="concluirComplemento(comp)"
                    >
                      Concluir
                    </button>
                    <button
                      type="button"
                      class="px-2 py-1 rounded border border-gray-300 text-gray-700 hover:bg-white"
                      @click="cancelarComplemento(comp.id)"
                    >
                      Cancelar
                    </button>
                  </template>
                </div>
              </div>
            </div>
          </section>

          <!-- Card: Lâminas -->
          <section class="px-5 py-4 bg-white shadow-paper rounded-lg space-y-2.5" data-testid="amostras-laminas">
            <div class="flex items-center justify-between">
              <h2 class="text-base font-bold text-gray-900">Lâminas</h2>
              <span class="text-xs text-gray-500">
                {{ detalhe.cassetes.length }} bloco(s) · {{ detalhe.laminas.length }} lâmina(s)
              </span>
            </div>

            <ul v-if="detalhe.laminas.length" class="space-y-1.5 text-sm text-gray-700">
              <li v-for="l in detalhe.laminas" :key="l.id">
                • {{ l.codigo }} · {{ l.coloracao }} · {{ l.situacao || 'recebida' }}
              </li>
            </ul>
            <ul v-else class="space-y-1 text-sm text-gray-600">
              <li v-for="c in detalhe.cassetes" :key="c.id">
                • Bloco {{ c.codigo }} ({{ c.fragmentos }})
              </li>
              <li v-if="!detalhe.cassetes.length" class="text-xs text-gray-500">
                Sem lâminas ou blocos cadastrados.
              </li>
            </ul>

            <!-- IHQs vinculadas -->
            <div
              v-if="detalhe.ihqs_vinculados.length"
              class="pt-2 border-t border-gray-100 space-y-1.5"
              data-testid="ihqs-vinculados"
            >
              <p class="text-xs font-bold uppercase tracking-wider text-gray-500">IHQs vinculadas</p>
              <div
                v-for="ihq in detalhe.ihqs_vinculados"
                :key="ihq.exame_id"
                class="flex items-center justify-between gap-2 text-xs"
              >
                <span class="font-semibold text-gray-800">
                  {{ ihq.numero_interno }} · {{ ihq.laudo_situacao ?? ihq.etapa_atual }}
                </span>
                <router-link
                  :to="`/filas/microscopia/ihq/${ihq.exame_id}`"
                  class="font-bold text-paper-primary hover:underline"
                >
                  Abrir IHQ
                </router-link>
              </div>
            </div>

            <!-- Dados AGHU recolhidos para manter a tela limpa -->
            <details class="pt-2 border-t border-gray-100 text-xs text-gray-600" data-testid="dados-aghu-microscopia">
              <summary class="cursor-pointer font-semibold text-gray-700 select-none">
                Dados clínicos do AGHU
              </summary>
              <p v-if="detalhe.aviso_aghu" class="mt-1 font-medium text-orange-800">{{ detalhe.aviso_aghu }}</p>
              <dl class="mt-2 grid grid-cols-2 gap-2">
                <div><dt class="text-gray-500">Solicitação</dt><dd class="font-semibold">{{ detalhe.codigo_solicitacao }}</dd></div>
                <div><dt class="text-gray-500">Prontuário</dt><dd class="font-semibold">{{ detalhe.aghu?.prontuario ?? detalhe.prontuario ?? '—' }}</dd></div>
                <div><dt class="text-gray-500">Clínica</dt><dd class="font-semibold">{{ detalhe.especialidade || '—' }}</dd></div>
                <div><dt class="text-gray-500">Origem</dt><dd class="font-semibold">{{ detalhe.origem }}</dd></div>
              </dl>
              <p v-if="detalhe.aghu?.informacoes_clinica" class="mt-2 whitespace-pre-line text-gray-700">
                {{ detalhe.aghu.informacoes_clinica }}
              </p>
            </details>
          </section>
        </div>
      </div>

      <!-- Barra inferior fixa (Tela 8) -->
      <div
        v-if="!encerrado"
        class="sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 px-5 py-3 bg-white shadow-paper border border-gray-200 rounded-lg"
      >
        <div class="flex flex-wrap items-center gap-2">
          <button
            v-if="!laudoAprovado && !somenteLeitura"
            type="button"
            class="px-4 py-2 rounded border border-gray-300 bg-white text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            :disabled="ocupado !== null"
            @click="devolverAoResidente"
          >
            Devolver ao residente
          </button>
          <button
            v-if="!laudoSomenteLeitura"
            type="button"
            class="px-4 py-2 rounded border border-gray-300 bg-white text-sm font-semibold text-gray-700 hover:bg-gray-50 disabled:opacity-50"
            :disabled="ocupado !== null"
            data-testid="salvar-laudo"
            @click="salvarLaudo"
          >
            {{ ocupado === 'salvar' ? 'Salvando...' : 'Salvar' }}
          </button>
          <span class="text-xs text-gray-500" data-testid="pendencia-microscopia">
            <template v-if="laudoAprovado">Laudo aprovado. Pronto para enviar ao Arquivo.</template>
            <template v-else-if="!podeAprovar">Apenas médico patologista pode aprovar.</template>
          </span>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <Button
            v-if="!laudoAprovado"
            variant="primary"
            :disabled="somenteLeitura || !podeAprovar || !formLaudo.texto.trim()"
            :loading="ocupado === 'aprovar'"
            data-testid="aprovar-laudo"
            @click="aprovarLaudo"
          >
            Aprovar laudo
          </Button>
          <Button
            v-else
            variant="primary"
            :disabled="detalhe.bloqueado_por_outro"
            :loading="ocupado === 'concluir'"
            data-testid="concluir-microscopia"
            @click="concluir"
          >
            Concluir e enviar ao Arquivo
          </Button>
        </div>
      </div>

      <!-- Modal: Correção da Macroscopia -->
      <Modal :show="modalCorrecao" @close="modalCorrecao = false">
        <template #header>Corrigir descrição macroscópica</template>
        <div class="space-y-3">
          <div class="form-group">
            <label class="form-label">Descrição macroscópica</label>
            <textarea v-model="correcaoForm.descricao" rows="5" class="form-control" />
          </div>
          <div class="form-group">
            <label class="form-label">Justificativa da retificação (obrigatória)</label>
            <input v-model="correcaoForm.justificativa" type="text" class="form-control" />
          </div>
          <div class="flex justify-end gap-2">
            <Button variant="secondary" @click="modalCorrecao = false">Cancelar</Button>
            <Button variant="primary" :loading="ocupado === 'macro'" @click="confirmarCorrecaoMacro">
              Salvar retificação
            </Button>
          </div>
        </div>
      </Modal>

      <!-- Modal: Retorno para Macroscopia ou Recepção -->
      <Modal :show="modalRetorno" @close="modalRetorno = false">
        <template #header>
          {{ retornoForm.tipo === 'RETORNO_CORRECAO' ? 'Devolver para correção na Macroscopia' : 'Retorno por erro à Recepção (bloqueio)' }}
        </template>
        <div class="space-y-3">
          <div class="form-group">
            <label class="form-label">Motivo (obrigatório)</label>
            <textarea v-model="retornoForm.motivo" rows="3" class="form-control" />
          </div>
          <div class="flex justify-end gap-2">
            <Button variant="secondary" @click="modalRetorno = false">Cancelar</Button>
            <Button variant="danger" :loading="ocupado === 'retorno'" @click="confirmarRetorno">
              Confirmar retorno
            </Button>
          </div>
        </div>
      </Modal>

      <!-- Modal: Retorno da Rede Terceirizada (RF017) -->
      <Modal :show="modalRede" @close="modalRede = false">
        <template #header>Registrar laudo externo (Rede terceirizada)</template>
        <div class="space-y-3">
          <div class="form-group">
            <label class="form-label">Data do laudo externo</label>
            <input v-model="redeForm.data" type="date" class="form-control" />
          </div>
          <label class="flex items-center gap-2 text-sm text-gray-800">
            <input v-model="redeForm.devolvido" type="checkbox" class="accent-paper-primary" />
            Material devolvido (blocos/lâminas)
          </label>
          <div class="form-group">
            <label class="form-label">Arquivo PDF do laudo externo</label>
            <input
              type="file"
              accept=".pdf,application/pdf"
              class="form-control"
              @change="redeForm.arquivo = ($event.target as HTMLInputElement).files?.[0] ?? null"
            />
          </div>
          <div class="flex justify-end gap-2">
            <Button variant="secondary" @click="modalRede = false">Cancelar</Button>
            <Button variant="primary" :loading="ocupado === 'rede'" @click="confirmarRetornoRede">
              Salvar retorno e PDF
            </Button>
          </div>
        </div>
      </Modal>

      <LaudoImpresso
        :ativo="imprimindoPdf"
        :titulo-laudo="`Laudo Anatomopatológico (${detalhe.tipo})`"
        :numero-interno="detalhe.numero_interno"
        :codigo-solicitacao="detalhe.codigo_solicitacao"
        :nome-paciente="detalhe.aghu?.nome_paciente"
        :prontuario="detalhe.aghu?.prontuario ?? detalhe.prontuario"
        :origem-clinica="[detalhe.origem, detalhe.especialidade].filter(Boolean).join(' · ')"
        :tipo-exame="detalhe.procedimento || detalhe.tipo"
        :amostras="
          detalhe.amostras.map((a) => ({
            numero: a.numero_amostra,
            descricao: a.descricao || a.nome_exame,
          }))
        "
        :texto-laudo="textoComIdem"
        :patologista="formLaudo.patologista"
        :residente="formLaudo.residente"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useToast } from 'vue-toastification';
import Button from '../components/Button.vue';
import CabecalhoExame from '../components/CabecalhoExame.vue';
import LaudoImpresso from '../components/LaudoImpresso.vue';
import Modal from '../components/Modal.vue';
import {
  microscopiaService,
  type ComplementoDto,
  type MicroscopiaDetalhe,
  type Profissional,
} from '../services/microscopiaService';
import { useAuthStore } from '../stores/auth';
import { copiarParaAreaDeTransferencia } from '../stores/congelacao';
import { formatarMomento, mensagemDeErro } from '../stores/recebimento';

const route = useRoute();
const router = useRouter();
const toast = useToast();
const authStore = useAuthStore();

const exameId = Number(route.params.id);
const detalhe = ref<MicroscopiaDetalhe | null>(null);
const carregando = ref(true);
const erro = ref<string | null>(null);
const ocupado = ref<string | null>(null);
const copiado = ref(false);
const imprimindoPdf = ref(false);
const profissionais = ref<Profissional[]>([]);

const formLaudo = reactive({
  tipo: 'DEFINITIVO',
  desfecho: 'DIAGNOSTICO',
  situacao: 'PRE_LAUDO',
  residente: '',
  patologista: '',
  microscopia_texto: '',
  texto: '',
  comentario_residente: '',
});

const novoComp = reactive({
  tipo: 'IHQ',
  cassete_id: null as number | null,
  coloracao_id: null as number | null,
  instituicao_externa: 'A.C. Camargo',
  descricao: '',
});

const modalCorrecao = ref(false);
const correcaoForm = reactive({ descricao: '', justificativa: '' });

const modalRetorno = ref(false);
const retornoForm = reactive({
  tipo: 'RETORNO_CORRECAO' as 'RETORNO_CORRECAO' | 'RETORNO_ERRO',
  motivo: '',
});

const modalRede = ref(false);
const redeForm = reactive({
  pedidoId: 0,
  data: '',
  devolvido: false,
  arquivo: null as File | null,
});

const residentes = computed(() => profissionais.value.filter((p) => p.perfil === 'RESIDENTE'));
const patologistas = computed(() => profissionais.value.filter((p) => p.perfil === 'PATOLOGISTA'));

const podeAprovar = computed(() => {
  if (authStore.isAdmin || authStore.isPatologista) return true;
  return authStore.user?.perfis?.some((p) => p === 'Admin' || p === 'Medico Patologista') ?? false;
});

const encerrado = computed(() => detalhe.value?.etapa_exame === 'ARQUIVO');
const laudoAprovado = computed(() => detalhe.value?.laudo?.situacao === 'APROVADO');
const somenteLeitura = computed(() => encerrado.value || Boolean(detalhe.value?.bloqueado_por_outro));
const laudoSomenteLeitura = computed(() => somenteLeitura.value || laudoAprovado.value);

const resumoCabecalho = computed(() => {
  const d = detalhe.value;
  if (!d) return '';
  return [
    d.aghu?.nome_paciente || (d.prontuario ? `Pront. ${d.prontuario}` : ''),
    d.procedimento || d.amostras?.[0]?.nome_exame || d.tipo,
  ]
    .filter(Boolean)
    .join(' · ');
});

const statusCabecalhoPill = computed(() => {
  const d = detalhe.value;
  if (!d) return '';
  if (d.bloqueado_por_outro && d.responsavel_edicao) {
    return `Em edição por ${d.responsavel_edicao}`;
  }
  if (d.laudo?.situacao === 'PRE_LAUDO' && d.laudo.residente) {
    return `Laudo preliminar de ${d.laudo.residente} · revisão sua`;
  }
  if (d.responsavel_edicao === authStore.user?.username) {
    return 'Você é o responsável';
  }
  return '';
});

const resumoAmostrasTexto = computed(() =>
  (detalhe.value?.amostras ?? [])
    .map((a) => `Amostra ${a.numero_amostra}: ${a.descricao || a.nome_exame}.`)
    .join(' '),
);

const badgeCabecalho = computed(() => {
  if (!detalhe.value) return null;
  if (encerrado.value) return { texto: 'Arquivado', cor: 'green' as const };
  if (detalhe.value.complementos.some((c) => c.situacao === 'ABERTO')) {
    return { texto: 'Aguardando complemento', cor: 'amber' as const };
  }
  if (laudoAprovado.value) return { texto: 'Laudo aprovado', cor: 'green' as const };
  return null;
});

const textoComIdem = computed(() => {
  const base = formLaudo.texto.trim();
  const amostras = detalhe.value?.amostras ?? [];
  if (!base || amostras.length <= 1 || base.toLowerCase().includes('idem amostra 1')) return base;
  const desc1 = amostras[0].descricao || amostras[0].nome_exame || amostras[0].sigla_exame;
  const linhas = [`Amostra 1 (${desc1}):`, base];
  for (const a of amostras.slice(1)) {
    const desc = a.descricao || a.nome_exame || a.sigla_exame;
    linhas.push(`\nAmostra ${a.numero_amostra} (${desc}):\nIdem amostra 1.`);
  }
  return linhas.join('\n');
});

function rotuloSituacaoLaudo(situacao: string) {
  const mapa: Record<string, string> = {
    EM_ELABORACAO: 'Em elaboração',
    PRE_LAUDO: 'Preliminar · aguardando aprovação',
    EM_DISCUSSAO: 'Em discussão · devolvido ao residente',
    APROVADO: 'Aprovado',
  };
  return mapa[situacao] ?? situacao;
}

function rotuloComplemento(tipo: string) {
  const mapa: Record<string, string> = {
    NOVO_RECORTE: 'Novo recorte',
    COLORACAO_ESPECIAL: 'Coloração especial',
    REVISAO_PECA: 'Revisão da peça',
    IHQ: 'Imuno-histoquímica (IHQ)',
    REDE_TERCEIRIZADA: 'Rede terceirizada',
  };
  return mapa[tipo] ?? tipo;
}

function preencherLaudo(dados: MicroscopiaDetalhe) {
  const l = dados.laudo;
  if (l) {
    formLaudo.tipo = l.tipo;
    formLaudo.desfecho = l.desfecho ?? 'DIAGNOSTICO';
    formLaudo.situacao = l.situacao === 'APROVADO' ? 'PRE_LAUDO' : l.situacao;
    formLaudo.residente = l.residente ?? '';
    formLaudo.patologista = l.patologista ?? '';
    formLaudo.microscopia_texto = l.microscopia_texto ?? '';
    formLaudo.texto = l.texto ?? '';
    formLaudo.comentario_residente = l.comentario_residente ?? '';
  } else {
    formLaudo.residente = podeAprovar.value ? '' : (authStore.user?.username ?? '');
    formLaudo.patologista = podeAprovar.value ? (authStore.user?.username ?? '') : '';
    formLaudo.microscopia_texto = '';
    formLaudo.texto = '';
    formLaudo.comentario_residente = '';
  }
}

async function carregar() {
  carregando.value = true;
  erro.value = null;
  try {
    const [dados, listaProf] = await Promise.all([
      microscopiaService.obterDetalhe(exameId),
      microscopiaService.listarProfissionais(['RESIDENTE', 'PATOLOGISTA']).catch(() => []),
    ]);
    detalhe.value = dados;
    profissionais.value = listaProf;
    preencherLaudo(dados);
  } catch (falha) {
    erro.value = mensagemDeErro(falha, 'Não foi possível carregar o exame.');
  } finally {
    carregando.value = false;
  }
}

async function alternarReserva(assumir: boolean) {
  try {
    await microscopiaService.alterarReservaEdicao(exameId, assumir);
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível alterar a reserva de edição.'));
  }
}

async function salvarLaudo(): Promise<boolean> {
  ocupado.value = 'salvar';
  try {
    const laudo = await microscopiaService.salvarLaudo(exameId, {
      tipo: formLaudo.tipo,
      situacao: formLaudo.situacao,
      desfecho: formLaudo.desfecho,
      microscopia_texto: formLaudo.microscopia_texto.trim() || null,
      texto: formLaudo.texto.trim() || null,
      comentario_residente: formLaudo.comentario_residente.trim() || null,
      residente: formLaudo.residente.trim() || null,
      patologista: formLaudo.patologista.trim() || null,
    });
    if (detalhe.value) detalhe.value.laudo = laudo;
    toast.success('Laudo salvo.');
    return true;
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível salvar o laudo.'));
    return false;
  } finally {
    ocupado.value = null;
  }
}

async function devolverAoResidente() {
  formLaudo.situacao = 'EM_DISCUSSAO';
  const ok = await salvarLaudo();
  if (ok) {
    toast.info('Pré-laudo marcado para discussão e devolvido ao residente.');
  }
}

async function aprovarLaudo() {
  if (!(await salvarLaudo())) return;
  ocupado.value = 'aprovar';
  try {
    await microscopiaService.aprovarLaudo(exameId);
    toast.success('Laudo aprovado pelo patologista.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível aprovar o laudo.'));
  } finally {
    ocupado.value = null;
  }
}

async function copiarLaudo() {
  try {
    await copiarParaAreaDeTransferencia(textoComIdem.value);
    copiado.value = true;
    setTimeout(() => (copiado.value = false), 4000);
  } catch {
    toast.error('Não foi possível copiar o texto.');
  }
}

async function exportarPdf() {
  imprimindoPdf.value = true;
  await nextTick();
  window.print();
  imprimindoPdf.value = false;
}

async function alternarAghu(registrado: boolean) {
  try {
    const laudo = await microscopiaService.marcarLaudoAghu(exameId, registrado);
    if (detalhe.value) detalhe.value.laudo = laudo;
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível marcar o registro no AGHU.'));
  }
}

async function concluir() {
  ocupado.value = 'concluir';
  try {
    await microscopiaService.concluirExame(exameId);
    toast.success(`Exame ${detalhe.value?.numero_interno} concluído e encaminhado ao Arquivo.`);
    router.push('/filas/microscopia');
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível concluir o exame.'));
  } finally {
    ocupado.value = null;
  }
}

function abrirCorrecaoMacro() {
  correcaoForm.descricao = detalhe.value?.macroscopia.descricao_macroscopica ?? '';
  correcaoForm.justificativa = '';
  modalCorrecao.value = true;
}

async function confirmarCorrecaoMacro() {
  if (!correcaoForm.descricao.trim() || !correcaoForm.justificativa.trim()) {
    toast.warning('Informe a nova descrição e a justificativa.');
    return;
  }
  ocupado.value = 'macro';
  try {
    await microscopiaService.corrigirMacroscopia(
      exameId,
      correcaoForm.descricao,
      correcaoForm.justificativa,
    );
    modalCorrecao.value = false;
    toast.success('Macroscopia retificada.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível retificar a macroscopia.'));
  } finally {
    ocupado.value = null;
  }
}

function abrirRetorno(tipo: 'RETORNO_CORRECAO' | 'RETORNO_ERRO') {
  retornoForm.tipo = tipo;
  retornoForm.motivo = '';
  modalRetorno.value = true;
}

async function confirmarRetorno() {
  if (!retornoForm.motivo.trim()) {
    toast.warning('Informe o motivo do retorno.');
    return;
  }
  ocupado.value = 'retorno';
  try {
    await microscopiaService.retornarSetor(exameId, retornoForm.tipo, retornoForm.motivo);
    modalRetorno.value = false;
    toast.success('Retorno registrado.');
    router.push('/filas/microscopia');
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível registrar o retorno.'));
  } finally {
    ocupado.value = null;
  }
}

async function solicitarComplemento() {
  ocupado.value = 'complemento';
  try {
    await microscopiaService.solicitarComplemento(exameId, {
      tipo: novoComp.tipo,
      cassete_id: novoComp.cassete_id,
      coloracao_id: novoComp.coloracao_id,
      instituicao_externa: novoComp.instituicao_externa,
      descricao: novoComp.descricao,
    });
    novoComp.descricao = '';
    toast.success('Complemento solicitado.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível solicitar complemento.'));
  } finally {
    ocupado.value = null;
  }
}

async function concluirComplemento(comp: ComplementoDto) {
  let qtde: number | null = null;
  if (comp.tipo === 'NOVO_RECORTE' || comp.tipo === 'COLORACAO_ESPECIAL') {
    const resp = window.prompt('Quantidade de lâminas novas geradas:', '1');
    if (resp === null) return;
    qtde = Number(resp);
    if (!Number.isInteger(qtde) || qtde < 0) {
      toast.warning('Informe um número inteiro válido.');
      return;
    }
  }
  try {
    await microscopiaService.concluirComplemento(comp.id, qtde);
    toast.success('Complemento concluído.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Erro ao concluir complemento.'));
  }
}

async function cancelarComplemento(pedidoId: number) {
  try {
    await microscopiaService.cancelarComplemento(pedidoId);
    toast.success('Complemento cancelado.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Erro ao cancelar complemento.'));
  }
}

function abrirModalRede(pedidoId: number) {
  redeForm.pedidoId = pedidoId;
  redeForm.data = new Date().toISOString().slice(0, 10);
  redeForm.devolvido = false;
  redeForm.arquivo = null;
  modalRede.value = true;
}

async function confirmarRetornoRede() {
  if (!redeForm.data) {
    toast.warning('Informe a data do laudo externo.');
    return;
  }
  ocupado.value = 'rede';
  try {
    await microscopiaService.registrarRetornoRede(
      redeForm.pedidoId,
      redeForm.data,
      redeForm.devolvido,
      redeForm.arquivo,
    );
    modalRede.value = false;
    toast.success('Laudo externo registrado.');
    await carregar();
  } catch (falha) {
    toast.error(mensagemDeErro(falha, 'Não foi possível registrar o retorno da rede terceirizada.'));
  } finally {
    ocupado.value = null;
  }
}

onMounted(carregar);
</script>
