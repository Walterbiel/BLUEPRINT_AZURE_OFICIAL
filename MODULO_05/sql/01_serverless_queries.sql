-- ============================================================
-- Módulo 05 — Azure Synapse Analytics
-- Script 01: Consultas com Serverless SQL Pool
-- Executar em: Synapse Studio → SQL interno (Serverless)
-- PRÉ-REQUISITO: analytics/ contendo tabelas Delta do M04
-- ============================================================

-- ─── CONFIGURAÇÃO DE CREDENCIAIS ─────────────────────────────

-- Criar credencial de acesso ao ADLS via Managed Identity
CREATE DATABASE IF NOT EXISTS db_analytics;
USE db_analytics;

CREATE DATABASE SCOPED CREDENTIAL cred_managed_identity
WITH IDENTITY = 'Managed Identity';

-- Criar fonte de dados externa apontando para o ADLS
CREATE EXTERNAL DATA SOURCE ds_analytics
WITH (
    LOCATION   = 'https://stdadoscurso.dfs.core.windows.net/analytics/',
    CREDENTIAL = cred_managed_identity
);

CREATE EXTERNAL DATA SOURCE ds_curated
WITH (
    LOCATION   = 'https://stdadoscurso.dfs.core.windows.net/curated/',
    CREDENTIAL = cred_managed_identity
);

-- ─── CONSULTAS OPENROWSET (SEM CRIAR TABELA) ─────────────────

-- 1. Explorar estrutura do Delta Lake diretamente
SELECT TOP 10 *
FROM OPENROWSET(
    BULK        'fct_vendas/',
    DATA_SOURCE = 'ds_analytics',
    FORMAT      = 'DELTA'
) AS [result];

-- 2. Aggregação por região (query ad-hoc)
SELECT
    regiao,
    COUNT(*)          AS qtd_vendas,
    SUM(valor_total)  AS faturamento,
    AVG(valor_total)  AS ticket_medio
FROM OPENROWSET(
    BULK        'fct_vendas/',
    DATA_SOURCE = 'ds_analytics',
    FORMAT      = 'DELTA'
) AS v
WHERE status = 'concluida'
GROUP BY regiao
ORDER BY faturamento DESC;

-- 3. Consultar Parquet da camada curated (formato colunar)
SELECT TOP 100 *
FROM OPENROWSET(
    BULK        'vendas/ano=2024/mes=1/*.parquet',
    DATA_SOURCE = 'ds_curated',
    FORMAT      = 'PARQUET'
) AS v;

-- ─── CRIAR EXTERNAL TABLE (PARA REUTILIZAÇÃO) ────────────────

-- Formato de arquivo Delta
CREATE EXTERNAL FILE FORMAT ff_delta
WITH (FORMAT_TYPE = DELTA);

-- Formato de arquivo Parquet
IF NOT EXISTS (SELECT * FROM sys.external_file_formats WHERE name = 'ff_parquet')
    CREATE EXTERNAL FILE FORMAT ff_parquet
    WITH (FORMAT_TYPE = PARQUET, DATA_COMPRESSION = 'org.apache.hadoop.io.compress.SnappyCodec');

-- External Table sobre fct_vendas Delta
CREATE EXTERNAL TABLE ext_fct_vendas (
    id_venda       INT,
    id_produto     INT,
    id_cliente     INT,
    dt_venda       DATETIME2,
    quantidade     INT,
    valor_unitario FLOAT,
    valor_total    FLOAT,
    canal          NVARCHAR(50),
    status         NVARCHAR(20),
    regiao         NVARCHAR(50),
    ano            INT,
    mes            INT
)
WITH (
    LOCATION      = 'fct_vendas/',
    DATA_SOURCE   = ds_analytics,
    FILE_FORMAT   = ff_delta
);

-- Verificar External Table
SELECT COUNT(*) AS total FROM ext_fct_vendas;

-- ─── CONSULTAS ANALÍTICAS SOBRE EXTERNAL TABLE ───────────────

-- Top 5 canais por faturamento
SELECT TOP 5
    canal,
    COUNT(id_venda)  AS qtd_pedidos,
    SUM(valor_total) AS faturamento
FROM ext_fct_vendas
WHERE status = 'concluida'
GROUP BY canal
ORDER BY faturamento DESC;

-- Vendas por semana do mês
SELECT
    DATEPART(WEEK, dt_venda) AS semana,
    regiao,
    SUM(valor_total)         AS faturamento_semanal
FROM ext_fct_vendas
WHERE status = 'concluida'
  AND ano = 2024 AND mes = 1
GROUP BY DATEPART(WEEK, dt_venda), regiao
ORDER BY semana, faturamento_semanal DESC;
