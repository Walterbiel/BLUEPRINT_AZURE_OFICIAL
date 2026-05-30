-- ============================================================
-- Módulo 05 — Azure Synapse Analytics
-- Script 02: Star Schema no Dedicated SQL Pool
-- Executar em: Synapse Studio → pool-dw-curso (Dedicated)
-- ⚠️ CERTIFIQUE-SE QUE O POOL ESTÁ ONLINE (não pausado)
-- ============================================================

-- ─── DIMENSÕES ───────────────────────────────────────────────

-- Dimensão Produto (REPLICATE — tabela pequena, replicada em todos os nós)
CREATE TABLE dim_produto (
    sk_produto   INT           IDENTITY(1,1) NOT NULL,
    id_produto   INT           NOT NULL,
    nm_produto   NVARCHAR(200) NOT NULL,
    ds_categoria NVARCHAR(100) NOT NULL,
    ds_subcategoria NVARCHAR(100),
    vl_preco_base DECIMAL(10,2),
    fl_ativo     BIT           DEFAULT 1,
    dt_inicio    DATE          NOT NULL,
    dt_fim       DATE,
    fl_atual     BIT           DEFAULT 1
)
WITH (
    DISTRIBUTION = REPLICATE,
    CLUSTERED COLUMNSTORE INDEX
);

-- Dimensão Cliente (REPLICATE)
CREATE TABLE dim_cliente (
    sk_cliente   INT           IDENTITY(1,1) NOT NULL,
    id_cliente   INT           NOT NULL,
    nm_cliente   NVARCHAR(200) NOT NULL,
    ds_cidade    NVARCHAR(100),
    sg_estado    CHAR(2),
    ds_regiao    NVARCHAR(50),
    ds_segmento  NVARCHAR(50),
    dt_cadastro  DATE
)
WITH (
    DISTRIBUTION = REPLICATE,
    CLUSTERED COLUMNSTORE INDEX
);

-- Dimensão Data (REPLICATE — calendário fixo)
CREATE TABLE dim_data (
    sk_data         INT     NOT NULL,   -- YYYYMMDD como chave
    dt_data         DATE    NOT NULL,
    nr_ano          INT     NOT NULL,
    nr_mes          INT     NOT NULL,
    nm_mes          NVARCHAR(20) NOT NULL,
    nm_mes_abrev    CHAR(3) NOT NULL,
    nr_trimestre    INT     NOT NULL,
    nr_semana       INT     NOT NULL,
    nm_dia_semana   NVARCHAR(15) NOT NULL,
    fl_fim_semana   BIT     NOT NULL,
    fl_feriado      BIT     DEFAULT 0
)
WITH (
    DISTRIBUTION = REPLICATE,
    CLUSTERED COLUMNSTORE INDEX
);

-- ─── FATO ────────────────────────────────────────────────────

-- Fato Vendas (HASH por sk_data — distribui dados entre os 60 nós por data)
CREATE TABLE fct_vendas (
    sk_venda       INT           IDENTITY(1,1) NOT NULL,
    sk_data        INT           NOT NULL,
    sk_produto     INT           NOT NULL,
    sk_cliente     INT           NOT NULL,
    id_venda_src   INT           NOT NULL,  -- chave natural da fonte
    qt_quantidade  INT           NOT NULL,
    vl_unitario    DECIMAL(10,2) NOT NULL,
    vl_total       DECIMAL(10,2) NOT NULL,
    ds_canal       NVARCHAR(50),
    ds_status      NVARCHAR(20),
    ds_regiao      NVARCHAR(50)
)
WITH (
    DISTRIBUTION = HASH(sk_data),
    CLUSTERED COLUMNSTORE INDEX
);

-- ─── CARGA DAS DIMENSÕES ─────────────────────────────────────

-- Carregar dim_produto do ADLS (analytics/dim_produto/)
COPY INTO dim_produto (id_produto, nm_produto, ds_categoria, ds_subcategoria, vl_preco_base, fl_ativo, dt_inicio)
FROM 'https://stdadoscurso.dfs.core.windows.net/analytics/dim_produto/'
WITH (
    FILE_TYPE = 'PARQUET',
    CREDENTIAL = (IDENTITY = 'Managed Identity')
);

