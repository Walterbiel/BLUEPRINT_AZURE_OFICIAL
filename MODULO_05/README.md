# Módulo 05 — Azure Synapse Analytics

**Duração:** ~2h | **Posição:** 5 de 7 | **Pré-requisito:** Módulos 02, 03 e 04

> O Synapse é o **Data Warehouse moderno** da arquitetura. Aqui você consome os dados Delta Lake criados pelo Databricks e constrói o star schema para análises e relatórios no Power BI.

---

## 1. Objetivo

Ao final deste módulo você será capaz de:

- Explicar a diferença entre Serverless SQL Pool e Dedicated SQL Pool
- Criar e configurar um **Azure Synapse Workspace** pelo Portal Azure
- Consultar dados no Data Lake diretamente com **OPENROWSET** (Serverless)
- Criar **External Tables** sobre o Delta Lake do Databricks
- Construir um **Data Warehouse** com star schema no Dedicated Pool
- Integrar o Synapse com o Data Factory (M03) e Databricks (M04)
- Conectar o Power BI ao Synapse para visualizações

---

## 2. Arquitetura do Módulo

```mermaid
graph TD
    subgraph Input["📥 Dados de Entrada (M04)"]
        Delta["ADLS analytics/\nDelta Lake\ndim_produto, fct_vendas"]
        Curated["ADLS curated/\nParquet limpos"]
    end

    subgraph SYN["🟣 Azure Synapse — syn-dados-curso"]
        Studio["Synapse Studio\nInterface unificada"]
        Serverless["⚡ Serverless SQL Pool\nConsultas ad-hoc\nOPENROWSET"]
        Dedicated["🏋️ Dedicated SQL Pool\npool-dw-curso\nDW100c"]
        SparkPool["🔴 Spark Pool (opcional)\nIntegração com Databricks"]
    end

    subgraph DW["🏗️ Data Warehouse (Dedicated Pool)"]
        DimProduto["dim_produto\n(REPLICATE)"]
        DimCliente["dim_cliente\n(REPLICATE)"]
        DimData["dim_data\n(REPLICATE)"]
        FctVendas["fct_vendas\n(HASH by sk_data)"]
    end

    subgraph Consumo["📊 Consumo"]
        PBI["Power BI\nDashboards"]
        SQL["Analistas SQL\nDBeaver / Synapse Studio"]
    end

    Delta -->|"OPENROWSET"| Serverless
    Delta -->|"COPY INTO"| Dedicated
    Curated -->|"OPENROWSET"| Serverless
    Dedicated --> DimProduto & DimCliente & DimData & FctVendas
    DimProduto & DimCliente & DimData & FctVendas --> PBI & SQL

    style SYN fill:#742774,color:#fff
    style Input fill:#00bcf2,color:#fff,stroke:#0078d4
    style Consumo fill:#f2c811,color:#000
```

### Como este módulo conecta ao restante do curso

| O que este módulo entrega | Consumido por |
|---------------------------|---------------|
| Synapse Dedicated Pool com star schema | M07 (Functions) via ODBC/JDBC |
| Synapse Serverless com External Tables | Power BI (DirectQuery) |
| Integração com ADF (M03) | Trigger de carga incremental |

---

## 3. Pré-requisitos

**Recursos criados nos módulos anteriores:**
- [ ] Storage Account `stdadoscurso` com `analytics/` contendo tabelas Delta (M04)
- [ ] `analytics/dim_produto/` e `analytics/fct_vendas/` existindo com `_delta_log/` (M04)
- [ ] Key Vault `kv-dados-curso` (M02)
- [ ] ADF `adf-dados-curso` (M03) — para integração de pipeline

