# Bônus — Infraestrutura como Código na Azure

**Duração:** ~1h | **Pré-requisito:** Todos os módulos anteriores

---

## Aula B.1 — Docker na Azure (~30min)

### Objetivo
Containerizar pipelines Python e executá-los como containers gerenciados no Azure.

### Por que Docker em pipelines de dados?

```
Problema sem Docker:
  "Funciona na minha máquina"
  Dependências diferentes em prod/dev
  Deploy complexo em múltiplos ambientes

Com Docker:
  Imagem = ambiente completo e reproduzível
  Mesmo container roda igual em qualquer lugar
  Deploy simplificado: docker push → container run
```

**Casos de uso em dados:**
- Ingestão Python que roda em container (ACI) agendado
- Pipeline Spark local containerizado para testes
- Função de transformação leve sem precisar de Azure Functions

### Dockerfile para Pipeline de Ingestão

```dockerfile
# Dockerfile
FROM python:3.11-slim

# Instalar dependências do sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Diretório de trabalho
WORKDIR /app

# Copiar e instalar dependências Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código do pipeline
COPY pipeline/ ./pipeline/
COPY config/ ./config/

# Variáveis de ambiente (não coloque valores aqui — passe na execução)
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Ponto de entrada
ENTRYPOINT ["python", "pipeline/main.py"]
```

```
# requirements.txt (para o container)
azure-storage-file-datalake==12.14.0
azure-identity==1.15.0
azure-eventhub==5.11.4
requests==2.31.0
pandas==2.1.4
pyarrow==14.0.2
python-dotenv==1.0.0
```

```python
# pipeline/main.py
import os
import logging
from datetime import datetime
from ingestao import ingerir_api
from transformacao import transformar_raw

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

def main():
    data = os.environ.get("DATA_PROCESSAMENTO", datetime.utcnow().strftime("%Y-%m-%d"))
    logging.info(f"Pipeline iniciado para data: {data}")

    try:
        resultado_raw = ingerir_api(data)
        logging.info(f"Ingestão: {resultado_raw['registros']} registros")

        resultado_curated = transformar_raw(data)
        logging.info(f"Transformação: {resultado_curated['registros']} registros curated")

        logging.info("Pipeline concluído com sucesso.")
    except Exception as e:
        logging.error(f"Pipeline falhou: {e}")
        raise SystemExit(1)

if __name__ == "__main__":
    main()
```

### Azure Container Registry (ACR)

```bash
# Criar Azure Container Registry
az acr create \
  --resource-group rg-azure-dados-curso \
  --name acrpipelinedados \
  --sku Basic \
  --admin-enabled true

# Login no registry
az acr login --name acrpipelinedados

# Build da imagem
docker build -t pipeline-ingestao:v1.0 .

# Tag para o ACR
docker tag pipeline-ingestao:v1.0 acrpipelinedados.azurecr.io/pipeline-ingestao:v1.0

# Push para o ACR
docker push acrpipelinedados.azurecr.io/pipeline-ingestao:v1.0

# Verificar imagem no registry
az acr repository list --name acrpipelinedados --output table
az acr repository show-tags --name acrpipelinedados --repository pipeline-ingestao --output table
```

### Azure Container Instances (ACI) — Execução On-demand

```bash
# Criar container instance (executa e desaparece)
ACR_PASSWORD=$(az acr credential show \
  --name acrpipelinedados \
  --query passwords[0].value -o tsv)

az container create \
  --resource-group rg-azure-dados-curso \
  --name aci-pipeline-ingestao \
  --image acrpipelinedados.azurecr.io/pipeline-ingestao:v1.0 \
  --registry-login-server acrpipelinedados.azurecr.io \
  --registry-username acrpipelinedados \
  --registry-password $ACR_PASSWORD \
  --restart-policy Never \
  --cpu 1 \
  --memory 2 \
  --secure-environment-variables \
    ADLS_ACCOUNT_NAME=stdatalakecurso \
    ADLS_ACCOUNT_KEY="<chave>" \
    DATA_PROCESSAMENTO="2024-01-15" \
  --location eastus2

# Acompanhar logs
az container logs \
  --resource-group rg-azure-dados-curso \
  --name aci-pipeline-ingestao \
  --follow

# Ver status
az container show \
  --resource-group rg-azure-dados-curso \
  --name aci-pipeline-ingestao \
  --query instanceView.state -o tsv

# Deletar após execução
az container delete \
  --resource-group rg-azure-dados-curso \
  --name aci-pipeline-ingestao \
  --yes
```

