<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const CHAVE = 'rede-terceirizada-v1'

const busca = ref("IH-0101/26")
const laboratorio = ref("AC Camargo")
const material = ref(["Bloco A3"])
const laminas = ref(4)
const dataEnvio = ref("2026-08-12")
const observacao = ref("")

const anticorpos = ref([
  { nome: "CD99", destino: "No HC" },
  { nome: "Desmina", destino: "No HC" },
  { nome: "MUC4", destino: "Enviar" },
  { nome: "S518-SSX", destino: "Enviar" },
])

function buscar() {
  alert(`Exame encontrado: ${busca.value}`)
}

function registrar() {
  const paraFora = anticorpos.value.filter(a => a.destino === "Enviar").map(a => a.nome)
  if (!paraFora.length) { alert('Selecione pelo menos 1 anticorpo para Enviar.'); return }
  if (!material.value.length) { alert('Selecione pelo menos 1 material.'); return }

  const novo = {
    numero: busca.value.trim() || 'IH-0101/26',
    material: [...material.value, `${laminas.value} lâminas brancas`].join(' + '),
    laboratorio: laboratorio.value,
    enviado: new Date(dataEnvio.value || Date.now()).toLocaleDateString('pt-BR'),
    anticorpos: paraFora.join(", "),
    situacao: "Enviado",
    observacao: observacao.value,
  }

  try {
    const salvo = JSON.parse(localStorage.getItem(CHAVE) || '[]')
    const lista = Array.isArray(salvo) ? salvo : salvo.envios || []
    if (lista.find(e => e.numero === novo.numero)) { alert(`Já existe um envio para ${novo.numero}`); return }
    lista.unshift(novo)
    localStorage.setItem(CHAVE, JSON.stringify(lista))
  } catch {}

  router.push('/rede-terceirizada')
}
</script>

<template>
  <div class="min-h-screen bg-paper-bg p-6">
    <div class="max-w-[1080px] mx-auto space-y-5">
      <div class="bg-white rounded-lg shadow-paper p-5">
        <h2 class="font-bold text-slate-800 mb-3">Exame</h2>
        <div class="flex gap-2">
          <input v-model="busca" class="form-control" placeholder="IH-0101/26" />
          <button @click="buscar" type="button" class="bg-white text-paper-info border border-paper-info hover:bg-sky-50 px-4 py-2 rounded-md shadow-paper font-semibold shrink-0">Buscar</button>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-5 items-start">
        <div class="bg-white rounded-lg shadow-paper p-5">
          <h2 class="font-bold text-slate-800 mb-4">O que vai para fora</h2>
          <table class="w-full text-sm">
            <thead>
              <tr class="text-left text-paper-text border-b border-gray-200">
                <th class="py-2 font-semibold">Anticorpo pedido</th>
                <th class="py-2 font-semibold">Fazer</th>
                <th class="py-2 font-semibold">Ou</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="a in anticorpos" :key="a.nome" class="border-b border-gray-100 last:border-0">
                <td class="py-3 font-semibold text-slate-800">{{ a.nome }}</td>
                <td class="py-3">
                  <label class="flex items-center gap-2 text-paper-text">
                    <input type="radio" v-model="a.destino" value="No HC" class="accent-paper-danger w-4 h-4" /> No HC
                  </label>
                </td>
                <td class="py-3">
                  <label class="flex items-center gap-2 text-paper-text">
                    <input type="radio" v-model="a.destino" value="Enviar" class="accent-paper-danger w-4 h-4" /> Enviar
                  </label>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="bg-white rounded-lg shadow-paper p-5 space-y-5">
          <h2 class="font-bold text-slate-800">Envio</h2>
          <div class="form-group mb-0">
            <label class="form-label">Laboratório de destino</label>
            <select v-model="laboratorio" class="form-control">
              <option>AC Camargo</option>
              <option>Fleury</option>
              <option>Outro</option>
            </select>
          </div>
          <div>
            <label class="form-label">Material enviado</label>
            <div class="flex gap-6 mt-1">
              <label class="flex items-center gap-2 text-sm text-paper-text"><input type="checkbox" value="Bloco A3" v-model="material" class="accent-paper-danger w-4 h-4" /> Bloco A3</label>
              <label class="flex items-center gap-2 text-sm text-paper-text"><input type="checkbox" value="Bloco A4" v-model="material" class="accent-paper-danger w-4 h-4" /> Bloco A4</label>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-4">
            <div class="form-group mb-0">
              <label class="form-label">Lâminas brancas</label>
              <input type="number" v-model="laminas" class="form-control" />
            </div>
            <div class="form-group mb-0">
              <label class="form-label">Data do envio</label>
              <input type="date" v-model="dataEnvio" class="form-control" />
            </div>
          </div>
          <div class="form-group mb-0">
            <label class="form-label">Observação</label>
            <textarea v-model="observacao" rows="3" class="form-control resize-y"></textarea>
          </div>
        </div>
      </div>

      <div class="bg-white rounded-lg shadow-paper p-4 flex flex-col sm:flex-row items-center justify-between gap-3">
        <p class="text-sm text-paper-text">O exame fica <b class="text-slate-800">Aguardando complemento - rede terceirizada</b> até o retorno do laudo.</p>
        <div class="flex gap-2 shrink-0">
          <router-link to="/rede-terceirizada" class="bg-white border border-gray-300 px-4 py-2 rounded-md text-sm font-semibold shadow-sm">Cancelar</router-link>
          <button @click="registrar" class="bg-paper-primary hover:bg-paper-primary-hover text-white px-4 py-2 rounded-md text-sm font-semibold shadow-paper">Registrar envio</button>
        </div>
      </div>
    </div>
  </div>
</template>