**Conta e acesso:**
- [ ] Acesso ao [portal.azure.com](https://portal.azure.com)
- [ ] Role **Contributor** no Resource Group `rg-dados-curso`

**Ferramentas locais:**
- [ ] DBeaver (para conectar no Synapse Dedicated Pool)
- [ ] Power BI Desktop (opcional, para dashboard final)

---

## 4. Passo a Passo — Criação dos Recursos no Portal Azure

### 4.1 Criar o Azure Synapse Workspace

> **Caminho:** Portal Azure → Pesquise "Azure Synapse Analytics" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do workspace | `syn-dados-curso` |
| Região | East US 2 |
| Selecionar Data Lake Storage Gen2 | `stdadoscurso` |
| Nome do sistema de arquivos | `synapse` (novo container — clique em **Criar novo**) |

> O Synapse cria automaticamente um container `synapse` no ADLS para metadados e logs internos.

**Passo 2 — Aba "Segurança":**

| Campo | Valor |
|-------|-------|
| Método de autenticação | Usar ambos: autenticação local e do Microsoft Entra ID |
| Nome de logon do administrador do SQL | `synadmin` |
| Senha | `Synapse@Azure2024!` |

**Passo 3 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~5-7 minutos
3. Clique em **Ir para o recurso**
4. Clique em **Abrir Synapse Studio**

---

### 4.2 Criar o Dedicated SQL Pool

> **Caminho no Synapse Studio:** **Gerenciar** (ícone de chave inglesa) → **Pools de SQL** → **+ Novo**

**Passo 1 — Configurações:**

| Campo | Valor |
|-------|-------|
| Nome do pool de SQL dedicado | `pool-dw-curso` |
| Nível de desempenho | DW100c (o menor disponível — ~$1,51/hora) |

> ⚠️ **Custo:** O Dedicated Pool cobra por hora enquanto está rodando. **Pause** quando não estiver usando.

**Passo 2 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~5 minutos
3. O pool aparecerá listado com status **Online**

**Pausar o pool (para economizar créditos):**
> **Caminho:** Synapse Studio → **Gerenciar** → **Pools de SQL** → `pool-dw-curso` → botão **⏸ Pausar**

> Alternativa via CLI (recomendado para scripts de automação — ganho de produtividade):
> ```bash
> az synapse sql pool pause --name pool-dw-curso --workspace-name syn-dados-curso --resource-group rg-dados-curso
> az synapse sql pool resume --name pool-dw-curso --workspace-name syn-dados-curso --resource-group rg-dados-curso
> ```
> Os botões no Portal fazem a mesma operação, mas a CLI é mais prática em scripts de start/stop programático.

---

### 4.3 Configurar Acesso ao Data Lake

> **Caminho:** Portal Azure → `stdadoscurso` → **Controle de acesso (IAM)** → **+ Adicionar**

Adicione a Managed Identity do Synapse com role **Storage Blob Data Reader**:

1. Selecione **Storage Blob Data Reader** → **Avançar**
2. Em "Membros", selecione **Identidade gerenciada** → **Selecionar membros**
3. Filtre por `syn-dados-curso`
4. Clique em **Revisar + atribuir** duas vezes

---

### 4.4 Consultar Dados com Serverless SQL (OPENROWSET)

> **Caminho no Synapse Studio:** **Desenvolver** (ícone de código `</>`) → **+** → **Script SQL**

Selecione o pool **SQL interno (Serverless)** e execute:

```sql
-- Consultar Parquet diretamente do Data Lake (sem criar tabela)
SELECT TOP 100 *
FROM OPENROWSET(
    BULK 'https://stdadoscurso.dfs.core.windows.net/analytics/fct_vendas/',
    FORMAT = 'DELTA'
) AS [result];
```

**Criar External Table (para reutilização):**

```sql
-- Criar banco de dados para as tabelas externas
CREATE DATABASE IF NOT EXISTS db_analytics;
USE db_analytics;

-- Criar credencial de acesso ao ADLS
CREATE DATABASE SCOPED CREDENTIAL cred_managed_identity
WITH IDENTITY = 'Managed Identity';

-- Criar fonte de dados externa
CREATE EXTERNAL DATA SOURCE ds_adls_analytics
WITH (
    LOCATION = 'https://stdadoscurso.dfs.core.windows.net/analytics/',
    CREDENTIAL = cred_managed_identity
);

-- Criar External Table sobre o Delta Lake
CREATE EXTERNAL TABLE ext_fct_vendas
WITH (
    LOCATION = 'fct_vendas/',
    DATA_SOURCE = ds_adls_analytics,
    FILE_FORMAT = DELTA
)
AS SELECT * FROM OPENROWSET(
    BULK 'fct_vendas/',
    DATA_SOURCE = 'ds_adls_analytics',
    FORMAT = 'DELTA'
) AS [r];
```

---

### 4.5 Criar o Star Schema no Dedicated Pool

> **Caminho no Synapse Studio:** **Desenvolver** → **Script SQL** → selecione pool `pool-dw-curso`

Execute o script `sql/02_criar_dw_star_schema.sql` da pasta deste módulo. O script cria:

- **dim_produto** (DISTRIBUTION = REPLICATE — tabela pequena)
- **dim_cliente** (DISTRIBUTION = REPLICATE)
- **dim_data** (DISTRIBUTION = REPLICATE)
- **fct_vendas** (DISTRIBUTION = HASH por `sk_data`)

**Carregar dados com COPY INTO:**

```sql
-- Carregar dim_produto do ADLS
COPY INTO dim_produto
FROM 'https://stdadoscurso.dfs.core.windows.net/analytics/dim_produto/'
WITH (
    FILE_TYPE = 'PARQUET',
    CREDENTIAL = (IDENTITY = 'Managed Identity')
);

-- Verificar carga
SELECT COUNT(*) AS total_produtos FROM dim_produto;
```

---

## 5. Configurações Azure — Permissões (IAM)

| Recurso | Principal | Role | Finalidade |
|---------|-----------|------|------------|
| `stdadoscurso` | Managed Identity `syn-dados-curso` | Storage Blob Data Reader | Synapse lê dados do lake |
| `stdadoscurso/synapse` | Managed Identity `syn-dados-curso` | Storage Blob Data Contributor | Synapse grava metadados |
| `kv-dados-curso` | Managed Identity `syn-dados-curso` | Key Vault Secrets User | Leitura de credenciais |

---

## 6. Conexões Necessárias

### DBeaver → Synapse Dedicated Pool

1. Abra o DBeaver → **Nova Conexão** → **SQL Server**
2. Preencha:
   - **Host:** `syn-dados-curso.sql.azuresynapse.net`
   - **Database:** `pool-dw-curso`
   - **Authentication:** Database Native Auth
   - **Username:** `synadmin`
   - **Password:** `Synapse@Azure2024!`
3. Clique em **Testar Conexão** → **Finalizar**

### Power BI → Synapse

1. Abra o Power BI Desktop
2. **Obter dados** → **Azure** → **Azure Synapse Analytics SQL**
3. Server: `syn-dados-curso.sql.azuresynapse.net`
4. Database: `pool-dw-curso`
5. Mode: **Import** (para atualização agendada) ou **DirectQuery** (tempo real)

### ADF → Synapse (para pipeline integrado)

No ADF Studio, crie um novo Linked Service:
- Tipo: **Azure Synapse Analytics**
- Authentication: Managed Identity
- Server: `syn-dados-curso.sql.azuresynapse.net`
- Database: `pool-dw-curso`

---

## 7. Validação

Ao final da configuração, você deve conseguir:

- [ ] Abrir o Synapse Studio e ver o pool `pool-dw-curso` com status **Online**
- [ ] Executar o OPENROWSET no Serverless e retornar dados do Delta Lake sem erros
- [ ] Conectar o DBeaver no Dedicated Pool e executar `SELECT COUNT(*) FROM fct_vendas`
- [ ] Ver as tabelas `dim_produto`, `dim_cliente`, `dim_data`, `fct_vendas` no DBeaver
- [ ] Executar a query analítica abaixo no DBeaver sem erros:

```sql
SELECT
    p.nm_produto,
    p.ds_categoria,
    SUM(f.vl_total) AS total_vendido,
    COUNT(*) AS qtd_pedidos
FROM fct_vendas f
JOIN dim_produto p ON f.sk_produto = p.sk_produto
GROUP BY p.nm_produto, p.ds_categoria
ORDER BY total_vendido DESC;
```

---

## 8. Resultado Esperado

Ao final deste módulo:

```
syn-dados-curso (Synapse Workspace)
├── Serverless SQL Pool (Built-in)
│   └── db_analytics
│       ├── ext_fct_vendas     ← External Table sobre Delta Lake
│       ├── ext_dim_produto
│       └── ext_dim_cliente
└── Dedicated SQL Pool: pool-dw-curso (DW100c)
    ├── dim_produto            ← REPLICATE, 20 linhas
    ├── dim_cliente            ← REPLICATE, 100 linhas
    ├── dim_data               ← REPLICATE, 365 linhas (ano 2024)
    └── fct_vendas             ← HASH by sk_data, 500+ linhas
```

---

## 9. Datasets de Exemplo — Scripts SQL

Os scripts abaixo estão na pasta `sql/` deste módulo.

| Arquivo | Descrição | Executar em |
|---------|-----------|-------------|
| `01_serverless_queries.sql` | OPENROWSET e External Tables | Synapse Studio — Serverless Pool |
| `02_criar_dw_star_schema.sql` | DDL do star schema + COPY INTO | Synapse Studio — Dedicated Pool `pool-dw-curso` |

**Como executar no Synapse Studio:**
1. Synapse Studio → **Desenvolver** → **+** → **Script SQL**
2. No canto superior direito, selecione o pool correto (**SQL interno** ou `pool-dw-curso`)
3. Cole o script → **Executar** (botão play) ou `Ctrl + Shift + Enter`

---

## 10. Próximos Passos

- **Módulo 06 — ADX e IoT Hub:** processa eventos em tempo real em paralelo com o fluxo batch do Synapse
- **Módulo 07 — Functions e APIs:** expõe dados do Synapse via endpoints REST
- **Projeto Final:** Power BI conecta ao Synapse Dedicated Pool para o dashboard gerencial
- **Exercícios:** consulte `exercicios.md` para praticar OPENROWSET, modelagem dimensional e otimização
- **Referência Microsoft:** [Synapse Analytics](https://learn.microsoft.com/azure/synapse-analytics/overview-what-is) | [Dedicated SQL Pool](https://learn.microsoft.com/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-overview-what-is)
