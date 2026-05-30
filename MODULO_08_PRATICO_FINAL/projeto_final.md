# Projeto Final — Arquitetura de Dados End-to-End no Azure

**Duração:** ~3h 30min | **Nível:** Intermediário/Avançado
**Objetivo:** Construir uma arquitetura completa de dados no Azure integrando todos os módulos do curso.

---

## Contexto de Negócio

A **RetailBR** é uma empresa de varejo online que precisa de uma plataforma de dados moderna para:

- Analisar vendas históricas por produto, região e canal
- Monitorar transações em tempo real para detecção de anomalias
- Alimentar um dashboard executivo atualizado diariamente

O projeto usa dados da **API BrasilAPI** (dados reais e gratuitos) como fonte simulada de vendas.

---

## Arquitetura do Projeto

```
┌──────────────────────────────────────────────────────────────────────┐
│                        FONTES DE DADOS                               │
│                                                                      │
│  API BrasilAPI          Simulador Python (streaming)                 │
│  (dados de municípios   (eventos de vendas fictícios)                │
│   como referência)                                                   │
└──────────────┬───────────────────────────────┬───────────────────────┘
               │                               │
    ┌──────────▼────────┐           ┌──────────▼──────────┐
    │  Azure Data Factory│           │   Azure Event Hubs  │
    │  (ingestão batch)  │           │   (streaming)        │
    └──────────┬─────────┘           └──────────┬──────────┘
               │                               │
    ┌──────────▼─────────────────────────────── ▼──────────┐
    │             Azure Data Lake Storage Gen2              │
    │                                                       │
    │  raw/           curated/           analytics/         │
    │  (original)     (limpo/tipado)     (modelado)         │
    └──────────┬────────────────────────────────────────────┘
               │                               │
    ┌──────────▼──────────┐        ┌───────────▼──────────┐
    │  Azure Databricks    │        │  Stream Analytics     │
    │  (raw → analytics    │        │  (agrega streaming)   │
    │   com Delta Lake)    │        └───────────┬──────────┘
    └──────────┬───────────┘                    │
               │                    ┌───────────▼──────────┐
    ┌──────────▼───────────┐        │  Azure Data Explorer  │
    │  Azure Synapse       │        │  (consultas ADX/KQL)  │
    │  Analytics           │        └──────────────────────┘
    │  (DW: star schema)   │
    └──────────┬───────────┘
               │
    ┌──────────▼───────────┐
    │   Power BI           │
    │   (dashboard final)  │
    └──────────────────────┘
```

---

## Aula 1 — Arquitetura do Projeto (~20min)

### Objetivo
Entender o projeto completo antes de construí-lo, tomando decisões de design conscientes.

### Recursos Azure a Criar

| Recurso | Nome sugerido | Tipo |
|---------|--------------|------|
| Resource Group | `rg-retailbr-projeto` | Organização |
| Storage Account | `stretailbrprojeto` | ADLS Gen2 |
| Data Factory | `adf-retailbr-projeto` | Orquestração |
| Databricks Workspace | `dbw-retailbr-projeto` | Processamento |
| Synapse Workspace | `syn-retailbr-projeto` | DW + SQL |
| Event Hubs Namespace | `evhns-retailbr-projeto` | Streaming |
| Key Vault | `kv-retailbr-projeto` | Segurança |

### Script de Criação do Ambiente

