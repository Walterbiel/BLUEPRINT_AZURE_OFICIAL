# Módulo 01 — Overview do Azure e Configuração de Ambiente

**Duração:** ~1h 30min | **Posição:** 1 de 7 | **Pré-requisito:** Nenhum

> Módulo de fundação. Você criará o **Resource Group** que será usado em todo o curso e aprenderá a navegar pelo Portal Azure com segurança e eficiência.

---

## 1. Objetivo

Ao final deste módulo você será capaz de:

- Explicar o que é o Azure e seus modelos de serviço (IaaS, PaaS, SaaS)
- Criar uma conta Azure e navegar pelo Portal com confiança
- Criar e organizar **Resource Groups** seguindo boas práticas corporativas
- Configurar **RBAC (controle de acesso baseado em função)** para usuários e serviços
- Preparar seu ambiente local (VS Code, Python, DBeaver) para trabalhar com Azure
- Entender o papel da **Azure CLI** como ferramenta complementar (não obrigatória)

---

## 2. Arquitetura do Módulo

```mermaid
graph TD
    subgraph Local["Ambiente Local do Aluno"]
        VSCode["VS Code\n+ Extensões Azure"]
        Python["Python 3.9+\n+ pip"]
        DBeaver["DBeaver\nSQL Client"]
        CLI["Azure CLI\n(Aula 1.6 — opcional)"]
    end

    subgraph Azure["Portal Azure — portal.azure.com"]
        Account["Conta Azure\nMicrosoft Entra ID"]
        RG["Resource Group\nrg-dados-curso\nRegião: East US 2"]
        IAM["Controle de Acesso (IAM)\nRBAC + Roles"]
        Monitor["Azure Monitor\nCost Management"]
    end

    Local -->|"Acesso via navegador\nou az login"| Azure
    Account --> RG
    RG --> IAM
    RG --> Monitor

    style Local fill:#f0f0f0,stroke:#999
    style Azure fill:#0078d4,color:#fff,stroke:#005a9e
```

### Como este módulo conecta ao restante do curso

| O que este módulo entrega | Consumido por |
|---------------------------|---------------|
| `rg-dados-curso` | Todos os módulos (M02–M07) |
| Configuração de IAM | M03 (ADF), M04 (Databricks), M05 (Synapse) |
| Ambiente local configurado | Todos os módulos |

---

## 3. Pré-requisitos

**Conta e acesso:**
- [ ] Endereço de e-mail válido (para criar a conta Azure)
- [ ] Cartão de crédito (apenas para verificação — não é cobrado no free tier)