### Pipeline ADF com Container Instance Activity

```json
{
  "name": "executar_container_pipeline",
  "type": "AzureContainerInstance",
  "typeProperties": {
    "containerGroupName": "aci-pipeline-diario",
    "image": "acrpipelinedados.azurecr.io/pipeline-ingestao:v1.0",
    "imageRegistryCredentials": [{
      "server": "acrpipelinedados.azurecr.io",
      "username": "acrpipelinedados",
      "password": { "type": "AzureKeyVaultSecret", "secretName": "acr-password" }
    }],
    "cpu": 2.0,
    "memoryInGB": 4.0,
    "environmentVariables": [
      { "name": "DATA_PROCESSAMENTO", "value": "@formatDateTime(pipeline().parameters.p_data, 'yyyy-MM-dd')" },
      { "name": "ADLS_ACCOUNT_NAME", "value": "stdatalakecurso" },
      {
        "name": "ADLS_ACCOUNT_KEY",
        "secureValue": { "type": "AzureKeyVaultSecret", "secretName": "adls-account-key" }
      }
    ]
  }
}
```

---

## Aula B.2 — IaC com Terraform na Azure (~30min)

### Objetivo
Provisionar toda a infraestrutura de dados do curso com código Terraform reproduzível.

### Setup do Terraform

```bash
# Verificar instalação
terraform --version  # 1.6.x+

# Login no Azure
az login
az account show

# Configurar Service Principal para o Terraform
az ad sp create-for-rbac \
  --name sp-terraform-curso \
  --role Contributor \
  --scopes /subscriptions/<sub-id> \
  --sdk-auth
```

### Estrutura de Arquivos Terraform

```
terraform/
├── main.tf           ← recursos principais
├── variables.tf      ← definição de variáveis
├── outputs.tf        ← valores de saída
├── backend.tf        ← state remoto no Azure
├── terraform.tfvars  ← valores das variáveis (NÃO commitar)
└── modules/
    ├── storage/
    │   └── main.tf
    └── data-services/
        └── main.tf
```

### backend.tf — State Remoto no Azure Blob

```hcl
# Estado do Terraform armazenado no Azure (compartilhado entre o time)
terraform {
  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "stterraformstate"
    container_name       = "tfstate"
    key                  = "azure-dados-curso.terraform.tfstate"
  }
}

# Criar o storage para o state (executar UMA VEZ antes do terraform init)
# az group create --name rg-terraform-state --location eastus2
# az storage account create --name stterraformstate --resource-group rg-terraform-state --sku Standard_LRS
# az storage container create --name tfstate --account-name stterraformstate
```

### variables.tf

```hcl
variable "resource_group_name" {
  description = "Nome do Resource Group"
  type        = string
  default     = "rg-azure-dados-iac"
}

variable "location" {
  description = "Região Azure"
  type        = string
  default     = "eastus2"
}

variable "environment" {
  description = "Ambiente: dev, homolog, prod"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "homolog", "prod"], var.environment)
    error_message = "environment deve ser dev, homolog ou prod."
  }
}

variable "project_name" {
  description = "Nome do projeto (usado em prefixos de recursos)"
  type        = string
  default     = "dados-curso"
}

variable "sql_admin_password" {
  description = "Senha do admin do Azure SQL"
  type        = string
  sensitive   = true  # nunca aparece nos logs
}

variable "tags" {
  description = "Tags aplicadas a todos os recursos"
  type        = map(string)
  default = {
    projeto   = "azure-dados"
    gerenciado = "terraform"
  }
}
```

