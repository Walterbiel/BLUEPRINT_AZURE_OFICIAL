# Módulo 04 — Azure Databricks e Apache Spark

**Duração:** ~2h 30min | **Posição:** 4 de 7 | **Pré-requisito:** Módulos 02 e 03

> O Databricks é o **motor de processamento** da arquitetura. Aqui você transforma dados brutos em Delta Lake — o formato consumido pelo Synapse (M05) e exposto via APIs (M07).

---

## 1. Objetivo

Ao final deste módulo você será capaz de:

- Explicar processamento distribuído com Apache Spark e por que ele supera o Pandas para grandes volumes
- Criar e configurar um **Azure Databricks Workspace** pelo Portal Azure
- Criar clusters Spark e navegar pelo Databricks UI
- Ler, transformar e escrever dados com **PySpark**
- Criar tabelas **Delta Lake** com ACID, Time Travel e MERGE
- Integrar o Databricks com o Data Lake criado no M02
- Criar **Workflows** agendados para orquestração interna

---

## 2. Arquitetura do Módulo

```mermaid
graph TD
    subgraph Input["📥 Dados de Entrada (M02 + M03)"]
        RawCSV["ADLS raw/\nCSV e JSON\n(ingeridos pelo ADF)"]
    end

    subgraph DBW["🔴 Azure Databricks — dbw-dados-curso"]
        Cluster["⚙️ Cluster Spark\nAll-Purpose ou Job Cluster"]
        NB1["📓 01_raw_to_curated.py\nLimpeza e tipagem"]
        NB2["📓 02_curated_to_analytics.py\nModelagem Star Schema"]
        NB3["📓 03_delta_operations.py\nMERGE, Time Travel, OPTIMIZE"]
        WF["⏱️ Workflow\nOrquestração dos notebooks"]
    end

    subgraph Output["📤 Saída — ADLS stdadoscurso"]
        Curated["curated/\nParquet limpo\nparticionado por data"]
        Analytics["analytics/\nDelta Lake\ndim_produto, fct_vendas"]
    end

    RawCSV -->|"spark.read.csv()"| Cluster
    Cluster --> NB1 --> Curated
    Cluster --> NB2 --> Analytics
    WF -->|"orquestra"| NB1 & NB2 & NB3

    style DBW fill:#ff3621,color:#fff
    style Input fill:#00bcf2,color:#fff,stroke:#0078d4
    style Output fill:#27ae60,color:#fff
```

### Como este módulo conecta ao restante do curso

| O que este módulo entrega | Consumido por |
|---------------------------|---------------|
| `curated/` — Parquet limpos e tipados | Synapse Serverless (M05) |
| `analytics/` — Delta Lake com star schema | Synapse Dedicated Pool (M05) |
| Tabelas registradas no Databricks SQL | Functions (M07) via JDBC |

---

## 3. Pré-requisitos

**Recursos criados nos módulos anteriores:**
- [ ] Storage Account `stdadoscurso` com containers `raw`, `curated`, `analytics` (M02)
- [ ] Dados em `raw/` ingeridos pelo ADF (M03) ou carregados manualmente (M02)
- [ ] Key Vault `kv-dados-curso` com segredos de acesso (M02)

