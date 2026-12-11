<script setup>
import { ref, onMounted } from 'vue'

const CHAVE = 'rede-terceirizada-v1'
const MOCK = [
  { numero: "IH-0091/26", material: "Bloco A3", laboratorio: "AC Camargo", enviado: "02/12/2026", anticorpos: "MUC4, S518-SSX", situacao: "Laudo recebido" },
  { numero: "IH-0088/26", material: "Bloco B1", laboratorio: "AC Camargo", enviado: "28/11/2026", anticorpos: "CD99", situacao: "Enviado" },
  { numero: "IH-0085/26", material: "Bloco C2", laboratorio: "Fleury", enviado: "20/11/2026", anticorpos: "Desmina", situacao: "Material devolvido" },
]

const envios = ref([...MOCK])
const selecionado = ref(envios.value[0])
const devolvido = ref(false)
const dataLaudo = ref("")
const arquivo = ref(null)
const inputArquivo = ref(null)

function salvarStorage() {
  try { localStorage.setItem(CHAVE, JSON.stringify(envios.value)) } catch {}
}

function carregar() {
  try {
    const salvo = JSON.parse(localStorage.getItem(CHAVE) || 'null')
    if (Array.isArray(salvo) && salvo.length) {
      envios.value = salvo
    } else {
      envios.value = [...MOCK]
      salvarStorage()
    }
    selecionado.value = envios.value[0]
  } catch { envios.value = [...MOCK] }
}

function badgeClass(s) {
  if (s === "Laudo recebido") return "bg-green-100 text-paper-success"
  if (s === "Enviado") return "bg-paper-warning/20 text-yellow-800"
  return "bg-purple-100 text-purple-800"
}

function selecionar(e) {
  selecionado.value = e
  devolvido.value = false
  dataLaudo.value = ""
  arquivo.value = null
}

function onArquivo(event) {
  arquivo.value = event.target.files?.[0] || null
}

function salvar() {
  if (!dataLaudo.value) { alert('Informe a Data do laudo externo.'); return }
  selecionado.value.situacao = devolvido.value ? "Material devolvido" : "Laudo recebido"
  salvarStorage()
  alert(`Retorno registrado: ${selecionado.value.numero} - ${selecionado.value.situacao}`)
}

function verExame() {
  alert(`Abrindo exame ${selecionado.value.numero}`)
}

onMounted(carregar)
</script>

<template>
  <div class="min-h-screen bg-paper-bg p-6">
    <div class="max-w-[1080px] mx-auto space-y-5">
      <div class="flex items-start justify-between">
        <div>
          <p class="text-paper-text mt-1">Envios para a rede terceirizada</p>
        </div>
        <router-link to="/registrar-envio" class="bg-white text-paper-info border border-paper-info hover:bg-sky-50 px-4 py-2 rounded-md shadow-paper font-semibold">+ Registrar envio</router-link>
      </div>

      <div class="bg-white rounded-lg shadow-paper overflow-hidden">
        <table class="w-full text-sm">
          <thead class="bg-gray-50">
            <tr class="text-left text-paper-text">
              <th class="px-4 py-3 font-semibold">Nº interno</th>
              <th class="px-4 py-3 font-semibold">Material enviado</th>
              <th class="px-4 py-3 font-semibold">Laboratório</th>
              <th class="px-4 py-3 font-semibold">Enviado</th>
              <th class="px-4 py-3 font-semibold">Anticorpos</th>
              <th class="px-4 py-3 font-semibold">Situação</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="e in envios" :key="e.numero" @click="selecionar(e)"
              class="border-t border-gray-100 cursor-pointer hover:bg-gray-50"
              :class="selecionado.numero === e.numero ? 'bg-cyan-50' : ''">
              <td class="px-4 py-3 font-bold text-slate-800">{{ e.numero }}</td>
              <td class="px-4 py-3 text-paper-text">{{ e.material }}</td>
              <td class="px-4 py-3 text-paper-text">{{ e.laboratorio }}</td>
              <td class="px-4 py-3 text-paper-text">{{ e.enviado }}</td>
              <td class="px-4 py-3 text-paper-text">{{ e.anticorpos }}</td>
              <td class="px-4 py-3"><span class="px-2.5 py-1 rounded-full text-xs font-semibold" :class="badgeClass(e.situacao)">{{ e.situacao }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-5 gap-5 items-start">
        <div class="lg:col-span-3 bg-white rounded-lg shadow-paper p-5 space-y-4">
          <h2 class="font-bold text-slate-800">Registrar retorno</h2>
          <p class="bg-gray-100 rounded-md px-3 py-2 text-sm text-paper-text">Exame: <b class="text-slate-800">{{ selecionado.numero }} - {{ selecionado.material }} - {{ selecionado.laboratorio }}</b></p>

          <label class="flex items-center gap-2 text-sm text-paper-text">
            <input type="checkbox" v-model="devolvido" class="accent-paper-primary w-4 h-4" /> Material devolvido (blocos e lâminas)
          </label>

          <div class="form-group mb-5">
            <label class="form-label">Data do laudo externo</label>
            <input type="date" v-model="dataLaudo" class="form-control" />
          </div>

          <div class="form-group !mb-5">
            <input ref="inputArquivo" type="file" accept=".pdf" class="hidden" @change="onArquivo" />
            <div @click="inputArquivo?.click()" class="border-2 border-dashed border-gray-300 rounded-md py-5 text-center text-sm text-paper-text space-y-1 cursor-pointer hover:bg-gray-50">
              <p>Arraste o PDF do laudo externo aqui ou clique para escolher</p>
              <p v-if="arquivo" class="text-slate-800 font-medium">{{ arquivo.name }}</p>
              <p v-else class="text-xs text-gray-400">Nenhum arquivo selecionado</p>
            </div>
          </div>
          <button @click="salvar" class="w-full bg-paper-primary hover:bg-paper-primary-hover text-white px-4 py-2.5 rounded-md shadow-paper font-semibold">Salvar retorno</button>
        </div>

        <div class="lg:col-span-2 bg-red-50 border border-red-200 rounded-lg shadow-paper p-5 flex items-center justify-between gap-3">
          <div>
            <h2 class="font-bold text-slate-800">Atrasados</h2>
            <p class="text-sm text-red-900 mt-1">IH-0091/26 - material devolvido há 10 dias</p>
          </div>
          <button @click="verExame" class="bg-white border border-gray-300 px-3 py-2 rounded-md text-sm font-semibold shadow-sm shrink-0">Ver exame</button>
        </div>
      </div>
    </div>
  </div>
</template>