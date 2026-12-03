# Guia de Instalação e Configuração do Zabbix Agent 2

Este documento descreve o passo a passo completo para instalar, configurar e validar o monitoramento de servidores e VMs Linux via **Zabbix Agent 2**, bem como cadastrar o host no **Zabbix Server**, seguindo o padrão de infraestrutura do HC-UFPE / SETISD.

> **Nota sobre endereços de rede:** Por segurança, este guia utiliza placeholders (`<IP_ZABBIX_SERVER>`, `<IP_ZABBIX_1>`, `<IP_ZABBIX_2>` e `<HOSTNAME-DA-VM>`). Solicite os endereços IP oficiais dos servidores Zabbix e a nomenclatura padronizada de hosts à equipe de infraestrutura/SETISD antes de executar os comandos.

---

## 1. Visão Geral da Arquitetura

O monitoramento do servidor opera de forma direta entre o **Zabbix Server** e o serviço **`zabbix-agent2`** instalado na VM Linux:

```
┌─────────────────────────────────────────┐
│     Zabbix Server (<IP_ZABBIX_SERVER>)  │
└──────────┬──────────────────────▲───────┘
           │                      │
  TCP 10050 (Passivo)    TCP 10051 (Ativo)
           │                      │
           ▼                      │
┌─────────────────────────────────────────┐
│           Servidor / VM Linux           │
│   ┌───────────────────────────────┐     │
│   │         zabbix-agent2         │     │
│   │  (CPU, Mem, Disco, Rede, SO)  │     │
│   └───────────────────────────────┘     │
└─────────────────────────────────────────┘
```

O **`zabbix-agent2`** coleta métricas de CPU, memória, disco, rede, uptime e serviços do host utilizando a configuração padrão do agente — sem necessidade de scripts customizados, `UserParameter` ou plugins adicionais.

### Parâmetros Padrão (Referência)

| Parâmetro | Valor Padrão | Observação |
| :--- | :--- | :--- |
| **Servidores Zabbix (`Server` / `ServerActive`)** | `<IP_ZABBIX_1>,<IP_ZABBIX_2>` | Lista separada por vírgula, sem espaços (ou apenas `<IP_ZABBIX_SERVER>` em ambiente com servidor único) |
| **Porta do Agente (entrada na VM)** | `10050/tcp` | Checks passivos iniciados pelo Zabbix Server |
| **Porta do Servidor (saída da VM)** | `10051/tcp` | Checks ativos e heartbeat enviados pelo agente |
| **Versão de referência do Agente** | `zabbix-agent2` `7.0.x` (LTS) | No Debian 13 (Trixie), já disponível no repositório oficial |
| **Padrão de `Hostname`** | `<HOSTNAME-DA-VM>` | **Case-sensitive** — deve ser idêntico ao nome cadastrado no Zabbix Server (ex.: `SERVIDOR-APP-01`) |

---

## 2. Pré-requisitos e Matriz de Portas

Antes de iniciar, garanta acesso `root` (ou `sudo`) na nova VM e conectividade de rede conforme a matriz abaixo:

| Origem | Destino | Porta / Protocolo | Finalidade |
| :--- | :--- | :--- | :--- |
| `<IP_ZABBIX_1>`, `<IP_ZABBIX_2>` | Nova VM | `10050/tcp` | Zabbix Server consultando o `zabbix-agent2` (checks passivos) |
| Nova VM | `<IP_ZABBIX_1>`, `<IP_ZABBIX_2>` | `10051/tcp` | `zabbix-agent2` enviando heartbeat e buscando checks ativos |

---

## 3. Instalação do Zabbix Agent 2

### Opção A — Debian 13 (Trixie)

No Debian 13, o pacote `zabbix-agent2` série **7.0 LTS** está disponível diretamente nos repositórios oficiais da distribuição, sem necessidade de repositório externo:

```bash
sudo apt-get update
sudo apt-get install -y zabbix-agent2
```

### Opção B — Debian 12 (Bookworm) ou Ubuntu 22.04 / 24.04 LTS

Em versões anteriores, o repositório nativo da distro pode conter uma versão antiga do agente. Para instalar a série **Zabbix 7.0 LTS** oficial:

