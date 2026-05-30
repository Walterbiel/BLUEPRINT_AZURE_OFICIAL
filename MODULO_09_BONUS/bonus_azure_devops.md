# Bônus — Azure DevOps para Pipelines de Dados

**Duração:** ~1h 30min | **Pré-requisito:** Módulos 1 e 2 concluídos

---

## Por que Azure DevOps em Dados?

Engenharia de dados moderna não é só escrever código — é **entregar código com qualidade e de forma contínua**. Azure DevOps fecha o ciclo:

```
Escrever código → Revisar → Testar → Aprovar → Fazer deploy → Monitorar
                                 ↑
                           Azure DevOps cuida disso tudo
```

**Sem DevOps:**
- "Deploy é copiar o notebook manualmente para o workspace"
- "Testamos em prod porque não temos outro ambiente"
- "Ninguém sabe quem mudou o pipeline"

**Com Azure DevOps:**
- Pull Request obrigatório para qualquer mudança
- Testes automáticos antes do deploy
- Deploy reproduzível em dev/homolog/prod
- Rollback em 1 clique

---

## Roteiro do Módulo

| Aula | Conteúdo | Tempo |
|------|----------|-------|
| D.1 | Introdução ao Azure DevOps | 10 min |
| D.2 | Repos: Git no Azure DevOps | 15 min |
| D.3 | Pipelines: CI para projetos de dados | 20 min |
| D.4 | Release Pipelines: CD para ADF e Databricks | 20 min |
| D.5 | Boards e Work Items para times de dados | 10 min |
| D.6 | Integração com Azure Key Vault e Environments | 15 min |

---

## Aula D.1 — Introdução ao Azure DevOps

### Objetivo
Entender os componentes do Azure DevOps e como eles se encaixam em projetos de dados.

### Componentes do Azure DevOps

```
Azure DevOps Organization
└── Project: plataforma-dados
    ├── Repos        ← Git gerenciado (código de pipelines, notebooks, IaC)
    ├── Pipelines    ← CI/CD automatizado
    ├── Boards       ← Gestão de tarefas (Scrum/Kanban)
    ├── Artifacts    ← Registry de pacotes Python/npm
    └── Test Plans   ← Gestão de testes (menos usado em dados)
```

### Criar Organização e Projeto

```bash
# Via Azure CLI com extensão DevOps
az extension add --name azure-devops

# Login
az devops configure --defaults organization=https://dev.azure.com/sua-org

# Criar projeto
az devops project create \
  --name "plataforma-dados" \
  --description "Pipelines e infraestrutura de dados" \
  --visibility private \
  --process Scrum
```

### Comparativo com Alternativas

| Funcionalidade | Azure DevOps | GitHub Actions | GitLab CI |
|----------------|-------------|----------------|-----------|
| Integração Azure nativa | Excelente | Boa | Boa |
| Pipelines YAML | Sim | Sim | Sim |
| Boards integrado | Sim | Limitado (Projects) | Sim |
| Free tier | 5 usuários gratuitos | Ilimitado público | 400 min/mês |
| Multi-stage deploy | Sim (Environments) | Sim | Sim |

---

## Aula D.2 — Repos: Git no Azure DevOps

### Objetivo
Configurar o repositório Git com estrutura, branch policies e proteção para projetos de dados.

### Estrutura de Repositório Recomendada

```
plataforma-dados/
├── .azure-pipelines/              ← arquivos YAML de CI/CD
│   ├── ci-pipeline.yml
│   ├── cd-adf.yml
│   └── cd-databricks.yml
├── adf/
│   └── pipeline_definitions/      ← JSONs dos pipelines ADF exportados
│       ├── pl_ingestao_vendas.json
│       └── pl_transformacao.json
├── databricks/
│   └── notebooks/                 ← notebooks versionados
│       ├── 01_raw_to_curated.py
│       └── 02_curated_to_analytics.py
├── functions/                     ← código das Azure Functions
│   ├── ingestao_http/
│   └── requirements.txt
├── terraform/                     ← IaC (ver Bônus IaC)
│   ├── main.tf
│   └── variables.tf
├── tests/                         ← testes automatizados
│   ├── test_transformacoes.py
│   └── test_validacoes.py
├── .gitignore
└── README.md
```

### Branch Strategy para Times de Dados

```
main (produção)
  └── release/v1.x (hotfixes e release candidates)
       └── develop (integração contínua)
            ├── feature/ingestao-api-ibge
            ├── feature/transformacao-delta
            └── bugfix/schema-evolution-fix
```

