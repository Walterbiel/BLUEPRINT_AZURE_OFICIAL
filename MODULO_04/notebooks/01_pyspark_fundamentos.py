# Databricks notebook source
# Módulo 04 — Azure Databricks e Apache Spark
# Notebook 01: Raw → Curated (PySpark Fundamentos)
#
# ANTES DE EXECUTAR:
# 1. Crie o cluster "cluster-curso-dados" (Databricks UI → Computação → Criar computação)
# 2. Configure o acesso ao ADLS (veja README.md do Módulo 04)
# 3. Faça upload dos arquivos CSV do M02 para raw/ no ADLS

# COMMAND ----------
# MAGIC %md
# MAGIC ## Configuração — Acesso ao ADLS Gen2
# MAGIC Configure as variáveis abaixo com os nomes do seu ambiente.

# COMMAND ----------

STORAGE_ACCOUNT = "stdadoscurso"
RAW_CONTAINER   = "raw"
CURATED_CONTAINER = "curated"

# Configurar autenticação via Managed Identity (OAuth)
spark.conf.set(
    f"fs.azure.account.auth.type.{STORAGE_ACCOUNT}.dfs.core.windows.net",
    "OAuth"
)
spark.conf.set(
    f"fs.azure.account.oauth.provider.type.{STORAGE_ACCOUNT}.dfs.core.windows.net",
    "org.apache.hadoop.fs.azurebfs.oauth2.MsiTokenProvider"
)

# Caminhos base
raw_path     = f"abfss://{RAW_CONTAINER}@{STORAGE_ACCOUNT}.dfs.core.windows.net"
curated_path = f"abfss://{CURATED_CONTAINER}@{STORAGE_ACCOUNT}.dfs.core.windows.net"

print(f"✅ Acesso configurado para: {STORAGE_ACCOUNT}")

# COMMAND ----------
# MAGIC %md
# MAGIC ## 1. Leitura dos Dados Brutos (raw/)
# MAGIC Lemos o CSV de vendas exatamente como está — sem modificar dados originais.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.types import *

# Ler CSV de vendas da camada raw
df_vendas_raw = spark.read.csv(
    f"{raw_path}/fonte=varejo/ano=2024/mes=01/",
    header=True,
    inferSchema=True,
    sep=","
)

print(f"📊 Registros lidos: {df_vendas_raw.count()}")
print(f"📋 Schema inferido:")
df_vendas_raw.printSchema()
df_vendas_raw.show(5, truncate=False)

# COMMAND ----------
# MAGIC %md
# MAGIC ## 2. Limpeza e Tipagem Explícita
# MAGIC Definimos schema rigoroso — não confiamos no inferSchema em produção.

# COMMAND ----------

df_vendas = (
    df_vendas_raw
    # Tipagem explícita
    .withColumn("id_venda",       F.col("id_venda").cast(IntegerType()))
    .withColumn("id_produto",     F.col("id_produto").cast(IntegerType()))
    .withColumn("id_cliente",     F.col("id_cliente").cast(IntegerType()))
    .withColumn("dt_venda",       F.to_timestamp("dt_venda", "yyyy-MM-dd HH:mm:ss"))
    .withColumn("quantidade",     F.col("quantidade").cast(IntegerType()))
    .withColumn("valor_unitario", F.col("valor_unitario").cast(DoubleType()))
    .withColumn("valor_total",    F.col("valor_total").cast(DoubleType()))
    # Colunas de particionamento derivadas
    .withColumn("ano",  F.year("dt_venda"))
    .withColumn("mes",  F.month("dt_venda"))
    # Filtrar registros inválidos
    .filter(F.col("id_venda").isNotNull())
    .filter(F.col("valor_total") > 0)
    .filter(F.col("status") == "concluida")
)

print(f"📊 Registros após limpeza: {df_vendas.count()}")
df_vendas.show(5)

# COMMAND ----------
# MAGIC %md
# MAGIC ## 3. Transformações Analíticas Básicas

# COMMAND ----------

# Aggregação por categoria de produto (join com dados de produto)
df_produtos_raw = spark.read.csv(
    f"{raw_path}/fonte=catalogo/",
    header=True,
    inferSchema=True
)

df_resumo = (
    df_vendas
    .join(df_produtos_raw, on="id_produto", how="left")
    .groupBy("categoria", "regiao", "ano", "mes")
    .agg(
        F.count("id_venda").alias("qtd_vendas"),
        F.sum("valor_total").alias("faturamento"),
        F.avg("valor_total").alias("ticket_medio"),
        F.countDistinct("id_cliente").alias("clientes_unicos")
    )
    .orderBy("faturamento", ascending=False)
)

df_resumo.show(10)

# COMMAND ----------
# MAGIC %md
# MAGIC ## 4. Escrita na Camada Curated (Parquet particionado)
# MAGIC A camada curated recebe dados limpos, tipados e particionados por data.

# COMMAND ----------

(
    df_vendas
    .write
    .mode("overwrite")
    .partitionBy("ano", "mes")
    .parquet(f"{curated_path}/vendas/")
)

print("✅ Dados escritos em curated/vendas/ particionado por ano/mes")

# Verificar arquivos gerados
display(
    dbutils.fs.ls(f"{curated_path}/vendas/ano=2024/mes=1/")
)

# COMMAND ----------
# MAGIC %md
# MAGIC ## 5. Verificação — Ler da Camada Curated
# MAGIC Confirmamos que os dados estão corretos após escrita.

# COMMAND ----------

df_verificacao = spark.read.parquet(f"{curated_path}/vendas/ano=2024/mes=1/")
print(f"📊 Registros em curated: {df_verificacao.count()}")
print(f"💰 Faturamento total: R$ {df_verificacao.agg(F.sum('valor_total')).collect()[0][0]:,.2f}")
df_verificacao.printSchema()