**Conta e acesso:**
- [ ] Acesso ao [portal.azure.com](https://portal.azure.com)
- [ ] Role **Contributor** no Resource Group `rg-dados-curso`

**Ferramentas locais:**
- [ ] Python 3.9+ (para desenvolvimento local opcional)
- [ ] VS Code com extensão **Databricks** (para sincronizar notebooks)

---

## 4. Passo a Passo — Criação dos Recursos no Portal Azure

### 4.1 Criar o Azure Databricks Workspace

> **Caminho:** Portal Azure → Pesquise "Azure Databricks" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do workspace | `dbw-dados-curso` |
| Região | East US 2 |
| Tipo de preço | Premium (necessário para Unity Catalog e RBAC avançado) |

> ⚠️ O tier **Premium** é necessário para as funcionalidades de Delta Lake avançado usadas neste curso. Ele está incluído nos créditos do free tier.

**Passo 2 — Aba "Rede" (padrão):**
Deixe as configurações padrão (sem VNet injection para o curso).

**Passo 3 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~5 minutos (criação do workspace + VNet dedicada)
3. Clique em **Ir para o recurso**
4. Clique em **Abrir Workspace** (botão azul)

---

### 4.2 Criar um Cluster Spark no Databricks UI

> **Caminho no Databricks UI:** **Computação** (ícone de raio ⚡) → **Criar computação**

**Passo 1 — Configurações do cluster:**

| Campo | Valor |
|-------|-------|
| Nome do cluster | `cluster-curso-dados` |
| Modo do cluster | Nó único (Single Node) — para aprendizado |
| Política | Unrestricted |
| Databricks Runtime | 14.3 LTS (com Apache Spark 3.5.0, Scala 2.12) |
| Tipo de nó | Standard_DS3_v2 (28 GB RAM, 4 núcleos) |
| Encerramento automático | 30 minutos (evita cobrança desnecessária) |

**Passo 2 — Criar:**
Clique em **Criar computação** → aguarde ~5 minutos até o status mudar para **Em execução** (ícone verde).

> 💡 O cluster em modo Nó único usa 1 driver sem workers — suficiente para aprendizado. Em produção, use clusters com múltiplos workers para distribuição real.

---

### 4.3 Configurar Acesso ao Data Lake (ADLS)

O Databricks precisa de permissão para acessar o Storage Account `stdadoscurso`.

**Opção recomendada: Managed Identity via Unity Catalog (Premium)**

> **Caminho:** Portal Azure → `stdadoscurso` → **Controle de acesso (IAM)** → **+ Adicionar** → **Adicionar atribuição de função**

1. Selecione a role **Storage Blob Data Contributor**
2. Em "Membros", selecione **Identidade gerenciada**
3. Selecione o Managed Identity associado ao workspace Databricks: `dbw-dados-curso`
4. Clique em **Revisar + atribuir** duas vezes

**Configurar acesso nos notebooks via variáveis de ambiente:**

No Databricks UI → **Computação** → selecione o cluster → **Configuração avançada** → **Variáveis de ambiente**:

```
STORAGE_ACCOUNT_NAME=stdadoscurso
```

---

### 4.4 Criar e Executar os Notebooks

> **Caminho no Databricks UI:** **Workspace** → Clique na pasta do seu usuário → **Criar** → **Notebook**

**Criar o Notebook 01 — Raw to Curated:**

| Campo | Valor |
|-------|-------|
| Nome | `01_raw_to_curated` |
| Linguagem padrão | Python |
| Cluster | `cluster-curso-dados` |

Cole o código do arquivo `notebooks/01_pyspark_fundamentos.py` da pasta deste módulo.

**Criar o Notebook 02 — Delta Lake:**

| Campo | Valor |
|-------|-------|
| Nome | `02_delta_lake` |
| Linguagem padrão | Python |
| Cluster | `cluster-curso-dados` |

Cole o código do arquivo `notebooks/02_delta_lake.py` da pasta deste módulo.

---

### 4.5 Criar um Workflow (Orquestração)

> **Caminho no Databricks UI:** **Fluxos de trabalho** (ícone de relógio ⏱️) → **Criar trabalho**

1. Preencha o nome do trabalho: `wf_pipeline_vendas`
2. Configure as tarefas em sequência:

| Tarefa | Notebook | Depende de |
|--------|----------|------------|
| `raw_to_curated` | `01_raw_to_curated` | — |
| `delta_operations` | `02_delta_lake` | `raw_to_curated` |

3. Para cada tarefa, selecione o cluster `cluster-curso-dados`
4. Configure o agendamento: **Adicionar um gatilho** → **Agendado** → todos os dias às 07:30 UTC
5. Clique em **Criar**

---

## 5. Configurações Azure — Permissões (IAM)

| Recurso | Principal | Role | Finalidade |
|---------|-----------|------|------------|
| `stdadoscurso` | Managed Identity `dbw-dados-curso` | Storage Blob Data Contributor | Databricks lê `raw/` e escreve em `curated/` e `analytics/` |
| `kv-dados-curso` | Managed Identity `dbw-dados-curso` | Key Vault Secrets User | Leitura de credenciais nos notebooks |

---

## 6. Conexões Necessárias

### Databricks → ADLS Gen2 (nos notebooks PySpark)

```python
# Configurar acesso ao ADLS no notebook
storage_account = "stdadoscurso"
container = "raw"

spark.conf.set(
    f"fs.azure.account.auth.type.{storage_account}.dfs.core.windows.net",
    "OAuth"
)
spark.conf.set(
    f"fs.azure.account.oauth.provider.type.{storage_account}.dfs.core.windows.net",
    "org.apache.hadoop.fs.azurebfs.oauth2.MsiTokenProvider"
)

# Agora você pode ler diretamente
df = spark.read.csv(
    f"abfss://{container}@{storage_account}.dfs.core.windows.net/fonte=sql/vendas/",
    header=True,
    inferSchema=True
)
```

### Databricks → Key Vault (usando Databricks Secret Scope)

> **Caminho:** `https://<seu-workspace>.azuredatabricks.net/#secrets/createScope`

1. Acesse a URL acima no navegador (substitua pelo URL do seu workspace)
2. Preencha:
   - **Nome do escopo:** `kv-scope`
   - **DNS do Key Vault:** `https://kv-dados-curso.vault.azure.net/`
   - **ID do recurso:** (copiado do Key Vault → Propriedades → ID do recurso)
3. Clique em **Criar**

Nos notebooks, use:
```python
client_secret = dbutils.secrets.get(scope="kv-scope", key="sp-client-secret")
```

---

## 7. Validação

Ao final da configuração, você deve conseguir:

- [ ] Abrir o Databricks UI e ver o cluster `cluster-curso-dados` com status **Em execução** (verde)
- [ ] Abrir o Notebook `01_raw_to_curated` e executar a célula de leitura do ADLS sem erros
- [ ] Ver um DataFrame com os dados de `raw/fonte=sql/vendas/` no output do notebook
- [ ] Executar o notebook completo e verificar os arquivos gerados em `curated/vendas/`
- [ ] Executar o Notebook `02_delta_lake` e verificar a tabela Delta em `analytics/fct_vendas/`
- [ ] Navegar em: Portal → `stdadoscurso` → `analytics` → deve conter pasta `fct_vendas/` com `_delta_log/`

**Como verificar o Delta Lake no Portal:**
Storage Account `stdadoscurso` → **Contêineres** → `analytics` → `fct_vendas` → deve conter a pasta `_delta_log` (indica que é uma tabela Delta válida).

---

## 8. Resultado Esperado

Ao final deste módulo:

```
dbw-dados-curso (Databricks Workspace)
├── Cluster: cluster-curso-dados (Spark 3.5, Single Node)
├── Notebooks/
│   ├── 01_raw_to_curated      ← raw/ → curated/ (Parquet)
│   ├── 02_delta_lake          ← curated/ → analytics/ (Delta)
│   └── 03_pipeline_completo   ← pipeline end-to-end
└── Workflows/
    └── wf_pipeline_vendas     ← orquestra 01 → 02 às 07:30 UTC

stdadoscurso/
├── curated/vendas/
│   └── ano=2024/mes=01/
│       └── part-00000-xxx.parquet  ← dados limpos e tipados
└── analytics/
    ├── dim_produto/
    │   ├── _delta_log/
    │   └── part-00000-xxx.parquet
    └── fct_vendas/
        ├── _delta_log/
        └── part-00000-xxx.parquet  ← Delta Lake pronto para Synapse
```

---

## 9. Datasets de Exemplo — Notebooks

Os notebooks abaixo estão na pasta `notebooks/` deste módulo e devem ser importados no Databricks.

| Arquivo | Descrição | O que cobre |
|---------|-----------|-------------|
| `01_pyspark_fundamentos.py` | Raw → Curated com PySpark | Leitura CSV, filter, groupBy, escrita Parquet |
| `02_delta_lake.py` | Curated → Analytics com Delta | MERGE, Time Travel, OPTIMIZE, ZORDER |
| `03_pipeline_vendas_completo.py` | Pipeline end-to-end completo | Raw → dim_produto + fct_vendas em Delta |

**Como importar notebooks no Databricks:**
1. Databricks UI → **Workspace** → pasta do seu usuário
2. Clique nos três pontos `...` → **Importar**
3. Selecione **Arquivo** → faça upload do arquivo `.py`
4. O notebook aparecerá na pasta com o nome do arquivo

---

## 10. Próximos Passos

- **Módulo 05 — Synapse Analytics:** lê as tabelas Delta de `analytics/` via OPENROWSET e COPY INTO para construir o Data Warehouse
- **Módulo 07 — Functions:** pode consultar tabelas Databricks SQL via JDBC para expor dados em APIs
- **Exercícios:** consulte `exercicios.md` para praticar window functions, MERGE upsert e otimização de cluster
- **Referência Microsoft:** [O que é Azure Databricks?](https://learn.microsoft.com/azure/databricks/introduction/) | [Delta Lake](https://learn.microsoft.com/azure/databricks/delta/)