**Proteção do branch `main`:**
```bash
# Via az devops CLI
az repos policy approver-count create \
  --project plataforma-dados \
  --repository-id <repo-id> \
  --branch main \
  --minimum-approver-count 1 \
  --creator-vote-counts false \
  --allow-downvotes false \
  --reset-on-source-push true

# Exigir CI passar antes de merge
az repos policy build create \
  --project plataforma-dados \
  --repository-id <repo-id> \
  --branch main \
  --build-definition-id <pipeline-id> \
  --queue-on-source-update-only false \
  --manual-queue-only false \
  --valid-duration 0
```

### .gitignore para Projetos de Dados

```gitignore
# Python
__pycache__/
*.py[cod]
*.egg-info/
.venv/
venv/
dist/
*.egg

# Databricks
.databricks/
.databrickscfg

# Terraform
*.tfstate
*.tfstate.backup
.terraform/
*.tfvars
.terraform.lock.hcl

# Azure Functions
local.settings.json
.python_packages/

# Dados sensíveis / credenciais
*.env
.env*
credentials.json
*.pem
*.key

# Jupyter
.ipynb_checkpoints/
*.ipynb   # use .py para notebooks Databricks

# OS
.DS_Store
Thumbs.db
```

---

## Aula D.3 — Pipelines: CI para Projetos de Dados

### Objetivo
Criar um pipeline de Integração Contínua que valida código, roda testes e verifica qualidade antes de qualquer merge.

### Pipeline CI — `ci-pipeline.yml`

```yaml
# .azure-pipelines/ci-pipeline.yml
trigger:
  branches:
    include:
      - main
      - develop
  paths:
    include:
      - databricks/
      - functions/
      - tests/

pr:
  branches:
    include:
      - main
      - develop

pool:
  vmImage: ubuntu-latest

variables:
  PYTHON_VERSION: "3.11"

stages:
  # ─── ESTÁGIO 1: QUALIDADE DE CÓDIGO ──────────────────────────────
  - stage: Qualidade
    displayName: "Qualidade de Código"
    jobs:
      - job: Lint
        displayName: "Lint e Formatação"
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: "$(PYTHON_VERSION)"
            displayName: "Configurar Python"

          - script: |
              pip install flake8 black isort
              echo "=== Verificando formatação (black) ==="
              black --check --diff databricks/ functions/ tests/
              echo "=== Verificando importações (isort) ==="
              isort --check-only --diff databricks/ functions/ tests/
              echo "=== Verificando estilo (flake8) ==="
              flake8 databricks/ functions/ tests/ \
                --max-line-length=100 \
                --exclude=.venv,__pycache__
            displayName: "Lint Python"

  # ─── ESTÁGIO 2: TESTES UNITÁRIOS ─────────────────────────────────
  - stage: Testes
    displayName: "Testes Automatizados"
    dependsOn: Qualidade
    jobs:
      - job: TestesUnitarios
        displayName: "Testes Unitários"
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: "$(PYTHON_VERSION)"

          - script: |
              pip install -r functions/requirements.txt
              pip install pytest pytest-cov pytest-mock
            displayName: "Instalar dependências"

          - script: |
              pytest tests/ \
                --junitxml=reports/junit.xml \
                --cov=functions \
                --cov=databricks \
                --cov-report=xml:reports/coverage.xml \
                --cov-report=html:reports/htmlcov \
                -v
            displayName: "Executar testes"

          - task: PublishTestResults@2
            condition: always()
            inputs:
              testResultsFiles: "reports/junit.xml"
              testRunTitle: "Testes Unitários"

          - task: PublishCodeCoverageResults@1
            condition: always()
            inputs:
              codeCoverageTool: Cobertura
              summaryFileLocation: "reports/coverage.xml"
              reportDirectory: "reports/htmlcov"

      - job: TestesFunctions
        displayName: "Testes das Azure Functions"
        steps:
          - task: UsePythonVersion@0
            inputs:
              versionSpec: "$(PYTHON_VERSION)"

          - script: |
              pip install azure-functions azure-functions-core-tools
              pip install -r functions/requirements.txt
              pip install pytest pytest-mock
              pytest tests/test_functions.py -v
            displayName: "Testar Functions localmente"

  # ─── ESTÁGIO 3: VALIDAÇÃO DE TERRAFORM ───────────────────────────
  - stage: ValidarIaC
    displayName: "Validar Terraform"
    dependsOn: Qualidade
    condition: |
      and(succeeded(), contains(variables['Build.SourceVersionMessage'], '[terraform]'))
    jobs:
      - job: TerraformPlan
        displayName: "Terraform Plan"
        steps:
          - task: TerraformInstaller@1
            inputs:
              terraformVersion: "1.6.x"

          - task: TerraformTaskV4@4
            displayName: "terraform init"
            inputs:
              provider: azurerm
              command: init
              workingDirectory: terraform/
              backendServiceArm: "sc-azure-devops"
              backendAzureRmResourceGroupName: "rg-terraform-state"
              backendAzureRmStorageAccountName: "stterraformstate"
              backendAzureRmContainerName: "tfstate"
              backendAzureRmKey: "plataforma-dados.tfstate"

          - task: TerraformTaskV4@4
            displayName: "terraform plan"
            inputs:
              provider: azurerm
              command: plan
              workingDirectory: terraform/
              environmentServiceNameAzureRM: "sc-azure-devops"
```

