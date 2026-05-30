# Módulo 03 — Azure Data Factory e Orquestração

**Duração:** ~2h | **Posição:** 3 de 7 | **Pré-requisito:** Módulo 02

> O ADF é o **orquestrador central** da arquitetura de dados. Ele não transforma dados — ele move, coordena e agenda. Neste módulo você criará pipelines que alimentam o Data Lake criado no M02.

---

## 1. Objetivo

Ao final deste módulo você será capaz de:

- Explicar ETL vs ELT e por que a nuvem favorece o padrão ELT
- Criar e configurar o **Azure Data Factory** pelo Portal Azure
- Conectar fontes de dados (API REST, Azure SQL) via **Linked Services**
- Criar **Datasets** e **Pipelines** com atividades de cópia
- Usar **parâmetros** para criar pipelines reutilizáveis
- Configurar **Triggers** de agendamento (Schedule, Event-based)
- Monitorar execuções e tratar erros pelo ADF Studio

---

## 2. Arquitetura do Módulo

```mermaid
graph LR
    subgraph Fontes["Fontes de Dados"]
        API["🌐 API REST\nBrasilAPI\n(dados públicos)"]
        SQLSrc["🗄️ Azure SQL\ndb-vendas\n(criado no M02)"]
        CSV["📄 Arquivos CSV\nADLS raw/\n(upload M02)"]
    end

    subgraph ADF["☁️ Azure Data Factory — adf-dados-curso"]
        LS["🔗 Linked Services\nConexões com fontes\ne destinos"]
        DS["📋 Datasets\nRepresentação\ndos dados"]
        PL1["⚙️ pl_ingestao_api\nAPI → raw/"]
        PL2["⚙️ pl_copia_sql_lake\nSQL → raw/"]
        TR["⏰ Triggers\nSchedule Diário\nEvent-based"]
    end

    subgraph Lake["📦 ADLS Gen2 — stdadoscurso"]
        RawL["raw/\nfonte=api/\nfonte=sql/"]
    end

    API --> LS
    SQLSrc --> LS
    CSV --> LS
    LS --> DS --> PL1 & PL2
    PL1 & PL2 --> TR
    PL1 -->|"Copy Activity"| RawL
    PL2 -->|"Copy Activity"| RawL

    style ADF fill:#e74c3c,color:#fff
    style Lake fill:#00bcf2,color:#fff
    style Fontes fill:#f0f0f0,stroke:#999
```

### Como este módulo conecta ao restante do curso

| O que este módulo entrega | Consumido por |
|---------------------------|---------------|
| `raw/fonte=api/` com dados da BrasilAPI | M04 (Databricks) |
| `raw/fonte=sql/` com dados do Azure SQL | M04 (Databricks) |
| Pipeline orquestrado e agendado | M05 (Synapse, via trigger) |

---

## 3. Pré-requisitos

**Recursos criados no Módulo 02:**
- [ ] Storage Account `stdadoscurso` com containers `raw`, `curated`, `analytics`
- [ ] Azure SQL Database `db-vendas` com tabelas `vendas`, `produtos`, `clientes`
- [ ] Key Vault `kv-dados-curso`
- [ ] Arquivos CSV carregados em `raw/`