```bash
#!/bin/bash
# setup_projeto_final.sh

set -e

RG="rg-retailbr-projeto"
LOCATION="eastus2"
SUFFIX=$RANDOM

echo "=== Criando Resource Group ==="
az group create --name $RG --location $LOCATION --tags projeto=retailbr tipo=curso

echo "=== Criando Storage Account (ADLS Gen2) ==="
STORAGE_NAME="stretailbr${SUFFIX}"
az storage account create \
  --name $STORAGE_NAME \
  --resource-group $RG \
  --location $LOCATION \
  --sku Standard_LRS \
  --kind StorageV2 \
  --enable-hierarchical-namespace true

# Criar containers
for c in raw curated analytics synapse-workspace checkpoints; do
  az storage fs create -n $c --account-name $STORAGE_NAME --auth-mode login
  echo "  Container '$c' criado"
done

echo "=== Criando Key Vault ==="
az keyvault create \
  --name kv-retailbr-$SUFFIX \
  --resource-group $RG \
  --location $LOCATION

echo "=== Criando Event Hubs ==="
az eventhubs namespace create \
  --name evhns-retailbr-$SUFFIX \
  --resource-group $RG \
  --location $LOCATION \
  --sku Standard

az eventhubs eventhub create \
  --name evh-vendas-rt \
  --namespace-name evhns-retailbr-$SUFFIX \
  --resource-group $RG \
  --partition-count 4 \
  --message-retention 1

echo "=== Setup concluído ==="
echo "Storage: $STORAGE_NAME"
echo "Key Vault: kv-retailbr-$SUFFIX"
echo "Event Hubs: evhns-retailbr-$SUFFIX"
```

---

## Aula 2 — Ingestão Batch com ADF (API → ADLS raw) (~30min)

### Objetivo
Criar um pipeline ADF que ingere dados de uma API REST para o Data Lake.

### API Utilizada
**BrasilAPI — Cotações do Dólar (histórico):**
```
GET https://brasilapi.com.br/api/dolar/v1/YYYY-MM-DD
```

### Pipeline ADF: `pl_ingestao_cotacoes_diaria`

**Configuração:**

1. **Linked Service HTTP:**
   - URL base: `https://brasilapi.com.br`
   - Auth: Anonymous

2. **Dataset Source (HTTP):**
   - Parâmetro: `p_data` (formato: `yyyy-MM-dd`)
   - URL relativa: `@concat('/api/dolar/v1/', dataset().p_data)`

3. **Dataset Sink (ADLS JSON):**
   - Container: `raw`
   - Caminho: `@concat('cotacoes/ano=', year(pipeline().parameters.p_data), '/mes=', month(pipeline().parameters.p_data))`
   - Arquivo: `@concat('cotacoes_', pipeline().parameters.p_data, '.json')`

**Pipeline completo (JSON simplificado):**
```json
{
  "name": "pl_ingestao_cotacoes_diaria",
  "parameters": {
    "p_data": { "type": "string", "defaultValue": "@formatDateTime(utcNow(), 'yyyy-MM-dd')" }
  },
  "activities": [
    {
      "name": "copy_api_to_raw",
      "type": "Copy",
      "typeProperties": {
        "source": {
          "type": "HttpSource",
          "requestTimeout": "00:01:00"
        },
        "sink": {
          "type": "JsonSink",
          "storeSettings": { "type": "AzureBlobFSWriteSettings" }
        }
      }
    },
    {
      "name": "log_sucesso",
      "type": "WebActivity",
      "dependsOn": [{ "activity": "copy_api_to_raw", "dependencyConditions": ["Succeeded"] }],
      "typeProperties": {
        "url": "https://funcapp-pipeline-curso.azurewebsites.net/api/ingestao_http",
        "method": "POST",
        "body": {
          "pipeline": "@pipeline().Pipeline",
          "status": "sucesso",
          "data": "@pipeline().parameters.p_data"
        }
      }
    }
  ]
}
```

**Trigger:** Schedule, todo dia às 07:00 UTC

---

## Aula 3 — Processamento com Databricks (raw → curated → analytics) (~40min)

### Objetivo
Transformar os dados brutos da camada raw em Delta Lake nas camadas curated e analytics.

### Notebook 1: `01_raw_to_curated.py`