### Testes Unitários de Transformações

```python
# tests/test_transformacoes.py
"""
Testes unitários para funções de transformação.
Usamos dados em memória (sem Spark real) para CI rápido.
"""
import pytest
from unittest.mock import MagicMock, patch
from datetime import date


class TestValidacaoVendas:
    """Testa as funções de validação de dados de vendas"""

    def test_remover_nulos_retorna_apenas_registros_validos(self):
        """Deve remover registros com valor nulo"""
        registros = [
            {"id": 1, "produto": "Notebook", "valor": 3500.0},
            {"id": 2, "produto": "Mouse", "valor": None},       # deve ser removido
            {"id": 3, "produto": "Teclado", "valor": 349.90},
        ]
        from functions.validacoes import remover_invalidos
        resultado = remover_invalidos(registros)
        assert len(resultado) == 2
        assert all(r["valor"] is not None for r in resultado)

    def test_remover_valores_negativos(self):
        """Deve remover registros com valor <= 0"""
        registros = [
            {"id": 1, "valor": 100.0},
            {"id": 2, "valor": -50.0},   # deve ser removido
            {"id": 3, "valor": 0.0},     # deve ser removido
        ]
        from functions.validacoes import remover_invalidos
        resultado = remover_invalidos(registros)
        assert len(resultado) == 1
        assert resultado[0]["id"] == 1

    def test_enriquecer_com_data_adiciona_campos(self):
        """Deve adicionar ano, mes e dia a partir do campo data"""
        registro = {"id": 1, "data": "2024-01-15", "valor": 100.0}
        from functions.transformacoes import enriquecer_datas
        resultado = enriquecer_datas(registro)
        assert resultado["ano"] == 2024
        assert resultado["mes"] == 1
        assert resultado["dia"] == 15


class TestIngestaoHTTP:
    """Testa a Function HTTP de ingestão"""

    def test_retorna_400_sem_fonte(self):
        """Deve retornar 400 quando campo 'fonte' está ausente"""
        import azure.functions as func
        import json
        from functions.ingestao_http import main

        req = func.HttpRequest(
            method="POST",
            url="http://localhost/api/ingestao_http",
            body=json.dumps({"registros": [{"id": 1, "valor": 100}]}).encode(),
            headers={"Content-Type": "application/json"}
        )
        resp = main(req)
        assert resp.status_code == 400
        body = json.loads(resp.get_body())
        assert "erro" in body

    def test_retorna_200_com_dados_validos(self):
        """Deve processar corretamente dados válidos"""
        import azure.functions as func
        import json
        from functions.ingestao_http import main

        req = func.HttpRequest(
            method="POST",
            url="http://localhost/api/ingestao_http",
            body=json.dumps({
                "fonte": "erp-vendas",
                "registros": [{"id": 1, "produto": "Notebook", "valor": 3500.0}]
            }).encode(),
            headers={"Content-Type": "application/json"}
        )
        with patch("functions.ingestao_http.DataLakeServiceClient"):
            resp = main(req)
        assert resp.status_code == 200
        body = json.loads(resp.get_body())
        assert body["total_validos"] == 1
```

---

## Aula D.4 — Release Pipelines: CD para ADF e Databricks

### Objetivo
Criar pipelines de entrega contínua que fazem deploy automático de pipelines ADF e notebooks Databricks em múltiplos ambientes.

### Estratégia de Deploy Multi-ambiente

