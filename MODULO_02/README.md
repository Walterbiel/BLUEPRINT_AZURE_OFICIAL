# Módulo 02 — Armazenamento na Azure

**Duração:** ~2h | **Posição:** 2 de 7 | **Pré-requisito:** Módulo 01

> Este módulo cria a fundação do ambiente de dados do curso. O **Azure Data Lake** criado aqui será consumido pelo ADF (M03), Databricks (M04) e Synapse (M05).

---

## 1. Objetivo

Ao final deste módulo você será capaz de:

- Explicar a diferença entre Data Lake, Data Warehouse e Lakehouse e quando usar cada um
- Criar e configurar um **Azure Data Lake Storage Gen2** com as camadas `raw`, `curated` e `analytics`
- Criar um **Azure SQL Database** para armazenamento relacional
- Criar um **Cosmos DB** para cenários NoSQL
- Configurar **segurança e controle de acesso** com Managed Identity, SAS tokens e Key Vault
- Fazer upload de arquivos e consultar dados via Portal e Python SDK

---

## 2. Arquitetura do Módulo

```mermaid
graph TD
    Portal["🌐 Portal Azure\nportal.azure.com"] --> ADLS
    Portal --> SQL
    Portal --> Cosmos
    Portal --> KV

    subgraph Armazenamento["Recursos Criados Neste Módulo — rg-dados-curso"]
        ADLS["📦 Azure Data Lake Gen2\nstdadoscurso\nHierarchical Namespace = ON"]
        SQL["🗄️ Azure SQL Database\nsql-server-dados-curso\ndb-vendas"]
        Cosmos["🌍 Cosmos DB\ncosmos-dados-curso\nAPI NoSQL"]
        KV["🔑 Key Vault\nkv-dados-curso\nSegredos e certificados"]
    end

    ADLS --> Raw["container: raw\n📁 dados brutos"]
    ADLS --> Curated["container: curated\n📁 dados limpos"]
    ADLS --> Analytics["container: analytics\n📁 dados modelados"]

    SQL --> TbVendas["Tabela: vendas"]
    SQL --> TbProdutos["Tabela: produtos"]
    SQL --> TbClientes["Tabela: clientes"]

    style Portal fill:#0078d4,color:#fff
    style Armazenamento fill:#f0f8ff,stroke:#0078d4
    style ADLS fill:#00bcf2,color:#fff
    style SQL fill:#cc2e2e,color:#fff
    style Cosmos fill:#4caf50,color:#fff
    style KV fill:#ff9800,color:#fff
```

### Como este módulo se conecta ao restante do curso

| Módulo | O que consome daqui |
|--------|---------------------|
| **M03 — Data Factory** | Lê de `db-vendas` e escreve em `raw/` |
| **M04 — Databricks** | Lê de `raw/`, escreve em `curated/` e `analytics/` em Delta Lake |
| **M05 — Synapse** | Lê de `analytics/` via OPENROWSET e COPY INTO |
| **M06 — Streaming** | Escreve em `raw/streaming/` |
| **M07 — Functions** | Lê de `raw/` e `analytics/` para expor APIs |

---

## 3. Pré-requisitos

