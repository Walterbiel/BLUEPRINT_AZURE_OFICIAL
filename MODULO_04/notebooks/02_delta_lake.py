# Databricks notebook source
# Módulo 04 — Azure Databricks e Apache Spark
# Notebook 02: Curated → Analytics com Delta Lake
#
# PRÉ-REQUISITO: Executar notebook 01_pyspark_fundamentos.py primeiro

# COMMAND ----------
# MAGIC %md
# MAGIC ## Configuração

# COMMAND ----------

STORAGE_ACCOUNT    = "stdadoscurso"
CURATED_CONTAINER  = "curated"
ANALYTICS_CONTAINER = "analytics"

spark.conf.set(
    f"fs.azure.account.auth.type.{STORAGE_ACCOUNT}.dfs.core.windows.net",
    "OAuth"
)
spark.conf.set(
    f"fs.azure.account.oauth.provider.type.{STORAGE_ACCOUNT}.dfs.core.windows.net",
    "org.apache.hadoop.fs.azurebfs.oauth2.MsiTokenProvider"
)

curated_path   = f"abfss://{CURATED_CONTAINER}@{STORAGE_ACCOUNT}.dfs.core.windows.net"
analytics_path = f"abfss://{ANALYTICS_CONTAINER}@{STORAGE_ACCOUNT}.dfs.core.windows.net"

# COMMAND ----------
# MAGIC %md
# MAGIC ## 1. Criar Tabela Delta — fct_vendas
# MAGIC Delta Lake adiciona ACID, time travel e schema enforcement sobre Parquet.

# COMMAND ----------

from pyspark.sql import functions as F
from delta.tables import DeltaTable

# Ler da camada curated
df_vendas = spark.read.parquet(f"{curated_path}/vendas/")

# Escrever como Delta Lake na camada analytics
(
    df_vendas
    .write
    .format("delta")
    .mode("overwrite")
    .partitionBy("ano", "mes")
    .save(f"{analytics_path}/fct_vendas/")
)

print("✅ Tabela Delta fct_vendas criada em analytics/")

# COMMAND ----------
# MAGIC %md
# MAGIC ## 2. Registrar no Catálogo Databricks SQL
# MAGIC Tabelas registradas ficam visíveis no Databricks SQL e podem ser consultadas por outros serviços.

# COMMAND ----------

spark.sql(f"""
    CREATE TABLE IF NOT EXISTS default.fct_vendas
    USING DELTA
    LOCATION '{analytics_path}/fct_vendas/'
""")

spark.sql("SELECT COUNT(*), SUM(valor_total) FROM default.fct_vendas").show()

# COMMAND ----------
# MAGIC %md
# MAGIC ## 3. MERGE — Upsert Incremental
# MAGIC MERGE é o padrão para carga incremental: atualiza registros existentes e insere novos.

# COMMAND ----------

# Simular novos dados chegando (ex: vendas do dia 31 com correção de valor)
df_novos = spark.createDataFrame([
    (1,    101, 1002, "2024-01-02 09:15:00", 1, 3499.90, 3499.90, "site",     "concluida", "Sudeste", 2024, 1),
    (999,  103, 1010, "2024-01-31 23:59:00", 2, 9499.90, 18999.80,"site",     "concluida", "Sudeste", 2024, 1),
    (1000, 105, 1005, "2024-01-31 22:00:00", 1, 499.90,  499.90,  "app-mobile","concluida","Sul",     2024, 1),
], ["id_venda","id_produto","id_cliente","dt_venda","quantidade","valor_unitario","valor_total","canal","status","regiao","ano","mes"])

df_novos = df_novos.withColumn("dt_venda", F.to_timestamp("dt_venda"))

# MERGE: atualiza se id_venda existe, insere se não existe
delta_table = DeltaTable.forPath(spark, f"{analytics_path}/fct_vendas/")

delta_table.alias("destino").merge(
    df_novos.alias("origem"),
    "destino.id_venda = origem.id_venda"
).whenMatchedUpdateAll(
).whenNotMatchedInsertAll(
).execute()

print(f"✅ MERGE executado. Total: {spark.read.format('delta').load(f'{analytics_path}/fct_vendas/').count()} registros")

# COMMAND ----------
# MAGIC %md
# MAGIC ## 4. Time Travel — Consultar Versões Anteriores
# MAGIC Delta Lake mantém histórico de todas as operações — permite "desfazer" ou auditar mudanças.

# COMMAND ----------

# Ver histórico de operações
delta_table.history().select("version", "timestamp", "operation", "operationParameters").show(truncate=False)

# COMMAND ----------

# Ler versão anterior (antes do MERGE)
df_versao_0 = spark.read.format("delta").option("versionAsOf", 0).load(f"{analytics_path}/fct_vendas/")
print(f"Versão 0 (original): {df_versao_0.count()} registros")

df_versao_atual = spark.read.format("delta").load(f"{analytics_path}/fct_vendas/")
print(f"Versão atual (pós-merge): {df_versao_atual.count()} registros")

# COMMAND ----------
# MAGIC %md
# MAGIC ## 5. OPTIMIZE + ZORDER — Compactação e Ordenação para Performance

# COMMAND ----------

# OPTIMIZE: compacta small files em arquivos maiores (reduz overhead de metadata)
# ZORDER: ordena dados por colunas de filtro frequente (melhora partition pruning)
spark.sql(f"""
    OPTIMIZE delta.`{analytics_path}/fct_vendas/`
    ZORDER BY (id_produto, regiao)
""")

print("✅ OPTIMIZE + ZORDER executado")
print("📊 Detalhes do Delta:")
spark.sql(f"DESCRIBE DETAIL delta.`{analytics_path}/fct_vendas/`").select(
    "numFiles", "sizeInBytes", "partitionColumns"
).show()

# COMMAND ----------
# MAGIC %md
# MAGIC ## 6. Verificação Final
# MAGIC Confirmamos que os dados estão prontos para o Synapse (Módulo 05).

# COMMAND ----------

df_final = spark.read.format("delta").load(f"{analytics_path}/fct_vendas/")
print(f"📊 Total de registros: {df_final.count()}")
print(f"💰 Faturamento total: R$ {df_final.filter(df_final.status == 'concluida').agg(F.sum('valor_total')).collect()[0][0]:,.2f}")
print(f"\n🔍 Faturamento por região:")
df_final.groupBy("regiao").agg(
    F.count("id_venda").alias("qtd_vendas"),
    F.sum("valor_total").alias("faturamento")
).orderBy("faturamento", ascending=False).show()

# COMMAND ----------
# MAGIC %md
# MAGIC ## ✅ Próximo Passo: Módulo 05 — Azure Synapse Analytics
# MAGIC O Synapse vai consumir `analytics/fct_vendas/` via OPENROWSET e COPY INTO.