```bash
# Exemplo para Debian 12 (Bookworm) — para Ubuntu, substitua a URL pelo pacote correspondente em repo.zabbix.com
wget https://repo.zabbix.com/zabbix/7.0/debian/pool/main/z/zabbix-release/zabbix-release_latest_7.0+debian12_all.deb
sudo dpkg -i zabbix-release_latest_7.0+debian12_all.deb
sudo apt-get update
sudo apt-get install -y zabbix-agent2
```

> **Dica:** Confirme a versão instalada com `zabbix_agent2 -V`.

---

## 4. Configuração do `/etc/zabbix/zabbix_agent2.conf`

Apenas **3 diretivas** precisam ser ajustadas no arquivo `/etc/zabbix/zabbix_agent2.conf`. Todos os demais arquivos (incluindo `/etc/zabbix/zabbix_agent2.d/plugins.d/*.conf` e `/etc/logrotate.d/zabbix-agent2`) permanecem inalterados no padrão do pacote.

### Opção 1 — Configuração automatizada via terminal (Recomendado)

Substitua `<HOSTNAME-DA-VM>` pelo hostname exato da nova VM (conforme será cadastrado no Zabbix Server) e `<IP_ZABBIX_1>,<IP_ZABBIX_2>` pelo(s) IP(s) do(s) servidor(es) Zabbix:

```bash
export ZABBIX_HOSTNAME="<HOSTNAME-DA-VM>"
export ZABBIX_SERVERS="<IP_ZABBIX_1>,<IP_ZABBIX_2>"

sudo cp /etc/zabbix/zabbix_agent2.conf /etc/zabbix/zabbix_agent2.conf.bak

sudo sed -i "s|^Server=.*|Server=${ZABBIX_SERVERS}|" /etc/zabbix/zabbix_agent2.conf
sudo sed -i "s|^ServerActive=.*|ServerActive=${ZABBIX_SERVERS}|" /etc/zabbix/zabbix_agent2.conf
sudo sed -i "s|^Hostname=.*|Hostname=${ZABBIX_HOSTNAME}|" /etc/zabbix/zabbix_agent2.conf
```

### Opção 2 — Edição manual

Abra o arquivo com `sudo nano /etc/zabbix/zabbix_agent2.conf` e ajuste as linhas correspondentes:

```ini
Server=<IP_ZABBIX_1>,<IP_ZABBIX_2>
ServerActive=<IP_ZABBIX_1>,<IP_ZABBIX_2>
Hostname=<HOSTNAME-DA-VM>
```

### Verificação das diretivas ativas

Execute o comando abaixo para conferir todas as linhas não comentadas do arquivo:

```bash
grep -Ev '^\s*(#|$)' /etc/zabbix/zabbix_agent2.conf
```

Saída esperada:

```ini
PidFile=/run/zabbix/zabbix_agent2.pid
LogFile=/var/log/zabbix/zabbix_agent2.log
LogFileSize=0
Server=<IP_ZABBIX_1>,<IP_ZABBIX_2>
ServerActive=<IP_ZABBIX_1>,<IP_ZABBIX_2>
Hostname=<HOSTNAME-DA-VM>
ControlSocket=/run/zabbix/agent.sock
Include=./zabbix_agent2.d/plugins.d/*.conf
Include=/etc/zabbix/zabbix_agent2.d/*.conf
```

---

## 5. Ativação do Serviço, Firewall e Validação

### 5.1 Habilitar e iniciar o serviço no Systemd

```bash
sudo systemctl enable --now zabbix-agent2
sudo systemctl restart zabbix-agent2
sudo systemctl status zabbix-agent2 --no-pager
```

### 5.2 Firewall local (se `ufw` estiver ativo na VM)

Caso a VM utilize `ufw` ativo, libere a porta `10050/tcp` apenas para o(s) servidor(es) Zabbix autorizado(s):

```bash
sudo ufw allow from <IP_ZABBIX_1> to any port 10050 proto tcp comment 'Zabbix Server'
sudo ufw allow from <IP_ZABBIX_2> to any port 10050 proto tcp comment 'Zabbix Server'
```

*(Caso exista apenas um servidor Zabbix, adicione somente a regra correspondente a `<IP_ZABBIX_SERVER>`.)*

### 5.3 Comandos de Validação