```
main branch
    ↓
CD Pipeline
    ├── Stage Dev   → Resource Group: rg-dados-dev
    │     (deploy automático após CI)
    ├── Stage Homolog → Resource Group: rg-dados-homolog
    │     (deploy após aprovação de 1 pessoa)
    └── Stage Prod   → Resource Group: rg-dados-prod
          (deploy após aprovação de 2 pessoas + janela de mudança)
```

### CD Pipeline ADF — `cd-adf.yml`

```yaml
# .azure-pipelines/cd-adf.yml
trigger: none  # disparado manualmente ou pelo CI

resources:
  pipelines:
    - pipeline: ci
      source: ci-pipeline
      trigger:
        branches:
          - main

variables:
  - group: azure-dados-variaveis  # Variable Group no Azure DevOps
  - name: ADF_RESOURCE_GROUP
    value: rg-azure-dados

stages:
  # ─── DEPLOY ADF DEVELOPMENT ───────────────────────────────────────
  - stage: DeployDev
    displayName: "Deploy → Development"
    variables:
      ENVIRONMENT: dev
      ADF_NAME: adf-dados-dev
    jobs:
      - deployment: DeployADFDev
        displayName: "Deploy ADF Dev"
        environment: dados-dev          # Environment configurado no DevOps
        strategy:
          runOnce:
            deploy:
              steps:
                - checkout: self

                - task: AzurePowerShell@5
                  displayName: "Deploy pipelines ADF"
                  inputs:
                    azureSubscription: sc-azure-devops
                    ScriptType: InlineScript
                    Inline: |
                      # Import all pipeline JSONs to ADF
                      $pipelines = Get-ChildItem -Path "$(System.DefaultWorkingDirectory)/adf/pipeline_definitions" -Filter "*.json"
                      foreach ($pipeline in $pipelines) {
                        Write-Host "Deploying: $($pipeline.Name)"
                        $json = Get-Content $pipeline.FullName | ConvertFrom-Json
                        Set-AzDataFactoryV2Pipeline `
                          -ResourceGroupName "$(ADF_RESOURCE_GROUP)" `
                          -DataFactoryName "$(ADF_NAME)" `
                          -Name $json.name `
                          -DefinitionFile $pipeline.FullName `
                          -Force
                      }
                    azurePowerShellVersion: LatestVersion

  # ─── DEPLOY ADF PRODUCTION ────────────────────────────────────────
  - stage: DeployProd
    displayName: "Deploy → Production"
    dependsOn: DeployDev
    condition: succeeded()
    variables:
      ENVIRONMENT: prod
      ADF_NAME: adf-dados-prod
    jobs:
      - deployment: DeployADFProd
        displayName: "Deploy ADF Prod"
        environment: dados-prod         # Requer aprovação manual
        strategy:
          runOnce:
            deploy:
              steps:
                - checkout: self

                - task: AzurePowerShell@5
                  displayName: "Deploy pipelines ADF Prod"
                  inputs:
                    azureSubscription: sc-azure-devops-prod
                    ScriptType: FilePath
                    ScriptPath: "$(System.DefaultWorkingDirectory)/.azure-pipelines/scripts/deploy_adf.ps1"
                    ScriptArguments: >
                      -ResourceGroup "$(ADF_RESOURCE_GROUP)"
                      -FactoryName "$(ADF_NAME)"
                      -PipelinePath "$(System.DefaultWorkingDirectory)/adf/pipeline_definitions"
                    azurePowerShellVersion: LatestVersion
```

### CD Pipeline Databricks — `cd-databricks.yml`

```yaml
# .azure-pipelines/cd-databricks.yml
trigger: none

variables:
  - group: databricks-variaveis

