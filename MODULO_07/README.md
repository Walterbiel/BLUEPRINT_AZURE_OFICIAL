# Módulo 07 — Azure Functions e APIs para Dados

**Duração:** ~1h 30min | **Posição:** 7 de 7 | **Pré-requisito:** Módulos 02, 05 e 06

> Neste módulo você cria a **camada de API** da plataforma de dados — endpoints REST que expõem dados do Synapse e do ADX para aplicações, dashboards e integrações externas.

---

## 1. Objetivo

Ao final deste módulo você será capaz de:

- Explicar o modelo serverless e as vantagens do Azure Functions para dados
- Criar um **Azure Function App** pelo Portal Azure
- Desenvolver funções com diferentes triggers: **HTTP**, **Timer**, **Blob** e **Event Hub**
- Criar uma **API REST** que consulta o Synapse e o ADX
- Fazer o **deploy** das funções pelo VS Code (extensão Azure Functions)
- Configurar **Application Insights** para monitoramento
- Implementar autenticação básica com **Managed Identity**

---

## 2. Arquitetura do Módulo

```mermaid
graph TD
    subgraph Triggers["⚡ Triggers (Eventos de Ativação)"]
        HTTP["🌐 HTTP Trigger\nRequisição REST"]
        Timer["⏰ Timer Trigger\nCron: 0 6 * * *"]
        Blob["📄 Blob Trigger\nNovo arquivo no ADLS"]
        EvHub["📨 Event Hub Trigger\nNovo evento no stream"]
    end

    subgraph FuncApp["🔵 Azure Functions — funcapp-pipeline-curso"]
        F1["fn_api_vendas\nGET /api/vendas?mes=01"]
        F2["fn_ingestao_agendada\nPull API diário às 06h"]
        F3["fn_processar_arquivo\nValidar + mover CSV"]
        F4["fn_consumir_evento\nEnriquecer + salvar telemetria"]
    end

    subgraph Fontes["📦 Fontes de Dados"]
        Synapse["🟣 Synapse Dedicated Pool\npool-dw-curso"]
        ADX["🔍 Azure Data Explorer\nadx-dados-curso"]
        ADLS["📦 ADLS raw/"]
        EvH_Src["📨 Event Hubs\nevh-sensores"]
    end

    subgraph Clientes["👥 Consumidores da API"]
        PBI["Power BI\nDashboards"]
        AppWeb["Aplicação Web/Mobile"]
        IntExt["Integração Externa"]
    end

    HTTP --> F1
    Timer --> F2
    Blob --> F3
    EvHub --> F4

    Synapse --> F1
    ADX --> F1
    F2 --> ADLS
    ADLS --> F3
    EvH_Src --> F4

    F1 --> PBI & AppWeb & IntExt

    style FuncApp fill:#0070c0,color:#fff
    style Synapse fill:#742774,color:#fff
    style ADX fill:#e74c3c,color:#fff
```

### Como este módulo conecta ao restante do curso

| O que este módulo entrega | Consumido por |
|---------------------------|---------------|
| API REST `GET /api/vendas` | Projeto Final — aplicações e dashboards |
| API REST `GET /api/telemetria` | Projeto Final — monitoramento IoT |
| Função de ingestão agendada | Substitui ou complementa pipelines ADF (M03) |

---

## 3. Pré-requisitos

**Recursos criados nos módulos anteriores:**
- [ ] Synapse Workspace `syn-dados-curso` com pool `pool-dw-curso` e tabela `fct_vendas` (M05)
- [ ] ADX cluster `adxdadoscurso` com banco `telemetria` e tabela `sensores` (M06)
- [ ] Storage Account `stdadoscurso` com container `raw` (M02)
- [ ] Key Vault `kv-dados-curso` com segredos de conexão (M02)

**Ferramentas locais:**
- [ ] VS Code com extensão **Azure Functions** instalada
- [ ] **Azure Functions Core Tools** v4: `npm install -g azure-functions-core-tools@4 --unsafe-perm true`
- [ ] Python 3.9+ com pacotes: `pip install azure-functions pyodbc azure-kusto-data azure-identity`

---

## 4. Passo a Passo — Criação dos Recursos no Portal Azure

### 4.1 Criar o Function App

> **Caminho:** Portal Azure → Pesquise "Function App" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do aplicativo de funções | `funcapp-pipeline-curso` |
| Publicar | Código |
| Pilha de runtime | Python |
| Versão | 3.11 |
| Região | East US 2 |
| Sistema operacional | Linux |

**Passo 2 — Aba "Hospedagem":**

| Campo | Valor |
|-------|-------|
| Conta de armazenamento | Criar nova — `stfuncappcurso` |
| Plano | Consumo (Serverless) |

> O plano **Consumo** cobra por execução e tempo de execução. O free tier inclui 1 milhão de execuções/mês — mais que suficiente para o curso.