```bash
# 1. Testar se o agente responde localmente (esperado: agent.ping [s|1])
zabbix_agent2 -t agent.ping

# 2. Confirmar que o serviço está escutando na porta 10050
ss -tulpn | grep 10050

# 3. Testar conectividade de saída para a porta de checks ativos (10051) no Zabbix Server
nc -zv <IP_ZABBIX_SERVER> 10051

# 4. Acompanhar os logs em tempo real
tail -f /var/log/zabbix/zabbix_agent2.log
```

### 5.4 Troubleshooting (Erros Comuns nos Logs)

| Mensagem em `/var/log/zabbix/zabbix_agent2.log` | Causa Provável | Como Resolver |
| :--- | :--- | :--- |
| `no active checks on server [...]: host [NOME] not found` | A rede está OK, mas o host ainda não foi cadastrado no Zabbix Server ou o nome diverge (maiúsculas/minúsculas). | Cadastrar o host no Zabbix Server com o **mesmo `Hostname`** exato configurado em `zabbix_agent2.conf`. |
| `connection from "IP" rejected, allowed hosts: "<IP_ZABBIX_1>,<IP_ZABBIX_2>"` | Outro servidor ou proxy tentou consultar a porta `10050`. | Se for um servidor Zabbix autorizado, inclua o IP em `Server=` e reinicie o serviço. |
| `cannot connect to [...:10051]: i/o timeout` | Bloqueio de firewall/rede na saída para `10051/tcp` ou indisponibilidade temporária do servidor Zabbix. | Verificar conectividade (`nc -zv <IP_ZABBIX_SERVER> 10051`) e regras de firewall/VLAN. |
| `cannot connect to [...:10051]: connection refused` | Serviço do Zabbix Server parado ou reiniciando no destino. | Aguardar normalização do servidor Zabbix ou acionar a equipe de infraestrutura. |

---

## 6. Cadastro no Zabbix Server e Quickstart

### 6.1 Checklist no Zabbix Server

1. **Acessar o painel do Zabbix Server** em *Data collection → Hosts → Create host*.
2. **Preencher os dados do Host:**
   * **Host name:** exatamente o mesmo valor configurado em `Hostname=` no `/etc/zabbix/zabbix_agent2.conf` (ex.: `SERVIDOR-APP-01`).
   * **Host groups:** selecionar o grupo adequado ao ambiente/sistema.
   * **Interfaces:** adicionar interface do tipo **Agent**, informando o IP da VM (`<IP_DA_VM>`) e a porta `10050`.
   * **Templates:** vincular o template padrão de Linux para Zabbix Agent (ex.: `Linux by Zabbix agent` ou `Linux by Zabbix agent active`).
3. **Validar a coleta:** após alguns instantes, confirmar na listagem de *Hosts* que o indicador de disponibilidade **ZBX** ficou verde e que os itens em *Latest data* estão recebendo métricas.

### 6.2 Quickstart (Copiar e Executar em Nova VM Debian 13)

Substitua `<HOSTNAME-DA-VM>` e `<IP_ZABBIX_1>,<IP_ZABBIX_2>` nas duas primeiras linhas e execute como `root`:

```bash
ZABBIX_HOSTNAME="<HOSTNAME-DA-VM>"
ZABBIX_SERVERS="<IP_ZABBIX_1>,<IP_ZABBIX_2>"

apt-get update && apt-get install -y zabbix-agent2
cp /etc/zabbix/zabbix_agent2.conf /etc/zabbix/zabbix_agent2.conf.bak

sed -i "s|^Server=.*|Server=${ZABBIX_SERVERS}|" /etc/zabbix/zabbix_agent2.conf
sed -i "s|^ServerActive=.*|ServerActive=${ZABBIX_SERVERS}|" /etc/zabbix/zabbix_agent2.conf
sed -i "s|^Hostname=.*|Hostname=${ZABBIX_HOSTNAME}|" /etc/zabbix/zabbix_agent2.conf

systemctl enable --now zabbix-agent2
systemctl restart zabbix-agent2

echo "=== Verificação ==="
grep -Ev '^\s*(#|$)' /etc/zabbix/zabbix_agent2.conf
zabbix_agent2 -t agent.ping
ss -tulpn | grep 10050
```