```python
# Parâmetros (recebidos do ADF ou de forma manual)
dbutils.widgets.text("p_data", "2024-01-15", "Data de Processamento")
data = dbutils.widgets.get("p_data")

STORAGE = "stretailbrprojeto"
RAW_PATH = f"abfss://raw@{STORAGE}.dfs.core.windows.net/"
CURATED_PATH = f"abfss://curated@{STORAGE}.dfs.core.windows.net/"

from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, DateType
from datetime import datetime

# Ler JSON raw de cotações
df_raw = (
    spark.read
    .option("multiLine", "true")
    .json(f"{RAW_PATH}cotacoes/")
)

df_raw.printSchema()
df_raw.show(5)

# Limpar e tipar
df_curated = (
    df_raw
    .withColumn("data", F.to_date("dataHoraCotacao", "yyyy-MM-dd HH:mm:ss.SSS"))
    .withColumn("valor_compra", F.col("cotacaoCompra").cast(DoubleType()))
    .withColumn("valor_venda", F.col("cotacaoVenda").cast(DoubleType()))
    .withColumn("moeda", F.lit("USD"))
    .withColumn("dt_processamento", F.current_timestamp())
    .withColumn("ano", F.year("data"))
    .withColumn("mes", F.month("data"))
    .select("data", "valor_compra", "valor_venda", "moeda", "ano", "mes", "dt_processamento")
    .dropDuplicates(["data"])
    .filter(F.col("valor_compra").isNotNull())
    .orderBy("data")
)

print(f"Registros curated: {df_curated.count()}")

# Salvar como Delta Lake na camada curated
(
    df_curated
    .write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .partitionBy("ano", "mes")
    .save(f"{CURATED_PATH}delta/cotacoes-dolar/")
)

print("Camada curated: OK")
dbutils.notebook.exit("curated_ok")
```

### Notebook 2: `02_curated_to_analytics.py`

```python
STORAGE = "stretailbrprojeto"
CURATED_PATH = f"abfss://curated@{STORAGE}.dfs.core.windows.net/"
ANALYTICS_PATH = f"abfss://analytics@{STORAGE}.dfs.core.windows.net/"

from pyspark.sql import functions as F
from pyspark.sql.window import Window

# Ler curated
df = spark.read.format("delta").load(f"{CURATED_PATH}delta/cotacoes-dolar/")

# Criar tabela analítica com métricas derivadas
df_analytics = (
    df
    .withColumn(
        "variacao_pct",
        F.round(
            100.0 * (F.col("valor_compra") - F.lag("valor_compra", 1).over(Window.orderBy("data")))
            / F.lag("valor_compra", 1).over(Window.orderBy("data")),
            2
        )
    )
    .withColumn(
        "media_movel_7d",
        F.round(
            F.avg("valor_compra").over(
                Window.orderBy("data").rowsBetween(-6, 0)
            ),
            4
        )
    )
    .withColumn(
        "maxima_mes",
        F.max("valor_compra").over(Window.partitionBy("ano", "mes"))
    )
    .withColumn(
        "minima_mes",
        F.min("valor_compra").over(Window.partitionBy("ano", "mes"))
    )
)

# Salvar como Delta
(
    df_analytics
    .write
    .format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .partitionBy("ano", "mes")
    .save(f"{ANALYTICS_PATH}delta/cotacoes-analytics/")
)

# Registrar tabela no catálogo
spark.sql(f"""
    CREATE TABLE IF NOT EXISTS cotacoes_analytics
    USING DELTA
    LOCATION '{ANALYTICS_PATH}delta/cotacoes-analytics/'
""")

print(f"Analytics: {df_analytics.count()} registros")
dbutils.notebook.exit("analytics_ok")
```

---

## Aula 4 — Data Warehouse no Synapse (~40min)

### Objetivo
Carregar os dados analíticos no Synapse Dedicated Pool como star schema.

### Schema do DW RetailBR