**Passo 3 — Aba "Monitoramento":**

| Campo | Valor |
|-------|-------|
| Habilitar o Application Insights | Sim |
| Application Insights | Criar novo — `appi-funcapp-curso` |

**Passo 4 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~2 minutos
3. Clique em **Ir para o recurso**

---

### 4.2 Habilitar Managed Identity no Function App

> **Caminho:** Function App `funcapp-pipeline-curso` → **Identidade** (em "Configurações")

1. Na aba **Sistema atribuído**, alterne para **Ativado**
2. Clique em **Salvar** → **Sim**
3. Copie o **ID do objeto (entidade de serviço)** — você precisará para configurar IAM

**Dar permissão ao Function App:**

| Recurso | Role a adicionar |
|---------|-----------------|
| `stdadoscurso` | Storage Blob Data Reader |
| `kv-dados-curso` | Key Vault Secrets User |

Repita para cada recurso: **IAM** → **+ Adicionar** → **Adicionar atribuição de função** → selecione a role → selecione a Managed Identity `funcapp-pipeline-curso`.

---

### 4.3 Criar o Projeto Localmente com VS Code

**Passo 1 — Abrir VS Code e criar projeto:**
1. Pressione `Ctrl + Shift + P` → **Azure Functions: Create New Project**
2. Selecione uma pasta vazia (ex: `C:\projetos\funcapp-pipeline-curso`)
3. Selecione linguagem: **Python**
4. Selecione modelo de programação: **V2** (recomendado)
5. Selecione template para a primeira função: **HTTP trigger**
6. Nome da função: `fn_api_vendas`
7. Nível de autorização: **Function**

**Passo 2 — Estrutura do projeto gerado:**

```
funcapp-pipeline-curso/
├── function_app.py       ← definição das funções (V2 usa 1 arquivo)
├── host.json             ← configurações globais do app
├── local.settings.json   ← variáveis de ambiente locais (não commitar)
└── requirements.txt      ← dependências Python
```

**Passo 3 — Adicionar dependências ao `requirements.txt`:**

```
azure-functions
pyodbc
azure-kusto-data
azure-identity
azure-keyvault-secrets
```

**Passo 4 — Configurar `local.settings.json`:**

```json
{
  "IsEncrypted": false,
  "Values": {
    "AzureWebJobsStorage": "DefaultEndpointsProtocol=https;AccountName=stdadoscurso;...",
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "SYNAPSE_SERVER": "syn-dados-curso.sql.azuresynapse.net",
    "SYNAPSE_DATABASE": "pool-dw-curso",
    "SYNAPSE_USER": "synadmin",
    "SYNAPSE_PASSWORD": "Synapse@Azure2024!",
    "ADX_CLUSTER": "https://adxdadoscurso.eastus2.kusto.windows.net",
    "ADX_DATABASE": "telemetria"
  }
}
```

---

### 4.4 Implementar as Funções

Substitua o conteúdo de `function_app.py` com o código dos arquivos da pasta `funcoes/` deste módulo.

**Função 1 — API de Vendas (HTTP Trigger):**

O arquivo `funcoes/api_dados/__init__.py` contém:
- Endpoint: `GET /api/vendas?mes=01&ano=2024`
- Consulta o Synapse Dedicated Pool
- Retorna JSON com dados de vendas

**Função 2 — Ingestão Agendada (Timer Trigger):**

O arquivo `funcoes/ingestao_http/__init__.py` contém:
- Cron: `0 6 * * *` (todo dia às 06h UTC)
- Chama API externa e salva resultado em `raw/`

**Testar localmente:**

```bash
# No terminal do VS Code, dentro da pasta do projeto
func start
```

O terminal mostrará as URLs locais:
```
fn_api_vendas: [GET,POST] http://localhost:7071/api/vendas
```

Teste no navegador ou Postman: `http://localhost:7071/api/vendas?mes=01`

---

### 4.5 Deploy para o Azure via VS Code

> **Caminho VS Code:** Barra lateral **Azure** (ícone A) → **Function App** → clique com botão direito em `funcapp-pipeline-curso` → **Deploy to Function App**

**Passo 1 — Selecionar o Function App:**
O VS Code detectará automaticamente o `funcapp-pipeline-curso` na sua assinatura.

**Passo 2 — Confirmar o deploy:**
Clique em **Deploy** na caixa de diálogo. O VS Code fará o upload do código e instalará as dependências.

**Passo 3 — Verificar no Portal:**
1. Portal Azure → `funcapp-pipeline-curso` → **Funções**
2. Você deve ver `fn_api_vendas` e demais funções listadas

**Passo 4 — Configurar Application Settings no Portal:**
> **Caminho:** Function App → **Configuração** → **Configurações do aplicativo** → **+ Nova configuração do aplicativo**

