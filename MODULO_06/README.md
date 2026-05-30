# Módulo 06 — Azure Data Explorer e IoT Hub

**Duração:** ~2h | **Posição:** 6 de 7 | **Pré-requisito:** Módulos 02 e 03

> Este módulo cobre o **fluxo de dados em tempo real** da arquitetura. Enquanto os módulos M03–M05 tratam do fluxo batch, aqui você ingere eventos de dispositivos IoT e processa streams com KQL no Azure Data Explorer.

---

## 1. Objetivo

Ao final deste módulo você será capaz de:

- Explicar a diferença entre processamento batch e streaming e quando usar cada um
- Criar e configurar um **IoT Hub** pelo Portal Azure para ingestão de eventos de dispositivos
- Criar um **Azure Data Explorer (ADX)** cluster e banco de dados pelo Portal
- Escrever consultas analíticas em tempo real com **KQL (Kusto Query Language)**
- Configurar **Data Connection** para ingerir dados do IoT Hub no ADX
- Usar **Stream Analytics** para agregar eventos e enviar ao ADLS e ao ADX
- Criar dashboards de monitoramento em tempo real

---

## 2. Arquitetura do Módulo

```mermaid
graph LR
    subgraph Produtores["📡 Produtores de Eventos"]
        SimIoT["🐍 Simulador Python\nsimulador_iot.py\n(sensores de temperatura)"]
        Apps["📱 Aplicações Web/Mobile\n(eventos de vendas)"]
    end

    subgraph Ingestao["📥 Ingestão em Tempo Real"]
        IoTH["🌐 IoT Hub\niothub-dados-curso\nRoteamento de mensagens"]
        EvH["📨 Event Hubs\nevhns-dados-curso\nevh-sensores"]
    end

    subgraph Processamento["⚙️ Processamento"]
        SA["🔄 Stream Analytics\nsa-dados-curso\nSQL em janelas temporais"]
        ADX["🔍 Azure Data Explorer\nadx-dados-curso\nKQL Analytics"]
    end

    subgraph Destinos["📤 Destinos"]
        ADLS["📦 ADLS raw/streaming/\nDados históricos de stream"]
        Dashboard["📊 Dashboard Real-time\nPower BI / ADX Dashboards"]
    end

    SimIoT -->|"MQTT / HTTPS"| IoTH
    Apps -->|"AMQP / Kafka"| EvH
    IoTH -->|"Consumer Group"| SA
    IoTH -->|"Data Connection"| ADX
    EvH -->|"Input"| SA
    SA -->|"Output: ADLS"| ADLS
    SA -->|"Output: ADX"| ADX
    ADX -->|"KQL Query"| Dashboard

    style Ingestao fill:#0078d4,color:#fff
    style Processamento fill:#e74c3c,color:#fff
    style Destinos fill:#27ae60,color:#fff
```

### Como este módulo conecta ao restante do curso

| O que este módulo entrega | Consumido por |
|---------------------------|---------------|
| `raw/streaming/` — eventos históricos no ADLS | M04 (Databricks) para análise batch de streaming |
| Tabela `sensores` no ADX | M07 (Functions) via KQL para APIs de tempo real |
| ADX com dados de IoT | Projeto Final — dashboard de monitoramento |

---

## 3. Pré-requisitos

**Recursos criados nos módulos anteriores:**
- [ ] Storage Account `stdadoscurso` com container `raw` (M02)
- [ ] Resource Group `rg-dados-curso` (M01)