**Conta e acesso:**
- [ ] Conta Azure ativa (o tier gratuito cobre este módulo)
- [ ] Acesso ao [portal.azure.com](https://portal.azure.com)

**Recursos criados no Módulo 01:**
- [ ] Resource Group `rg-dados-curso` na região **East US 2**
- [ ] Sua conta com role **Contributor** no Resource Group

**Ferramentas locais:**
- [ ] Python 3.9+ instalado
- [ ] DBeaver (para conectar no Azure SQL)
- [ ] VS Code com extensão **Azure Storage Explorer** (opcional, facilita navegação)

---

## 4. Passo a Passo — Criação dos Recursos no Portal Azure

### 4.1 Criar o Azure Data Lake Storage Gen2

> **Caminho:** Portal Azure → Pesquise "Storage accounts" → **+ Criar**

**Passo 1 — Acessar o serviço:**
1. Acesse [portal.azure.com](https://portal.azure.com)
2. Na barra de pesquisa superior, digite **Storage accounts** e selecione o resultado
3. Clique no botão **+ Criar** no canto superior esquerdo

**Passo 2 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome da conta de armazenamento | `stdadoscurso` |
| Região | East US 2 |
| Desempenho | Standard |
| Redundância | LRS (Armazenamento com redundância local) |

> ⚠️ O nome do Storage Account é **global e único** no Azure. Se `stdadoscurso` já existir, adicione um sufixo numérico (ex: `stdadoscurso01`).

**Passo 3 — Aba "Avançado" (habilitar Data Lake Gen2):**
1. Clique na aba **Avançado**
2. Em **Data Lake Storage Gen2**, marque ✅ **Habilitar namespace hierárquico**

> Este é o passo que transforma um Blob Storage comum em ADLS Gen2. Sem ele, você não terá as funcionalidades de diretório e ACL por pasta.

**Passo 4 — Revisar e criar:**
1. Clique em **Revisar + criar**
2. Verifique o resumo — confirme que "Namespace hierárquico: Habilitado" aparece
3. Clique em **Criar**
4. Aguarde ~1 minuto
5. Clique em **Ir para o recurso**

**Passo 5 — Criar os containers (camadas do lake):**

Com o Storage Account aberto:
1. No menu esquerdo, clique em **Contêineres** (em "Armazenamento de dados")
2. Clique em **+ Contêiner** e crie os três abaixo:

| Nome do contêiner | Nível de acesso |
|-------------------|-----------------|
| `raw` | Privado |
| `curated` | Privado |
| `analytics` | Privado |

> Todos os contêineres devem ser **Privados** — o acesso é controlado por IAM e Managed Identity, não por URL pública.

---

### 4.2 Criar o Azure SQL Database

> **Caminho:** Portal Azure → Pesquise "SQL databases" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do banco de dados | `db-vendas` |
| Servidor | Clique em **Criar novo** (veja passo 2) |

**Passo 2 — Criar novo servidor SQL:**

Na janela lateral "Criar servidor SQL":

| Campo | Valor |
|-------|-------|
| Nome do servidor | `sql-server-dados-curso` |
| Local | East US 2 |
| Método de autenticação | Usar autenticação SQL |
| Login de administrador | `sqladmin` |
| Senha | `Curso@Azure2024!` |

Clique em **OK** para criar o servidor.

**Passo 3 — Configurar o banco:**

| Campo | Valor |
|-------|-------|
| Deseja usar Pool Elástico? | Não |
| Ambiente de carga de trabalho | Desenvolvimento |
| Computação + armazenamento | Clique em "Configurar banco" → Uso geral Sem servidor (serverless) — pausa automática após 1h de inatividade |

> A opção **Serverless** pausa o banco quando não está em uso, economizando créditos durante as aulas.

**Passo 4 — Aba "Rede":**
1. Em **Método de conectividade**, selecione **Ponto de extremidade público**
2. Em **Regras de firewall**, marque ✅ **Adicionar endereço IP do cliente atual**
3. Marque ✅ **Permitir que os serviços e recursos do Azure acessem este servidor**

**Passo 5 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~3-5 minutos
3. Clique em **Ir para o recurso**

---

### 4.3 Criar o Cosmos DB (API NoSQL)

> **Caminho:** Portal Azure → Pesquise "Azure Cosmos DB" → **+ Criar**

**Passo 1 — Selecionar API:**
Na tela "Selecionar a opção de API", clique em **Criar** abaixo de **Azure Cosmos DB for NoSQL**.

**Passo 2 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome da conta | `cosmos-dados-curso` |
| Local | East US 2 |
| Modo de capacidade | Sem servidor (serverless) |
| Aplicar desconto de Camada Gratuita | Aplicar (se disponível) |

> ⚠️ O nome do Cosmos DB também é **global e único**. Adicione sufixo se necessário.

**Passo 3 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~3-5 minutos
3. Clique em **Ir para o recurso**

**Passo 4 — Criar banco e contêiner:**
1. Com o Cosmos DB aberto, clique em **Data Explorer** no menu esquerdo
2. Clique em **Novo Contêiner**
3. Preencha:
   - **ID do banco de dados:** `db-catalogo`
   - **ID do contêiner:** `produtos`
   - **Chave de partição:** `/categoria`
4. Clique em **OK**

---

### 4.4 Criar o Key Vault

> **Caminho:** Portal Azure → Pesquise "Key vaults" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome do cofre de chaves | `kv-dados-curso` |
| Região | East US 2 |
| Tipo de preço | Standard |

**Passo 2 — Aba "Configuração de acesso":**
- Em **Modelo de permissão**, selecione **Política de acesso do cofre**

**Passo 3 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~1 minuto
3. Clique em **Ir para o recurso**

---

## 5. Configurações Azure — Permissões (IAM)

Para que o Databricks (M04) e o ADF (M03) possam acessar o Data Lake, você precisa configurar o IAM do Storage Account.

### Como configurar uma role no Portal

1. Navegue até o Storage Account `stdadoscurso`
2. No menu esquerdo, clique em **Controle de acesso (IAM)**
3. Clique em **+ Adicionar** → **Adicionar atribuição de função**
4. Selecione a role e o principal conforme a tabela:

| Recurso | Principal (Quem precisa de acesso) | Role | Quando configurar |
|---------|-------------------------------------|------|-------------------|
| `stdadoscurso` | Sua conta Azure | Storage Blob Data Contributor | Agora — para fazer uploads via Portal |
| `stdadoscurso` | Managed Identity do ADF | Storage Blob Data Contributor | M03 — ao criar o ADF |
| `stdadoscurso` | Managed Identity do Databricks | Storage Blob Data Contributor | M04 — ao criar o Databricks |
| `stdadoscurso` | Managed Identity do Synapse | Storage Blob Data Reader | M05 — ao criar o Synapse |

**Para adicionar sua conta agora:**
1. Na etapa "Selecionar membros", pesquise pelo seu e-mail
2. Selecione sua conta e clique em **Selecionar**
3. Clique em **Revisar + atribuir** duas vezes

---

## 6. Conexões Necessárias

### Conectar DBeaver ao Azure SQL Database

1. Abra o DBeaver
2. Clique em **Nova Conexão** → selecione **SQL Server**
3. Preencha:
   - **Host:** `sql-server-dados-curso.database.windows.net`
   - **Database:** `db-vendas`
   - **Authentication:** Database Native Auth
   - **Username:** `sqladmin`
   - **Password:** `Curso@Azure2024!`
4. Clique em **Testar Conexão** → **Finalizar**

### Python SDK — Instalar dependências

```bash
pip install azure-storage-file-datalake azure-identity azure-keyvault-secrets pyodbc pandas pyarrow
```

### Configurar variáveis de ambiente locais (.env)

```env
STORAGE_ACCOUNT_NAME=stdadoscurso
SQL_SERVER=sql-server-dados-curso.database.windows.net
SQL_DATABASE=db-vendas
SQL_USER=sqladmin
SQL_PASSWORD=Curso@Azure2024!
KEY_VAULT_URL=https://kv-dados-curso.vault.azure.net/
```

> ⚠️ Nunca comite o arquivo `.env` — adicione ao `.gitignore`.

---

## 7. Validação

Ao final da configuração, você deve conseguir:

- [ ] Abrir o Storage Account `stdadoscurso` no Portal e ver os 3 contêineres (`raw`, `curated`, `analytics`)
- [ ] Fazer upload de um arquivo CSV pelo Portal: Storage Account → Contêineres → `raw` → **Carregar**
- [ ] Conectar no Azure SQL via DBeaver e executar `SELECT GETDATE()`
- [ ] Abrir o Cosmos DB → Data Explorer → ver o contêiner `produtos` em `db-catalogo`
- [ ] Abrir o Key Vault e ver a aba **Segredos** (vazia por enquanto)
- [ ] Executar o script Python de validação abaixo sem erros

**Script de validação:**

```python
from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient

account_name = "stdadoscurso"
credential = DefaultAzureCredential()

service = DataLakeServiceClient(
    account_url=f"https://{account_name}.dfs.core.windows.net",
    credential=credential
)

for fs in service.list_file_systems():
    print(f"✅ Container encontrado: {fs['name']}")
```

**Como verificar os containers no Portal:**
Portal Azure → Storage accounts → `stdadoscurso` → **Contêineres**
Você deve ver: `raw`, `curated`, `analytics` com status "Sem acesso público".

---

## 8. Resultado Esperado

Ao final deste módulo, seu ambiente terá:

```
rg-dados-curso/
├── stdadoscurso (ADLS Gen2)
│   ├── raw/            ← dados brutos do M03 (ADF) e M06 (streaming)
│   ├── curated/        ← dados limpos do M04 (Databricks)
│   └── analytics/      ← Delta Lake do M04, consumido pelo M05 (Synapse)
├── sql-server-dados-curso
│   └── db-vendas       ← lido pelo ADF no M03, exposto via API no M07
├── cosmos-dados-curso
│   └── db-catalogo/produtos  ← exemplo de NoSQL
└── kv-dados-curso      ← segredos usados nos M03-M07
```

Este ambiente é a **base de toda a arquitetura do curso**. Cada módulo seguinte vai adicionar camadas de processamento sobre esses recursos.

---

## 9. Datasets de Exemplo

Os datasets abaixo estão na pasta `dados/` deste módulo e devem ser carregados no Data Lake e no SQL Database.

| Arquivo | Descrição | Destino no Lake | Registros |
|---------|-----------|-----------------|-----------|
| `vendas_jan_2024.csv` | Vendas de janeiro/2024 | `raw/fonte=varejo/ano=2024/mes=01/` | 500 |
| `produtos.csv` | Catálogo de 20 produtos | `raw/fonte=catalogo/` | 20 |
| `clientes.csv` | Base de 100 clientes | `raw/fonte=crm/` | 100 |
| `schema_banco.sql` | DDL + dados para o SQL | Azure SQL via DBeaver | — |

### Como fazer upload pelo Portal Azure

1. Acesse o Storage Account `stdadoscurso`
2. Clique em **Contêineres** → selecione `raw`
3. Navegue até a pasta desejada (ex: `fonte=varejo/ano=2024/mes=01/`)
   - Se a pasta não existir: clique em **Adicionar diretório** e crie a hierarquia
4. Clique em **Carregar** → selecione o arquivo `vendas_jan_2024.csv`
5. Clique em **Carregar**

### Como executar o schema SQL no DBeaver

1. Abra o DBeaver → conecte no `db-vendas`
2. Clique em **Arquivo** → **Abrir arquivo** → selecione `schema_banco.sql`
3. Pressione **Ctrl + Alt + X** para executar todo o script
4. Verifique: clique com botão direito em `db-vendas` → **Atualizar** → deve aparecer as tabelas `produtos`, `clientes`, `vendas`

---

## 10. Próximos Passos

- **Módulo 03 — Azure Data Factory:** usa `db-vendas` como fonte e `raw/` como destino dos pipelines de ingestão
- **Módulo 04 — Databricks:** lê de `raw/`, processa com PySpark e escreve Delta Lake em `analytics/`
- **Módulo 05 — Synapse:** lê de `analytics/` para construir o Data Warehouse
- **Exercícios:** consulte `exercicios.md` para praticar upload de arquivos, consultas SQL e Python SDK
- **Referência Microsoft:** [Introdução ao ADLS Gen2](https://learn.microsoft.com/azure/storage/blobs/data-lake-storage-introduction)