```sql
-- Conectar ao Dedicated Pool no Synapse Studio

-- ─── DIMENSÃO MOEDA ────────────────────────────────────────────────
CREATE TABLE dim_moeda (
    sk_moeda  INT NOT NULL,
    cd_moeda  CHAR(3),
    nm_moeda  NVARCHAR(50),
    pais      NVARCHAR(50)
)
WITH (DISTRIBUTION = REPLICATE, CLUSTERED COLUMNSTORE INDEX);

INSERT INTO dim_moeda VALUES (1, 'USD', 'Dólar Americano', 'Estados Unidos');
INSERT INTO dim_moeda VALUES (2, 'EUR', 'Euro', 'União Europeia');

-- ─── DIMENSÃO DATA (reutilizar do Módulo 5) ────────────────────────
-- (criada e populada conforme Módulo 5)

-- ─── FATO COTAÇÕES ─────────────────────────────────────────────────
CREATE TABLE fct_cotacoes (
    sk_cotacao      BIGINT IDENTITY(1,1) NOT NULL,
    sk_data         INT NOT NULL,
    sk_moeda        INT NOT NULL,
    vl_compra       DECIMAL(10,4),
    vl_venda        DECIMAL(10,4),
    vl_spread       DECIMAL(10,4),
    vl_variacao_pct DECIMAL(8,2),
    vl_media_7d     DECIMAL(10,4)
)
WITH (DISTRIBUTION = HASH(sk_data), CLUSTERED COLUMNSTORE INDEX);

-- ─── CARGA DO ADLS ─────────────────────────────────────────────────
COPY INTO fct_cotacoes (sk_data, sk_moeda, vl_compra, vl_venda, vl_spread, vl_variacao_pct, vl_media_7d)
FROM 'https://stretailbrprojeto.dfs.core.windows.net/analytics/delta/cotacoes-analytics/**'
WITH (
    FILE_TYPE = 'PARQUET',
    CREDENTIAL = (IDENTITY = 'Managed Identity')
);

-- ─── QUERIES ANALÍTICAS ────────────────────────────────────────────
-- Cotação média por mês
SELECT
    d.nr_ano,
    d.nm_mes,
    AVG(f.vl_compra) AS media_compra,
    MAX(f.vl_compra) AS maxima,
    MIN(f.vl_compra) AS minima,
    MAX(f.vl_compra) - MIN(f.vl_compra) AS amplitude
FROM fct_cotacoes f
JOIN dim_data d ON f.sk_data = d.sk_data
JOIN dim_moeda m ON f.sk_moeda = m.sk_moeda
WHERE m.cd_moeda = 'USD'
GROUP BY d.nr_ano, d.nm_mes, d.nr_mes
ORDER BY d.nr_ano, d.nr_mes;

-- Volatilidade (variação percentual absoluta)
SELECT
    d.nr_ano,
    d.nr_mes,
    AVG(ABS(f.vl_variacao_pct)) AS volatilidade_media,
    COUNT(*) AS dias_uteis
FROM fct_cotacoes f
JOIN dim_data d ON f.sk_data = d.sk_data
WHERE f.vl_variacao_pct IS NOT NULL
GROUP BY d.nr_ano, d.nr_mes
ORDER BY d.nr_ano, d.nr_mes;
```

---

## Aula 5 — Ingestão em Tempo Real (Python → Event Hubs) (~30min)

### Objetivo
Simular um fluxo de eventos de vendas em tempo real publicando para o Event Hubs.

### Simulador de Vendas RetailBR