**Conta e acesso:**
- [ ] Acesso ao [portal.azure.com](https://portal.azure.com)
- [ ] Role **Contributor** no Resource Group `rg-dados-curso`

**Ferramentas locais:**
- [ ] Python 3.9+ com bibliotecas: `pip install azure-iot-device azure-eventhub`
- [ ] Script `simulador_iot.py` da pasta `scripts/` deste módulo

---

## 4. Passo a Passo — Criação dos Recursos no Portal Azure

### 4.1 Criar o IoT Hub

> **Caminho:** Portal Azure → Pesquise "IoT Hub" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do Hub IoT | `iothub-dados-curso` |
| Região | East US 2 |

**Passo 2 — Aba "Gerenciamento":**

| Campo | Valor |
|-------|-------|
| Tipo de preço e escala | F1: Gratuito |
| Número de unidades do IoT Hub | 1 |

> O tier **F1 Gratuito** suporta 8.000 mensagens/dia — suficiente para as aulas. Se já tiver um IoT Hub gratuito na conta, use o tier **S1 Standard** (cobrado por unidade).

**Passo 3 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~3 minutos
3. Clique em **Ir para o recurso**

**Passo 4 — Registrar um dispositivo simulado:**
1. No menu esquerdo, clique em **Dispositivos** (em "Gerenciamento de dispositivos")
2. Clique em **+ Adicionar dispositivo**
3. Preencha:
   - **ID do dispositivo:** `sensor-galpao-01`
   - Autenticação: Chave simétrica (padrão)
4. Clique em **Salvar**
5. Clique no dispositivo criado e copie a **Cadeia de conexão primária** — você precisará dela no simulador Python

---

### 4.2 Criar o Event Hubs Namespace

> **Caminho:** Portal Azure → Pesquise "Event Hubs" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do namespace | `evhns-dados-curso` |
| Local | East US 2 |
| Tipo de preço | Standard |
| Unidades de produtividade | 1 |

**Passo 2 — Revisar e criar → Criar → Ir para o recurso**

**Passo 3 — Criar o Event Hub:**
1. Clique em **+ Hub de eventos**
2. Preencha:
   - **Nome:** `evh-sensores`
   - **Contagem de partições:** 4
   - **Período de retenção:** 1 dia
3. Clique em **Criar**

**Passo 4 — Criar Grupo de Consumidor:**
1. Clique em `evh-sensores` → **Grupos de consumidores**
2. Clique em **+ Grupo de consumidores**
3. Nome: `cg-stream-analytics`
4. Clique em **Criar**

---

### 4.3 Criar o Azure Data Explorer (ADX)

> **Caminho:** Portal Azure → Pesquise "Azure Data Explorer Clusters" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do cluster | `adxdadoscurso` |
| Região | East US 2 |
| Tipo de computação | Dev(No SLA)_Standard_E2a_v4 |

> O tipo **Dev (No SLA)** tem custo reduzido e é suficiente para aprendizado. Não use em produção.

**Passo 2 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~10 minutos (o provisionamento do ADX é mais demorado)
3. Clique em **Ir para o recurso**

**Passo 3 — Criar banco de dados no ADX:**
1. Com o cluster aberto, clique em **Bases de dados** no menu esquerdo
2. Clique em **+ Adicionar banco de dados**
3. Preencha:
   - **Nome do banco de dados:** `telemetria`
   - **Período de retenção:** 365 dias
4. Clique em **Criar**

**Passo 4 — Criar tabela pelo ADX Web UI:**
1. Clique no banco `telemetria` → **Query**
2. Execute o KQL abaixo para criar a tabela:

```kql
.create table sensores (
    EventTime: datetime,
    DeviceId: string,
    Temperatura: real,
    Umidade: real,
    Localizacao: string,
    Status: string
)
```

---

### 4.4 Configurar Data Connection (IoT Hub → ADX)

> **Caminho:** ADX cluster no Portal → **Bases de dados** → `telemetria` → **Conexões de dados**

1. Clique em **+ Adicionar conexão de dados**
2. Selecione **Hub IoT**
3. Preencha:

| Campo | Valor |
|-------|-------|
| Nome da conexão de dados | `dc-iothub-telemetria` |
| Assinatura | sua assinatura ativa |
| Hub IoT | `iothub-dados-curso` |
| Política de acesso compartilhado | `iothubowner` |
| Grupo de consumidor | `$Default` |
| Propriedades do sistema de eventos | `iothub-connection-device-id` |
| Tabela | `sensores` |
| Formato de dados | JSON |
| Mapeamento | Deixar em branco |

4. Clique em **Criar**

---

### 4.5 Criar o Stream Analytics Job

> **Caminho:** Portal Azure → Pesquise "Stream Analytics jobs" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome | `sa-dados-curso` |
| Região | East US 2 |
| Ambiente de hospedagem | Nuvem |
| Unidades de streaming | 1 |

**Passo 2 — Revisar e criar → Criar → Ir para o recurso**

**Passo 3 — Configurar Input (Event Hub):**
1. No menu esquerdo, clique em **Entradas** → **+ Adicionar entrada de fluxo** → **Hub de eventos**
2. Preencha:
   - **Alias de entrada:** `input-sensores`
   - **Namespace do Hub de eventos:** `evhns-dados-curso`
   - **Nome do Hub de eventos:** `evh-sensores`
   - **Grupo de consumidores:** `cg-stream-analytics`
3. Clique em **Salvar**

**Passo 4 — Configurar Output (ADLS):**
1. No menu esquerdo, clique em **Saídas** → **+ Adicionar** → **Armazenamento de Blobs/ADLS Gen2**
2. Preencha:
   - **Alias de saída:** `output-adls-streaming`
   - **Conta de armazenamento:** `stdadoscurso`
   - **Contêiner:** `raw`
   - **Padrão do caminho:** `streaming/{date}/{time}`
   - **Formato de data:** YYYY/MM/DD
   - **Formato de hora:** HH
3. Clique em **Salvar**

**Passo 5 — Configurar Query:**
1. No menu esquerdo, clique em **Consulta**
2. Substitua o conteúdo pela query do arquivo `scripts/stream_analytics_query.sql`
3. Clique em **Salvar consulta**

**Passo 6 — Iniciar o Job:**
1. No menu esquerdo, clique em **Visão geral**
2. Clique em **▶ Iniciar** → **Agora** → **Iniciar**

---

## 5. Configurações Azure — Permissões (IAM)

| Recurso | Principal | Role | Finalidade |
|---------|-----------|------|------------|
| `stdadoscurso` | Managed Identity `sa-dados-curso` | Storage Blob Data Contributor | Stream Analytics grava em `raw/streaming/` |
| `evhns-dados-curso` | Managed Identity `sa-dados-curso` | Azure Event Hubs Data Reader | SA lê do Event Hub |
| `adxdadoscurso` | Managed Identity `sa-dados-curso` | Contributor | SA escreve no ADX |

---

## 6. Conexões Necessárias

### Simulador Python → IoT Hub

```python
# scripts/simulador_iot.py
# Use a connection string copiada no passo 4.1
DEVICE_CONNECTION_STRING = "HostName=iothub-dados-curso.azure-devices.net;DeviceId=sensor-galpao-01;SharedAccessKey=..."

from azure.iot.device import IoTHubDeviceClient
import json, time, random

client = IoTHubDeviceClient.create_from_connection_string(DEVICE_CONNECTION_STRING)

while True:
    payload = {
        "EventTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "DeviceId": "sensor-galpao-01",
        "Temperatura": round(random.uniform(18.0, 35.0), 2),
        "Umidade": round(random.uniform(40.0, 80.0), 2),
        "Localizacao": "Galpão A",
        "Status": "normal"
    }
    client.send_message(json.dumps(payload))
    print(f"Enviado: {payload}")
    time.sleep(2)
```

### ADX Web UI — Acesso para queries KQL

**Caminho:** Portal Azure → ADX cluster → **Base de dados** → `telemetria` → botão **Query**

Ou acesse diretamente: `https://dataexplorer.azure.com/` e conecte ao cluster `adxdadoscurso.eastus2.kusto.windows.net`.

---

## 7. Validação

Ao final da configuração, você deve conseguir:

- [ ] Executar o `simulador_iot.py` e ver mensagens enviadas no terminal
- [ ] No Portal IoT Hub: **Métricas** → "Mensagens de telemetria enviadas" > 0
- [ ] No ADX: executar `sensores | count` e ver número crescendo a cada execução
- [ ] No ADX: executar a query de monitoramento abaixo:

```kql
sensores
| where EventTime > ago(5m)
| summarize avg(Temperatura), max(Temperatura) by bin(EventTime, 1m), DeviceId
| render timechart
```

- [ ] No Portal Stream Analytics: **Monitoramento** → "Eventos de entrada" > 0
- [ ] No Storage Account `stdadoscurso` → `raw/streaming/` → ver arquivos JSON sendo criados

---

## 8. Resultado Esperado

Ao final deste módulo:

```
iothub-dados-curso (IoT Hub)
└── Dispositivos registrados:
    └── sensor-galpao-01   ← device do simulador Python

evhns-dados-curso (Event Hubs Namespace)
└── evh-sensores
    └── cg-stream-analytics (consumer group do SA)

adxdadoscurso (ADX Cluster)
└── telemetria (database)
    └── sensores (table)   ← dados chegando em tempo real

sa-dados-curso (Stream Analytics)
├── Input: evh-sensores
├── Query: agregação por 1 minuto
└── Output: raw/streaming/ no ADLS

stdadoscurso/raw/streaming/
└── 2024/01/10/14/
    └── output-adls-streaming_0_xxx.json   ← eventos agregados
```

---

## 9. Datasets de Exemplo — Scripts

Os scripts abaixo estão na pasta `scripts/` deste módulo.

| Arquivo | Descrição | Como usar |
|---------|-----------|-----------|
| `simulador_iot.py` | Gerador de eventos de sensores IoT | `python simulador_iot.py` no terminal |
| `stream_analytics_query.sql` | Query ASA para agregação e alertas | Copiar na aba "Consulta" do Stream Analytics |
| `kql_queries.kql` | Consultas KQL para análise no ADX | Executar no ADX Web UI |

---

## 10. Próximos Passos

- **Módulo 07 — Functions e APIs:** cria endpoints REST que consultam o ADX via KQL para retornar dados de telemetria em tempo real
- **Projeto Final:** integra o fluxo de streaming com o fluxo batch para dashboards completos no Power BI
- **Exercícios:** consulte `exercicios.md` para praticar anomaly detection com KQL e janelas temporais no Stream Analytics
- **Referência Microsoft:** [Azure Data Explorer](https://learn.microsoft.com/azure/data-explorer/data-explorer-overview) | [IoT Hub](https://learn.microsoft.com/azure/iot-hub/iot-hub-what-is-azure-iot-hub) | [KQL Tutorial](https://learn.microsoft.com/azure/data-explorer/kusto/query/tutorial)