-- Carregar dim_cliente do ADLS
COPY INTO dim_cliente (id_cliente, nm_cliente, ds_cidade, sg_estado, ds_regiao, ds_segmento, dt_cadastro)
FROM 'https://stdadoscurso.dfs.core.windows.net/analytics/dim_cliente/'
WITH (
    FILE_TYPE = 'PARQUET',
    CREDENTIAL = (IDENTITY = 'Managed Identity')
);

-- Popular dim_data manualmente (calendário 2024)
INSERT INTO dim_data
SELECT
    CAST(FORMAT(dt, 'yyyyMMdd') AS INT) AS sk_data,
    dt                                   AS dt_data,
    YEAR(dt)                             AS nr_ano,
    MONTH(dt)                            AS nr_mes,
    DATENAME(MONTH, dt)                  AS nm_mes,
    LEFT(DATENAME(MONTH, dt), 3)         AS nm_mes_abrev,
    DATEPART(QUARTER, dt)                AS nr_trimestre,
    DATEPART(WEEK, dt)                   AS nr_semana,
    DATENAME(WEEKDAY, dt)                AS nm_dia_semana,
    CASE WHEN DATEPART(WEEKDAY, dt) IN (1, 7) THEN 1 ELSE 0 END AS fl_fim_semana,
    0                                    AS fl_feriado
FROM (
    SELECT DATEADD(DAY, n.number, '2024-01-01') AS dt
    FROM master.dbo.spt_values n
    WHERE n.type = 'P' AND n.number BETWEEN 0 AND 365
) datas;

-- ─── CARGA DA FATO ───────────────────────────────────────────

INSERT INTO fct_vendas (sk_data, sk_produto, sk_cliente, id_venda_src, qt_quantidade, vl_unitario, vl_total, ds_canal, ds_status, ds_regiao)
SELECT
    d.sk_data,
    p.sk_produto,
    c.sk_cliente,
    v.id_venda_src,
    v.qt_quantidade,
    v.vl_unitario,
    v.vl_total,
    v.ds_canal,
    v.ds_status,
    v.ds_regiao
FROM (
    SELECT
        id_venda         AS id_venda_src,
        id_produto,
        id_cliente,
        CAST(FORMAT(CAST(dt_venda AS DATE), 'yyyyMMdd') AS INT) AS sk_data,
        quantidade       AS qt_quantidade,
        valor_unitario   AS vl_unitario,
        valor_total      AS vl_total,
        canal            AS ds_canal,
        status           AS ds_status,
        regiao           AS ds_regiao
    FROM OPENROWSET(
        BULK 'fct_vendas/',
        DATA_SOURCE = 'ds_analytics',
        FORMAT = 'DELTA'
    ) AS src
    WHERE status = 'concluida'
) v
JOIN dim_data    d ON v.sk_data    = d.sk_data
JOIN dim_produto p ON v.id_produto = p.id_produto
JOIN dim_cliente c ON v.id_cliente = c.id_cliente;

-- ─── VERIFICAÇÃO ─────────────────────────────────────────────

SELECT 'dim_produto' AS tabela, COUNT(*) AS registros FROM dim_produto
UNION ALL SELECT 'dim_cliente', COUNT(*) FROM dim_cliente
UNION ALL SELECT 'dim_data', COUNT(*) FROM dim_data
UNION ALL SELECT 'fct_vendas', COUNT(*) FROM fct_vendas;

-- KPI Principal: Faturamento por Categoria e Região
SELECT
    p.ds_categoria,
    f.ds_regiao,
    SUM(f.vl_total)  AS faturamento_total,
    COUNT(*)         AS qtd_vendas,
    AVG(f.vl_total)  AS ticket_medio
FROM fct_vendas f
JOIN dim_produto p ON f.sk_produto = p.sk_produto
GROUP BY p.ds_categoria, f.ds_regiao
ORDER BY faturamento_total DESC;