```python
# simulador_vendas_rt.py
import asyncio
import json
import random
from datetime import datetime
from azure.eventhub.aio import EventHubProducerClient
from azure.eventhub import EventData

EH_CONN_STR = "<connection_string_eventhub>"
EH_NAME = "evh-vendas-rt"

PRODUTOS = [
    {"id": "P001", "nome": "Notebook Dell", "categoria": "Eletrônicos", "preco_base": 3500},
    {"id": "P002", "nome": "Mouse Logitech", "categoria": "Periféricos", "preco_base": 89},
    {"id": "P003", "nome": "Teclado Mecânico", "categoria": "Periféricos", "preco_base": 350},
    {"id": "P004", "nome": "Monitor 27\"", "categoria": "Eletrônicos", "preco_base": 1299},
    {"id": "P005", "nome": "Headset Gamer", "categoria": "Periféricos", "preco_base": 249},
]

REGIOES = ["Sul", "Sudeste", "Norte", "Nordeste", "Centro-Oeste"]
CANAIS = ["site", "app-mobile", "marketplace", "loja-fisica"]

def gerar_venda_rt():
    produto = random.choice(PRODUTOS)
    qtd = random.randint(1, 3)
    variacao = random.uniform(0.90, 1.10)  # ±10% de variação de preço

    return {
        "evento_id": f"EVT{random.randint(100000, 999999)}",
        "timestamp": datetime.utcnow().isoformat(),
        "produto_id": produto["id"],
        "produto_nome": produto["nome"],
        "categoria": produto["categoria"],
        "quantidade": qtd,
        "valor_unitario": round(produto["preco_base"] * variacao, 2),
        "valor_total": round(produto["preco_base"] * variacao * qtd, 2),
        "regiao": random.choice(REGIOES),
        "canal": random.choice(CANAIS),
        "cliente_id": f"CLI{random.randint(1000, 9999)}",
    }

async def simular(n: int = 500, intervalo: float = 0.2):
    print(f"Simulando {n} vendas (intervalo: {intervalo}s)")
    async with EventHubProducerClient.from_connection_string(
        conn_str=EH_CONN_STR,
        eventhub_name=EH_NAME
    ) as producer:
        for i in range(n):
            venda = gerar_venda_rt()
            batch = await producer.create_batch(partition_key=venda["regiao"])
            batch.add(EventData(json.dumps(venda, ensure_ascii=False)))
            await producer.send_batch(batch)

            if (i + 1) % 50 == 0:
                print(f"  {i+1}/{n} eventos enviados")
            await asyncio.sleep(intervalo)

    print("Simulação concluída!")

if __name__ == "__main__":
    asyncio.run(simular(500, 0.2))
```

---

## Aula 6 — Stream Analytics e ADX (~30min)

### Objetivo
Processar os eventos de vendas em tempo real com Stream Analytics e analisar no ADX.

### Job Stream Analytics: `asa-vendas-rt`

**Inputs:**
- `input-eventhub`: Event Hub `evh-vendas-rt`, Consumer Group `cg-asa`

**Outputs:**
- `output-adls-streaming`: ADLS container `raw`, path `streaming/vendas/{date}/{time}`
- `output-adx-vendas`: ADX database `db-retailbr`, table `VendasStreaming`

**Query:**
```sql
-- Agregação por janela de 5 minutos (salvar no ADLS)
SELECT
    System.Timestamp()                      AS janela_fim,
    categoria,
    regiao,
    canal,
    COUNT(*)                                AS qtd_eventos,
    SUM(valor_total)                        AS total_vendas,
    AVG(valor_unitario)                     AS ticket_medio,
    MAX(valor_total)                        AS maior_venda
INTO [output-adls-streaming]
FROM [input-eventhub] TIMESTAMP BY timestamp
GROUP BY
    categoria, regiao, canal,
    TumblingWindow(minute, 5);

-- Todos os eventos individuais para o ADX (análise histórica)
SELECT
    evento_id,
    timestamp,
    produto_nome,
    categoria,
    quantidade,
    valor_unitario,
    valor_total,
    regiao,
    canal,
    cliente_id
INTO [output-adx-vendas]
FROM [input-eventhub];

-- Alertas: vendas acima de R$3.000 (para monitoramento)
SELECT
    System.Timestamp() AS dt_alerta,
    evento_id,
    produto_nome,
    valor_total,
    cliente_id,
    canal
INTO [output-adls-alertas]
FROM [input-eventhub]
WHERE valor_total > 3000;
```

### Análise no ADX