**Ferramentas para instalar antes da aula:**
- [ ] [VS Code](https://code.visualstudio.com/) — editor de código
- [ ] [Python 3.9+](https://python.org/downloads/) — marque "Add to PATH" na instalação
- [ ] [DBeaver Community](https://dbeaver.io/download/) — cliente SQL universal
- [ ] Navegador atualizado (Chrome, Edge ou Firefox)

**Opcional — instalar na Aula 1.6:**
- [ ] [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli) — ferramenta de linha de comando

---

## 4. Passo a Passo — Configuração no Portal Azure

### 4.1 Criar sua Conta Azure (Aula 1.2)

> **Caminho:** [azure.microsoft.com/free](https://azure.microsoft.com/free) → **Experimente gratuitamente**

1. Acesse o link acima e clique em **Experimente gratuitamente**
2. Faça login com uma conta Microsoft (Outlook, Hotmail) ou crie uma nova
3. Preencha as informações de perfil e verifique sua identidade
4. Insira um cartão de crédito para verificação (não haverá cobrança no free tier)
5. Aceite os termos e clique em **Inscreva-se**
6. Aguarde ~2 minutos e acesse [portal.azure.com](https://portal.azure.com)

**O que você ganha no free tier:**
- USD 200 em crédito por 30 dias
- 12 meses de serviços gratuitos (Storage, SQL Database, Functions)
- Serviços gratuitos para sempre (Azure DevOps, GitHub Actions, etc.)

---

### 4.2 Navegar pelo Portal Azure (Aula 1.3)

> **Caminho:** [portal.azure.com](https://portal.azure.com)

**Elementos principais do Portal:**

| Elemento | Localização | Função |
|----------|-------------|--------|
| Barra de pesquisa | Topo centro | Encontrar qualquer serviço Azure |
| Menu hambúrguer (≡) | Topo esquerdo | Abrir/fechar painel lateral |
| Notificações (🔔) | Topo direito | Status de operações em andamento |
| Cloud Shell (>) | Topo direito | Terminal direto no navegador |
| Todos os serviços | Menu esquerdo | Lista completa de serviços |
| Favoritos | Menu esquerdo | Serviços fixados por você |

**Fixar serviços úteis no menu (recomendado):**
1. Clique em **Todos os serviços** no menu esquerdo
2. Pesquise cada serviço abaixo e clique na estrela ⭐ para fixar:
   - Resource groups
   - Storage accounts
   - Azure SQL
   - Azure Data Factory
   - Azure Databricks

---

### 4.3 Criar o Resource Group do Curso (Aula 1.4)

> **Caminho:** Portal Azure → Pesquise "Resource groups" → **+ Criar**

**Este é o recurso mais importante do módulo.** Todos os serviços do curso vão para dentro deste Resource Group.

**Passo 1 — Abrir criação:**
1. Na barra de pesquisa, digite **Resource groups**
2. Clique em **+ Criar**

**Passo 2 — Preencher:**

| Campo | Valor |
|-------|-------|
| Assinatura | sua assinatura ativa |
| Nome do grupo de recursos | `rg-dados-curso` |
| Região | East US 2 |

**Passo 3 — Adicionar tags (boas práticas corporativas):**
1. Clique na aba **Marcas (Tags)**
2. Adicione as tags:

| Nome | Valor |
|------|-------|
| `ambiente` | `curso` |
| `proprietario` | seu nome |
| `projeto` | `azure-dados-curso` |

> Tags são usadas para controle de custo, auditoria e automação. Em empresas, são obrigatórias por política de governança.

**Passo 4 — Criar:**
1. Clique em **Revisar + criar** → **Criar**
2. Aguarde ~10 segundos
3. Clique em **Ir para o grupo de recursos**

---

### 4.4 Configurar Controle de Acesso (RBAC) (Aula 1.5)

> **Caminho:** Resource Group `rg-dados-curso` → **Controle de acesso (IAM)**

O RBAC define **quem pode fazer o quê** em cada recurso.

**Roles mais usadas no curso:**

| Role | O que permite | Usar quando |
|------|---------------|-------------|
| Owner | Tudo, incluindo atribuir roles | Conta principal do curso |
| Contributor | Criar/deletar recursos, não gerencia acesso | Pipelines automatizados |
| Reader | Só leitura | Observadores, auditores |
| Storage Blob Data Contributor | Ler/escrever dados no Storage | ADF, Databricks, Functions |
| Storage Blob Data Reader | Só ler dados no Storage | Synapse serverless, Power BI |

**Como verificar sua própria role:**
1. Abra o Resource Group `rg-dados-curso`
2. No menu esquerdo, clique em **Controle de acesso (IAM)**
3. Clique na aba **Verificar acesso**
4. Pesquise seu e-mail
5. Você deve ter role **Owner** ou **Contributor**

**Como adicionar um colaborador (demonstração):**
1. Clique em **+ Adicionar** → **Adicionar atribuição de função**
2. Selecione **Contributor** → **Avançar**
3. Clique em **+ Selecionar membros** → pesquise o e-mail do colaborador
4. Clique em **Revisar + atribuir** → **Revisar + atribuir**

---

### 4.5 Configurar Ambiente Local (Aula 1.6)

**Extensões VS Code recomendadas:**

Abra o VS Code → pressione `Ctrl + Shift + X` (Extensions) → instale:

| Extensão | Finalidade |
|----------|------------|
| Azure Account | Login no Azure pelo VS Code |
| Azure Storage | Navegar no Data Lake pelo VS Code |
| Azure Data Factory | Visualizar pipelines ADF |
| Python | Suporte à linguagem Python |
| Jupyter | Executar notebooks |

**Instalar bibliotecas Python do curso:**

```bash
pip install azure-storage-file-datalake azure-identity azure-keyvault-secrets pyodbc pandas pyarrow requests python-dotenv
```

**Verificar a instalação:**

```python
# Executar no terminal Python para validar
import azure.identity
import azure.storage.filedatalake
import pandas
import pyarrow

print("✅ Todas as bibliotecas instaladas com sucesso!")
```

---

### 4.6 Azure CLI — Ferramenta Complementar (Aula 1.7)

> A CLI é uma **ferramenta opcional** para automação e produtividade. Neste curso, você aprenderá o Portal primeiro. A CLI aparece como alternativa quando traz ganho claro de eficiência.

**Por que aprender a CLI mesmo usando o Portal?**
- Automatizar tarefas repetitivas (criar 10 recursos iguais em ambientes diferentes)
- Trabalhar em pipelines CI/CD (Azure DevOps, GitHub Actions)
- Diagnosticar problemas rapidamente sem clicar em menus

**Instalação:**
- Windows: [Baixar instalador MSI](https://learn.microsoft.com/cli/azure/install-azure-cli-windows)
- Mac: `brew install azure-cli`
- Linux: `curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash`

**Primeiros comandos:**

```bash
# Login interativo (abre o navegador)
az login

# Verificar assinatura ativa
az account show

# Listar Resource Groups
az group list --output table

# Definir assinatura padrão
az account set --subscription "nome-ou-id-da-assinatura"
```

---

## 5. Configurações Azure

### Convenção de nomes do curso (padrão em todos os módulos)

| Recurso | Padrão | Exemplo |
|---------|--------|---------|
| Resource Group | `rg-<projeto>-<ambiente>` | `rg-dados-curso` |
| Storage Account | `st<projeto><ambiente>` | `stdadoscurso` |
| SQL Server | `sql-server-<projeto>` | `sql-server-dados-curso` |
| Data Factory | `adf-<projeto>` | `adf-dados-curso` |
| Databricks | `dbw-<projeto>` | `dbw-dados-curso` |
| Key Vault | `kv-<projeto>` | `kv-dados-curso` |

> **Por que seguir convenções?** Em projetos corporativos, a nomenclatura padronizada facilita automação (Terraform, scripts), auditoria de custo e busca no Portal. Sem padrão, projetos com 50+ recursos viram um caos.

---

## 6. Conexões Necessárias

Neste módulo não há conexões entre serviços — apenas entre seu ambiente local e o Portal Azure.

**Verificar conectividade:**
1. Acesse [portal.azure.com](https://portal.azure.com) — deve abrir sem VPN
2. Abra o Cloud Shell (ícone `>_` no topo) — deve iniciar sem erros
3. Execute no Cloud Shell: `az account show` — deve mostrar sua assinatura

---

## 7. Validação

Ao final do módulo, você deve conseguir:

- [ ] Acessar [portal.azure.com](https://portal.azure.com) e ver o dashboard
- [ ] Navegar até **Resource groups** e ver `rg-dados-curso` listado
- [ ] Abrir `rg-dados-curso` → **Controle de acesso (IAM)** → confirmar que sua conta tem role Owner ou Contributor
- [ ] Abrir VS Code e ver as extensões Azure instaladas (Azure Account, Azure Storage)
- [ ] Executar `pip list | grep azure` no terminal e ver as bibliotecas instaladas
- [ ] (Opcional) Executar `az account show` no terminal e ver a assinatura correta

**Como verificar o Resource Group no Portal:**
Portal Azure → Resource groups → `rg-dados-curso` → deve mostrar: Região "East US 2", 0 recursos (ainda vazio).

---

## 8. Resultado Esperado

Ao final deste módulo, você tem:

```
Azure (portal.azure.com)
└── rg-dados-curso
    ├── Região: East US 2
    ├── Tags: ambiente=curso, projeto=azure-dados-curso
    └── Seu usuário com role: Owner/Contributor

Ambiente Local
├── VS Code + extensões Azure
├── Python 3.9+ + bibliotecas azure-*
└── DBeaver instalado
```

Este ambiente é a base para **todos os módulos seguintes**. No M02, você criará os primeiros recursos dentro de `rg-dados-curso`.

---

## 9. Datasets de Exemplo

Este módulo não utiliza datasets — é um módulo de configuração de ambiente e conceitos.

O primeiro dataset será criado no **Módulo 02**.

---

## 10. Próximos Passos

- **Módulo 02 — Armazenamento:** cria o Azure Data Lake Gen2, Azure SQL e Key Vault dentro de `rg-dados-curso`
- **Exercícios:** consulte `exercicios.md` para praticar navegação no Portal, criação de tags e configuração de IAM
- **Referência Microsoft:** [Visão geral do Azure](https://learn.microsoft.com/azure/fundamentals/) | [Modelo de Responsabilidade Compartilhada](https://learn.microsoft.com/azure/security/fundamentals/shared-responsibility)