stages:
  - stage: DeployNotebooksDev
    displayName: "Deploy Notebooks → Dev"
    jobs:
      - job: Deploy
        steps:
          - checkout: self

          - script: |
              pip install databricks-cli
            displayName: "Instalar Databricks CLI"

          - script: |
              # Configurar CLI com token do Key Vault (via Variable Group)
              databricks configure --token <<EOF
              $(DATABRICKS_HOST_DEV)
              $(DATABRICKS_TOKEN_DEV)
              EOF
            displayName: "Configurar CLI Databricks Dev"

          - script: |
              # Upload de todos os notebooks para o workspace
              for notebook in databricks/notebooks/*.py; do
                nome=$(basename $notebook .py)
                echo "Deploy: $nome"
                databricks workspace import \
                  --language PYTHON \
                  --format SOURCE \
                  --overwrite \
                  "$notebook" \
                  "/Shared/plataforma-dados/$nome"
              done
            displayName: "Deploy Notebooks para Workspace Dev"

          - script: |
              # Validar que os notebooks foram importados
              databricks workspace ls /Shared/plataforma-dados/
            displayName: "Validar Deploy"

  - stage: DeployNotebooksProd
    displayName: "Deploy Notebooks → Prod"
    dependsOn: DeployNotebooksDev
    condition: succeeded()
    jobs:
      - deployment: DeployProd
        environment: databricks-prod    # Requer aprovação
        strategy:
          runOnce:
            deploy:
              steps:
                - checkout: self
                - script: |
                    pip install databricks-cli
                    databricks configure --token <<EOF
                    $(DATABRICKS_HOST_PROD)
                    $(DATABRICKS_TOKEN_PROD)
                    EOF
                    for notebook in databricks/notebooks/*.py; do
                      nome=$(basename $notebook .py)
                      databricks workspace import \
                        --language PYTHON --format SOURCE --overwrite \
                        "$notebook" "/Shared/plataforma-dados/$nome"
                    done
                  displayName: "Deploy Notebooks Prod"
```

---

## Aula D.5 — Boards: Gestão de Trabalho para Times de Dados

### Objetivo
Usar Azure Boards para organizar sprints, rastrear bugs e planejar features do produto de dados.

### Estrutura de Work Items para Dados

**Epic → Feature → User Story → Task:**
```
Epic: Plataforma de Dados 2024
│
├── Feature: Ingestão de Dados
│   ├── User Story: Como analista, quero dados de vendas atualizados diariamente
│   │   ├── Task: Criar Linked Service ADF para API de vendas
│   │   ├── Task: Criar pipeline pl_ingestao_vendas_diaria
│   │   └── Task: Configurar trigger às 02h
│   │
│   └── User Story: Como engenheiro, quero alertas quando a ingestão falhar
│       ├── Task: Configurar Azure Monitor alert
│       └── Task: Integrar com canal Teams #alertas-dados
│
└── Feature: Data Warehouse
    └── User Story: Como gestor, quero ver KPIs de vendas no Power BI
        ├── Task: Modelar star schema no Synapse
        ├── Task: Criar tabelas dim_produto, dim_cliente, dim_data
        └── Task: Conectar Power BI ao Synapse
```

### Criar Work Items via CLI

```bash
# Criar User Story
az boards work-item create \
  --title "Pipeline de ingestão diária de vendas" \
  --type "User Story" \
  --project plataforma-dados \
  --description "Como analista, quero dados de vendas do dia anterior disponíveis às 06h" \
  --assigned-to "engenheiro@empresa.com"

# Criar Bug
az boards work-item create \
  --title "[BUG] Pipeline adf-vendas falha quando arquivo CSV está vazio" \
  --type Bug \
  --project plataforma-dados \
  --priority 1 \
  --assigned-to "engenheiro@empresa.com"

# Listar work items ativos
az boards query \
  --id <query-id> \
  --project plataforma-dados

# Atualizar status de um work item
az boards work-item update \
  --id 42 \
  --state "Active"
```

### Sprint Planning para Times de Dados

**Cadência sugerida (Sprint de 2 semanas):**

| Atividade | Quando | Duração |
|-----------|--------|---------|
| Sprint Planning | Segunda-feira, início | 2h |
| Daily Standup | Todo dia | 15 min |
| Refinamento de backlog | Quarta-feira | 1h |
| Sprint Review | Sexta-feira, fim | 1h |
| Retrospectiva | Sexta-feira, após review | 30 min |

**Definição de "Done" para tarefas de dados:**
- [ ] Código versionado no repo (PR aprovado)
- [ ] Testes automatizados passando (CI verde)
- [ ] Deploy feito em dev e homolog
- [ ] Documentação atualizada (README ou confluence)
- [ ] Monitoramento configurado (alertas no Azure Monitor)

---

## Aula D.6 — Variable Groups e Environments

### Objetivo
Gerenciar segredos e aprovações de deploy com Variable Groups e Environments.

### Variable Groups — Segredos por Ambiente

```bash
# Criar Variable Group ligado ao Key Vault
az pipelines variable-group create \
  --name azure-dados-dev \
  --project plataforma-dados \
  --authorize true \
  --variables \
    ENVIRONMENT=dev \
    ADF_NAME=adf-dados-dev \
    DATABRICKS_HOST=https://adb-xxxx.azuredatabricks.net

# Para segredos: usar Key Vault backed Variable Group (via portal)
# Portal → Pipelines → Library → + Variable group → Link secrets from Azure Key Vault
```

**Estrutura de Variable Groups:**
```
azure-dados-global     ← variáveis comuns a todos os ambientes
azure-dados-dev        ← específico de dev (ADLS dev, ADF dev)
azure-dados-homolog    ← específico de homolog
azure-dados-prod       ← específico de prod (segredos no Key Vault)
```

### Environments com Aprovação Manual

```bash
# Criar Environment com aprovação obrigatória
az devops environment create \
  --name dados-prod \
  --project plataforma-dados

# Adicionar approver (via portal: Environments → dados-prod → Approvals and checks)
# Ou via REST API:
curl -X POST \
  "https://dev.azure.com/sua-org/plataforma-dados/_apis/pipelines/checks/configurations?api-version=7.1" \
  -H "Authorization: Basic $(echo -n ':PAT' | base64)" \
  -H "Content-Type: application/json" \
  -d '{
    "type": { "name": "Approval" },
    "settings": {
      "approvers": [{ "id": "<user-id>" }],
      "minRequiredApprovers": 1,
      "instructions": "Validar que homolog passou todos os testes antes de aprovar prod"
    },
    "resource": { "type": "environment", "id": "<env-id>" }
  }'
```

### Pipeline Completo com Variable Groups e Environments

```yaml
# .azure-pipelines/pipeline-completo.yml
trigger:
  branches:
    include: [main]

variables:
  - group: azure-dados-global

stages:
  - stage: Build
    jobs:
      - job: CI
        steps:
          - script: |
              pip install pytest
              pytest tests/ -v
            displayName: "Testes"

  - stage: Dev
    dependsOn: Build
    variables:
      - group: azure-dados-dev    # variáveis de dev
    jobs:
      - deployment: DeployDev
        environment: dados-dev    # sem aprovação: deploy automático
        strategy:
          runOnce:
            deploy:
              steps:
                - script: echo "Deploy em dev: $(ADF_NAME)"

  - stage: Prod
    dependsOn: Dev
    variables:
      - group: azure-dados-prod   # segredos de prod do Key Vault
    jobs:
      - deployment: DeployProd
        environment: dados-prod   # REQUER APROVAÇÃO MANUAL
        strategy:
          runOnce:
            deploy:
              steps:
                - task: AzureCLI@2
                  inputs:
                    azureSubscription: sc-azure-prod
                    scriptType: bash
                    scriptLocation: inlineScript
                    inlineScript: |
                      az datafactory pipeline list \
                        --factory-name $(ADF_NAME) \
                        --resource-group $(RESOURCE_GROUP) \
                        --output table
```

---

## Checklist: Azure DevOps para Times de Dados

### Setup Inicial
- [ ] Criar organização e projeto no Azure DevOps
- [ ] Criar repositório com estrutura de pastas definida
- [ ] Configurar branch policies para `main` e `develop`
- [ ] Configurar `.gitignore` específico para dados
- [ ] Criar Service Connection para a subscription Azure

### CI/CD
- [ ] Pipeline CI com lint, testes e cobertura de código
- [ ] Variable Groups por ambiente (dev/homolog/prod)
- [ ] Environments com aprovação para homolog e prod
- [ ] Notificações no Teams/Slack para CI verde/vermelho
- [ ] Pipeline CD separado para ADF e para Databricks

### Qualidade
- [ ] Testes unitários cobrindo pelo menos funções de validação/transformação
- [ ] Code review obrigatório (1 aprovação mínima)
- [ ] Documentação do pipeline no README (atualizada pelo CI)

### Gestão
- [ ] Backlog organizado com Epics → Features → User Stories
- [ ] Definição de Done documentada e seguida
- [ ] Dashboard de métricas de pipeline no Azure DevOps (Lead Time, Cycle Time)

---

## Referências

- [Azure Pipelines YAML Reference](https://learn.microsoft.com/pt-br/azure/devops/pipelines/yaml-schema/)
- [ADF CI/CD com Azure DevOps](https://learn.microsoft.com/pt-br/azure/data-factory/continuous-integration-delivery)
- [Databricks CLI Deploy](https://docs.databricks.com/dev-tools/cli/index.html)
- [Azure DevOps para Engenharia de Dados](https://learn.microsoft.com/pt-br/azure/architecture/example-scenario/data/devops-data)