```kusto
// ─── Vendas dos últimos 30 minutos ────────────────────────────────
VendasStreaming
| where timestamp > ago(30m)
| summarize total=sum(valor_total), qtd=count() by bin(timestamp, 1m)
| render timechart

// ─── Top categorias da última hora ────────────────────────────────
VendasStreaming
| where timestamp > ago(1h)
| summarize total=sum(valor_total), qtd=count() by categoria
| order by total desc
| render barchart

// ─── Mapa de calor: hora do dia × dia da semana ───────────────────
VendasStreaming
| where timestamp > ago(7d)
| summarize vendas=sum(valor_total)
    by hora=hourofday(timestamp), dia=dayofweek(timestamp)
| render heatmap

// ─── Anomaly detection ────────────────────────────────────────────
VendasStreaming
| where timestamp > ago(24h)
| make-series vendas_soma=sum(valor_total) on timestamp
    from ago(24h) to now() step 10m
| extend (anomalias, score, baseline) = series_decompose_anomalies(vendas_soma, 1.5)
| mvexpand timestamp, vendas_soma, anomalias, score, baseline
| where toint(anomalias) != 0
| project timestamp, vendas_soma, score, baseline
```

---

## Aula 7 — Dashboard Power BI Final (~30min)

### Objetivo
Construir o dashboard executivo conectando Power BI ao Synapse e ao ADX.

### Estrutura do Dashboard

**Página 1 — Visão Executiva:**
- Card: Total de Vendas (mês atual)
- Card: Ticket Médio
- Card: Número de Transações
- Gráfico de linha: Evolução mensal de faturamento
- Gráfico de barras: Top 5 categorias

**Página 2 — Análise por Região:**
- Mapa: Faturamento por estado
- Gráfico de barras horizontais: Ranking de regiões
- Tabela: Produto × Região × Faturamento

**Página 3 — Tempo Real (DirectQuery ADX):**
- Gráfico de linha atualizado a cada 5min: Vendas por minuto
- Tabela: Últimas 20 transações
- KPI: Vendas da última hora vs hora anterior

### Conexões Power BI

**Synapse Dedicated Pool (Import Mode):**
```
Data Source: Azure Synapse Analytics
Server: syn-retailbr-projeto.sql.azuresynapse.net
Database: [nome do dedicated pool]
Authentication: Microsoft Account
Tabelas: fct_cotacoes, dim_data, dim_moeda
Refresh: Diário às 06h
```

**ADX (DirectQuery):**
```
Data Source: Azure Data Explorer (Kusto)
Cluster: https://adx-dados-curso.eastus2.kusto.windows.net
Database: db-retailbr
Authentication: Microsoft Account
Tabela: VendasStreaming
Mode: DirectQuery (atualização contínua)
```

---

## Critérios de Avaliação

| Critério | Pontos |
|----------|--------|
| ADLS com 3 camadas criadas e populadas | 15 |
| Pipeline ADF funcionando (com trigger) | 15 |
| Notebook Databricks com transformação raw → analytics | 20 |
| Star schema no Synapse com dados carregados | 15 |
| Simulador publicando eventos no Event Hubs | 10 |
| Job Stream Analytics gerando agregações | 10 |
| Dashboard Power BI com pelo menos 2 páginas | 15 |
| **Total** | **100** |

---

## Como Transformar em Portfólio

### GitHub
```
retailbr-azure-data-platform/
├── README.md                  ← descreva o projeto com prints da arquitetura
├── infrastructure/
│   ├── setup.sh               ← script de criação dos recursos
│   └── terraform/             ← se usar IaC
├── notebooks/
│   ├── 01_raw_to_curated.py
│   └── 02_curated_to_analytics.py
├── functions/
│   └── simulador_vendas_rt.py
├── sql/
│   ├── create_dw_schema.sql
│   └── analytics_queries.sql
├── adf/
│   └── pipeline_definitions/
└── docs/
    ├── arquitetura.svg
    └── screenshots/
```

### LinkedIn
Publique um post com:
- Print do dashboard final
- Link do GitHub
- "O que aprendi" → 3 pontos concretos sobre Azure para dados
- Hashtags: #Azure #DataEngineering #DataLake #Databricks

### Pontos de Storytelling
> "Construí uma plataforma de dados end-to-end no Azure processando X mil eventos/dia, com latência de batch de D-1 e monitoramento em tempo real com latência de 5 minutos."