### main.tf — Infraestrutura Completa

```hcl
terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.80"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.5"
    }
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy = true
    }
  }
}

# Sufixo aleatório para recursos com nome único global
resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

locals {
  suffix = random_string.suffix.result
  tags = merge(var.tags, {
    ambiente = var.environment
  })
}

# ─── RESOURCE GROUP ────────────────────────────────────────────────
resource "azurerm_resource_group" "main" {
  name     = var.resource_group_name
  location = var.location
  tags     = local.tags
}

# ─── STORAGE ACCOUNT (ADLS Gen2) ──────────────────────────────────
resource "azurerm_storage_account" "datalake" {
  name                     = "stdatalake${local.suffix}"
  resource_group_name      = azurerm_resource_group.main.name
  location                 = azurerm_resource_group.main.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  account_kind             = "StorageV2"
  is_hns_enabled           = true  # Hierarchical Namespace = ADLS Gen2

  blob_properties {
    versioning_enabled = true
  }

  tags = local.tags
}

# Containers (camadas do Data Lake)
resource "azurerm_storage_data_lake_gen2_filesystem" "raw" {
  name               = "raw"
  storage_account_id = azurerm_storage_account.datalake.id
}

resource "azurerm_storage_data_lake_gen2_filesystem" "curated" {
  name               = "curated"
  storage_account_id = azurerm_storage_account.datalake.id
}

resource "azurerm_storage_data_lake_gen2_filesystem" "analytics" {
  name               = "analytics"
  storage_account_id = azurerm_storage_account.datalake.id
}

# ─── KEY VAULT ──────────────────────────────────────────────────────
data "azurerm_client_config" "current" {}

resource "azurerm_key_vault" "main" {
  name                     = "kv-dados-${local.suffix}"
  location                 = azurerm_resource_group.main.location
  resource_group_name      = azurerm_resource_group.main.name
  tenant_id                = data.azurerm_client_config.current.tenant_id
  sku_name                 = "standard"
  purge_protection_enabled = false

  access_policy {
    tenant_id = data.azurerm_client_config.current.tenant_id
    object_id = data.azurerm_client_config.current.object_id

    secret_permissions = ["Get", "List", "Set", "Delete", "Purge"]
  }

  tags = local.tags
}

# ─── AZURE SQL ──────────────────────────────────────────────────────
resource "azurerm_mssql_server" "main" {
  name                         = "sql-${var.project_name}-${local.suffix}"
  resource_group_name          = azurerm_resource_group.main.name
  location                     = azurerm_resource_group.main.location
  version                      = "12.0"
  administrator_login          = "sqladmin"
  administrator_login_password = var.sql_admin_password
  minimum_tls_version          = "1.2"

  tags = local.tags
}

resource "azurerm_mssql_database" "main" {
  name           = "db-vendas"
  server_id      = azurerm_mssql_server.main.id
  collation      = "SQL_Latin1_General_CP1_CI_AS"
  sku_name       = "S0"
  max_size_gb    = 250
  zone_redundant = false

  tags = local.tags
}

resource "azurerm_mssql_firewall_rule" "azure_services" {
  name             = "AllowAzureServices"
  server_id        = azurerm_mssql_server.main.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

# ─── AZURE DATA FACTORY ─────────────────────────────────────────────
resource "azurerm_data_factory" "main" {
  name                = "adf-${var.project_name}-${local.suffix}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name

  identity {
    type = "SystemAssigned"
  }

  tags = local.tags
}

# Permissão: ADF pode ler/escrever no ADLS
resource "azurerm_role_assignment" "adf_storage" {
  scope                = azurerm_storage_account.datalake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_data_factory.main.identity[0].principal_id
}

# ─── DATABRICKS WORKSPACE ───────────────────────────────────────────
resource "azurerm_databricks_workspace" "main" {
  name                = "dbw-${var.project_name}-${local.suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "premium"

  tags = local.tags
}

# ─── EVENT HUBS ─────────────────────────────────────────────────────
resource "azurerm_eventhub_namespace" "main" {
  name                = "evhns-${var.project_name}-${local.suffix}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "Standard"
  capacity            = 1

  tags = local.tags
}

resource "azurerm_eventhub" "vendas" {
  name                = "evh-vendas"
  namespace_name      = azurerm_eventhub_namespace.main.name
  resource_group_name = azurerm_resource_group.main.name
  partition_count     = 4
  message_retention   = 1
}

resource "azurerm_eventhub_consumer_group" "stream_analytics" {
  name                = "cg-stream-analytics"
  namespace_name      = azurerm_eventhub_namespace.main.name
  eventhub_name       = azurerm_eventhub.vendas.name
  resource_group_name = azurerm_resource_group.main.name
}
```