**Conta e acesso:**
- [ ] Acesso ao [portal.azure.com](https://portal.azure.com)
- [ ] Role **Contributor** no Resource Group `rg-dados-curso`

**Ferramentas locais:**
- [ ] Navegador atualizado (o ADF Studio funciona pelo navegador)

---

## 4. Passo a Passo — Criação dos Recursos no Portal Azure

### 4.1 Criar o Azure Data Factory

> **Caminho:** Portal Azure → Pesquise "Data factories" → **+ Criar**

**Passo 1 — Aba "Básico":**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Grupo de recursos | `rg-dados-curso` |
| Nome | `adf-dados-curso` |
| Região | East US 2 |
| Versão | V2 |

**Passo 2 — Aba "Configuração do Git" (importante para controle de versão):**
- Para o curso: selecione **Configurar o Git mais tarde**
- Em produção: conectar ao Azure DevOps ou GitHub para versionamento de pipelines

**Passo 3 — Revisar e criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~2 minutos
3. Clique em **Ir para o recurso**
4. Clique em **Abrir o Azure Data Factory Studio** (botão azul no centro)

> O ADF Studio é a interface gráfica onde você constrói pipelines. É acessado pelo navegador.

---

### 4.2 Habilitar Managed Identity no ADF

A Managed Identity permite que o ADF acesse o Data Lake **sem armazenar senhas**.

> **Caminho:** ADF → **Gerenciar** (ícone de chave inglesa) → **Identidade gerenciada**

Verifique que a identidade gerenciada já está habilitada (ativada automaticamente na criação). Copie o **ID do objeto (entidade de serviço)** — você precisará dele para configurar o IAM.

**Dar permissão ao ADF para acessar o Data Lake:**
1. Vá para o Storage Account `stdadoscurso` no Portal
2. Clique em **Controle de acesso (IAM)** → **+ Adicionar** → **Adicionar atribuição de função**
3. Selecione **Storage Blob Data Contributor** → **Avançar**
4. Em "Membros", clique em **+ Selecionar membros**
5. Em "Tipo", selecione **Identidade gerenciada**
6. Selecione `adf-dados-curso`
7. Clique em **Revisar + atribuir** duas vezes

---

### 4.3 Criar Linked Services (Conexões)

> **Caminho no ADF Studio:** **Gerenciar** (ícone de chave inglesa) → **Linked Services** → **+ Novo**

#### Linked Service para o ADLS Gen2

1. Na lista de conectores, pesquise e selecione **Azure Data Lake Storage Gen2**
2. Preencha:

| Campo | Valor |
|-------|-------|
| Nome | `ls_adls_dados_curso` |
| Método de autenticação | Identidade gerenciada |
| URL da conta | `https://stdadoscurso.dfs.core.windows.net` |

3. Clique em **Testar conexão** — deve aparecer "Conexão bem-sucedida"
4. Clique em **Criar**

#### Linked Service para o Azure SQL Database

1. Clique em **+ Novo** novamente
2. Pesquise e selecione **Azure SQL Database**
3. Preencha:

| Campo | Valor |
|-------|-------|
| Nome | `ls_sql_db_vendas` |
| Método de autenticação | Autenticação SQL |
| Nome do servidor | `sql-server-dados-curso.database.windows.net` |
| Nome do banco de dados | `db-vendas` |
| Nome de usuário | `sqladmin` |
| Senha | `Curso@Azure2024!` |

4. Clique em **Testar conexão** → **Criar**

#### Linked Service para API REST (BrasilAPI)

1. Clique em **+ Novo** → pesquise e selecione **REST**
2. Preencha:

| Campo | Valor |
|-------|-------|
| Nome | `ls_api_brasilapi` |
| URL base | `https://brasilapi.com.br/api/` |
| Tipo de autenticação | Anônimo |

3. Clique em **Criar** (sem testar — APIs abertas não precisam de teste de conexão)

---

### 4.4 Criar Datasets

> **Caminho no ADF Studio:** **Autor** (ícone de lápis) → **Datasets** → **+** → **Novo dataset**

#### Dataset de origem: tabela SQL

1. Selecione **Azure SQL Database**
2. Selecione o Linked Service `ls_sql_db_vendas`
3. Preencha:

| Campo | Valor |
|-------|-------|
| Nome | `ds_sql_vendas` |
| Tabela | `dbo.vendas` |

4. Clique em **OK**

#### Dataset de destino: ADLS raw

1. Selecione **Azure Data Lake Storage Gen2** → formato **DelimitedText (CSV)**
2. Selecione o Linked Service `ls_adls_dados_curso`
3. Preencha:

| Campo | Valor |
|-------|-------|
| Nome | `ds_adls_raw_vendas` |
| Caminho do arquivo | Container: `raw` / Diretório: `fonte=sql/vendas/` |
| Primeira linha como cabeçalho | Marcado |

4. Clique em **OK**

---

### 4.5 Criar o Primeiro Pipeline

> **Caminho no ADF Studio:** **Autor** → **Pipelines** → **+** → **Novo pipeline**

**Renomeie o pipeline para:** `pl_copia_sql_lake`

**Adicionar atividade Copy Data:**
1. No painel "Atividades" à esquerda, expanda **Mover e transformar**
2. Arraste **Copiar dados** para a tela do pipeline
3. Clique na atividade para abrir as propriedades

**Configurar a aba "Origem":**
- Dataset de origem: `ds_sql_vendas`
- Consulta: `SELECT * FROM vendas WHERE CAST(dt_venda AS DATE) = CAST(GETDATE() AS DATE)`

**Configurar a aba "Coletor":**
- Dataset do coletor: `ds_adls_raw_vendas`
- Comportamento de cópia: Adicionar à linha dinâmica
- Extensão do arquivo: `.csv`

**Publicar o pipeline:**
1. Clique em **Publicar tudo** (botão azul no topo)
2. Revise as alterações e clique em **Publicar**

**Executar para testar:**
1. Clique em **Adicionar gatilho** → **Disparar agora**
2. Clique em **OK**
3. Vá para **Monitorar** (ícone de gráfico) para ver o status

---

### 4.6 Criar Trigger de Agendamento

> **Caminho no ADF Studio:** pipeline aberto → **Adicionar gatilho** → **Novo/Editar**

1. Clique em **+ Novo**
2. Preencha:

| Campo | Valor |
|-------|-------|
| Nome | `trg_copia_sql_lake_diario` |
| Tipo | Agendamento (Schedule) |
| Data de início | hoje |
| Recorrência | Todos os dias |
| Hora | 06:00 UTC |
| Fuso horário | (UTC) Tempo Universal Coordenado |

3. Clique em **OK** → **Publicar tudo** → **Publicar**

---

## 5. Configurações Azure — Permissões (IAM)

| Recurso | Principal | Role | Finalidade |
|---------|-----------|------|------------|
| `stdadoscurso` | Managed Identity `adf-dados-curso` | Storage Blob Data Contributor | ADF escreve em `raw/` |
| `kv-dados-curso` | Managed Identity `adf-dados-curso` | Key Vault Secrets User | ADF lê segredos do Key Vault |

**Verificar permissão no Portal:**
1. Storage Account `stdadoscurso` → **Controle de acesso (IAM)** → aba **Atribuições de função**
2. Filtre por nome: `adf-dados-curso` — deve aparecer com role "Storage Blob Data Contributor"

---

## 6. Conexões Necessárias

### ADF Studio → Data Lake

Configurada via Linked Service `ls_adls_dados_curso` com Managed Identity.

**Verificar no ADF Studio:**
Gerenciar → Linked Services → `ls_adls_dados_curso` → **Testar conexão** → "Conexão bem-sucedida"

### ADF Studio → Azure SQL

Configurada via Linked Service `ls_sql_db_vendas` com autenticação SQL.

> Em produção: armazene a senha no Key Vault e referencie via ADF → Key Vault Linked Service.

**Como usar Key Vault no Linked Service:**
No Linked Service do SQL, em "Senha", clique em **Azure Key Vault** → selecione `kv-dados-curso` → selecione o segredo `sql-senha-admin`.

---

## 7. Validação

Ao final da configuração, você deve conseguir:

- [ ] Abrir o ADF Studio e ver 3 Linked Services listados (`ls_adls_dados_curso`, `ls_sql_db_vendas`, `ls_api_brasilapi`)
- [ ] Clicar em **Testar conexão** em cada Linked Service e ver "Conexão bem-sucedida"
- [ ] Executar o pipeline `pl_copia_sql_lake` e ver status **Bem-sucedido** no Monitor
- [ ] Verificar no Storage Account `stdadoscurso` → `raw/fonte=sql/vendas/` — deve conter o arquivo CSV gerado
- [ ] Ver o Trigger `trg_copia_sql_lake_diario` com status **Habilitado** na aba de Triggers

**Como verificar a execução no Monitor:**
ADF Studio → ícone de gráfico (Monitorar) → **Execuções de pipeline** → encontre `pl_copia_sql_lake` → status deve ser "Bem-sucedido" com um ícone verde.

---

## 8. Resultado Esperado

Ao final deste módulo:

```
adf-dados-curso/
├── Linked Services
│   ├── ls_adls_dados_curso    (ADLS Gen2, Managed Identity)
│   ├── ls_sql_db_vendas       (Azure SQL, auth SQL)
│   └── ls_api_brasilapi       (REST, anônimo)
├── Datasets
│   ├── ds_sql_vendas          (tabela SQL de origem)
│   └── ds_adls_raw_vendas     (CSV de destino no lake)
├── Pipelines
│   └── pl_copia_sql_lake      (Copy: SQL → raw/)
└── Triggers
    └── trg_copia_sql_lake_diario  (Schedule: todo dia 06h UTC)

stdadoscurso/raw/
└── fonte=sql/
    └── vendas/
        └── vendas_20240130.csv   ← gerado pela execução do pipeline
```

---

## 9. Datasets de Exemplo

Os arquivos de definição de pipeline estão na pasta `dados/` deste módulo.

| Arquivo | Descrição | Como usar |
|---------|-----------|-----------|
| `pipeline_ingestao_api.json` | Definição ARM do pipeline de API | Importar no ADF via "Modelo ARM" |
| `linked_services_templates/` | Templates JSON para Linked Services | Referência para configuração manual |

**Como importar um template de pipeline no ADF:**
1. ADF Studio → **Gerenciar** → **Modelos ARM**
2. Clique em **Importar modelo ARM**
3. Selecione o arquivo `pipeline_ingestao_api.json`
4. Atualize os parâmetros com seus nomes de recursos

---

## 10. Próximos Passos

- **Módulo 04 — Databricks:** lê os arquivos gerados em `raw/` pelo ADF e processa com PySpark
- **Módulo 05 — Synapse:** pode ser orquestrado pelo ADF via atividade "Synapse Notebook" ou "Script SQL"
- **Exercícios:** consulte `exercicios.md` para praticar pipeline com ForEach, parâmetros e tratamento de erros
- **Referência Microsoft:** [Introdução ao ADF](https://learn.microsoft.com/azure/data-factory/introduction) | [Copy Activity](https://learn.microsoft.com/azure/data-factory/copy-activity-overview)