Adicione cada variável do `local.settings.json` como Application Setting no Portal (exceto `AzureWebJobsStorage` que já é criado automaticamente).

---

## 5. Configurações Azure — Permissões (IAM)

| Recurso | Principal | Role | Finalidade |
|---------|-----------|------|------------|
| `stdadoscurso` | Managed Identity `funcapp-pipeline-curso` | Storage Blob Data Reader | Function lê arquivos do lake |
| `kv-dados-curso` | Managed Identity `funcapp-pipeline-curso` | Key Vault Secrets User | Function lê segredos |
| `adxdadoscurso` | Managed Identity `funcapp-pipeline-curso` | Viewer | Function consulta ADX via KQL |

---

## 6. Conexões Necessárias

### Function App → Synapse (via pyodbc)

```python
import pyodbc
import os

def get_synapse_connection():
    server = os.environ["SYNAPSE_SERVER"]
    database = os.environ["SYNAPSE_DATABASE"]
    conn_str = (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"Authentication=ActiveDirectoryMsi;"
        f"Encrypt=yes;"
    )
    return pyodbc.connect(conn_str)
```

### Function App → ADX (via azure-kusto-data)

```python
from azure.kusto.data import KustoClient, KustoConnectionStringBuilder
from azure.identity import ManagedIdentityCredential
import os

def get_adx_client():
    cluster = os.environ["ADX_CLUSTER"]
    credential = ManagedIdentityCredential()
    kcsb = KustoConnectionStringBuilder.with_azure_token_credential(cluster, credential)
    return KustoClient(kcsb)
```

---

## 7. Validação

Ao final da configuração, você deve conseguir:

- [ ] Ver o Function App `funcapp-pipeline-curso` no Portal com status **Em execução**
- [ ] Abrir o Function App → **Funções** → ver `fn_api_vendas` listada
- [ ] Clicar em `fn_api_vendas` → **Obter URL da função** → acessar a URL no navegador
- [ ] A URL deve retornar um JSON com dados de vendas do Synapse
- [ ] No Application Insights `appi-funcapp-curso`: **Mapa do aplicativo** → ver chamadas para Synapse
- [ ] Verificar logs em tempo real: Function App → **Log stream** → deve mostrar execuções ao chamar a API

**URL de teste (substitua pelo URL da sua função):**
```
https://funcapp-pipeline-curso.azurewebsites.net/api/vendas?mes=01&code=<function-key>
```

---

## 8. Resultado Esperado

Ao final deste módulo:

```
funcapp-pipeline-curso (Function App)
├── Runtime: Python 3.11, Plano Consumo
├── Funções:
│   ├── fn_api_vendas      ← GET /api/vendas?mes=01  → Synapse
│   ├── fn_api_telemetria  ← GET /api/telemetria     → ADX
│   ├── fn_ingestao_diaria ← Timer: 06h UTC          → ADLS raw/
│   └── fn_processar_csv   ← Blob trigger            → ADLS curated/
├── Application Insights: appi-funcapp-curso
└── Managed Identity: habilitada

APIs disponíveis:
GET /api/vendas?mes={MM}&ano={YYYY}    → dados do Synapse Dedicated Pool
GET /api/telemetria?horas={N}          → últimas N horas do ADX
GET /api/produtos                       → catálogo do Azure SQL
```

---

## 9. Datasets de Exemplo — Código das Funções

Os arquivos abaixo estão na pasta `funcoes/` deste módulo.

| Arquivo | Função | Trigger |
|---------|--------|---------|
| `api_dados/__init__.py` | `fn_api_vendas` — consulta Synapse | HTTP GET |
| `ingestao_http/__init__.py` | `fn_ingestao_diaria` — pull API | Timer 06h |
| `function_app.py` | Arquivo principal com todas as funções (V2) | — |
| `requirements.txt` | Dependências Python | — |

**Como importar o projeto no VS Code:**
1. Abra o VS Code na pasta `funcoes/`
2. Pressione `Ctrl + Shift + P` → **Azure Functions: Initialize Project for Use with VS Code**
3. O VS Code detectará o projeto e configurará o ambiente

---

## 10. Próximos Passos

- **Projeto Final:** as APIs criadas aqui são consumidas por dashboards e pela arquitetura completa de dados
- **Bônus — Docker na Azure:** containerizar as funções com Docker + Azure Container Registry
- **Bônus — Terraform na Azure:** provisionar o Function App via Infrastructure as Code
- **Exercícios:** consulte `exercicios.md` para praticar autenticação com Key Vault, paginação de API e monitoramento
- **Referência Microsoft:** [Azure Functions Python](https://learn.microsoft.com/azure/azure-functions/functions-reference-python) | [HTTP Trigger](https://learn.microsoft.com/azure/azure-functions/functions-bindings-http-webhook-trigger)