### outputs.tf

```hcl
output "resource_group_name" {
  value = azurerm_resource_group.main.name
}

output "storage_account_name" {
  value = azurerm_storage_account.datalake.name
}

output "storage_dfs_endpoint" {
  value = azurerm_storage_account.datalake.primary_dfs_endpoint
}

output "sql_server_fqdn" {
  value = azurerm_mssql_server.main.fully_qualified_domain_name
}

output "adf_name" {
  value = azurerm_data_factory.main.name
}

output "databricks_workspace_url" {
  value = "https://${azurerm_databricks_workspace.main.workspace_url}"
}

output "eventhubs_namespace" {
  value = azurerm_eventhub_namespace.main.name
}

output "key_vault_name" {
  value = azurerm_key_vault.main.name
}

output "key_vault_uri" {
  value = azurerm_key_vault.main.vault_uri
}
```

### Workflow Terraform

```bash
# terraform.tfvars (NÃO commitar — adicionar ao .gitignore)
resource_group_name = "rg-azure-dados-iac"
location            = "eastus2"
environment         = "dev"
project_name        = "dados-curso"
sql_admin_password  = "MinhaSenh@Segura123!"

# ─── Fluxo padrão ─────────────────────────────────────────────────

# 1. Inicializar (baixa providers, configura backend)
terraform init

# 2. Validar sintaxe
terraform validate

# 3. Planejar (ver o que vai criar/modificar/deletar)
terraform plan -var-file="terraform.tfvars"

# 4. Aplicar (criar os recursos)
terraform apply -var-file="terraform.tfvars"

# 5. Ver outputs
terraform output

# 6. Destruir (quando não precisar mais — cuidado!)
terraform destroy -var-file="terraform.tfvars"

# ─── Comandos úteis ───────────────────────────────────────────────
# Ver state atual
terraform state list

# Importar recurso existente para o state
terraform import azurerm_resource_group.main /subscriptions/<sub>/resourceGroups/rg-existente

# Refresh state (sincronizar com o real)
terraform refresh

# Visualizar grafo de dependências
terraform graph | dot -Tsvg > graph.svg
```

### .gitignore para Terraform

```gitignore
# Terraform
*.tfstate
*.tfstate.backup
*.tfvars
.terraform/
.terraform.lock.hcl
terraform.tfplan
crash.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

### Vantagens do IaC para Times de Dados

| Sem IaC | Com IaC (Terraform) |
|---------|---------------------|
| Ambiente criado manualmente pelo portal | Ambiente criado em 5 min com `terraform apply` |
| "Funciona no meu ambiente" | Todos os ambientes são idênticos |
| Difícil reproduzir um ambiente de prod em dev | `terraform apply -var environment=dev` |
| Deleção acidental sem rastreio | Toda mudança fica no git history |
| Custo difícil de estimar | `terraform plan` mostra custo estimado |
