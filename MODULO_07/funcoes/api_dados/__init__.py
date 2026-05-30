"""
Módulo 07 — Azure Functions e APIs para Dados
Função: fn_api_vendas — API REST que consulta o Synapse Dedicated Pool

Trigger: HTTP GET
URL:     /api/vendas?mes=01&ano=2024&regiao=Sul
Retorna: JSON com dados de vendas filtrados

Pré-requisito:
    - Function App com Managed Identity habilitada
    - Role 'Storage Blob Data Reader' no ADLS
    - Synapse pool-dw-curso ONLINE
    - pip install azure-functions pyodbc azure-identity
"""

import azure.functions as func
import pyodbc
import json
import os
import logging
from azure.identity import ManagedIdentityCredential

# ─── CONFIGURAÇÃO ────────────────────────────────────────────

def get_synapse_connection():
    """Cria conexão com Synapse Dedicated Pool via Managed Identity."""
    server   = os.environ.get("SYNAPSE_SERVER",   "syn-dados-curso.sql.azuresynapse.net")
    database = os.environ.get("SYNAPSE_DATABASE", "pool-dw-curso")

    conn_str = (
        f"DRIVER={{ODBC Driver 18 for SQL Server}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"Authentication=ActiveDirectoryMsi;"
        f"Encrypt=yes;"
        f"TrustServerCertificate=no;"
    )
    return pyodbc.connect(conn_str, timeout=30)


# ─── HANDLER PRINCIPAL ───────────────────────────────────────

def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    GET /api/vendas
    Query params:
        mes    (int, opcional): mês (1-12)
        ano    (int, opcional): ano (ex: 2024)
        regiao (str, opcional): Sul, Sudeste, Nordeste, Norte, Centro-Oeste
        canal  (str, opcional): site, app-mobile, marketplace, loja-fisica
        top    (int, opcional): máximo de registros (padrão: 100, máx: 1000)
    """
    logging.info("fn_api_vendas: requisição recebida")

    # Extrair parâmetros
    mes    = req.params.get("mes")
    ano    = req.params.get("ano",    "2024")
    regiao = req.params.get("regiao")
    canal  = req.params.get("canal")
    top    = min(int(req.params.get("top", "100")), 1000)

    # Montar filtros SQL dinamicamente (usando parâmetros para evitar SQL injection)
    filtros = ["f.ds_status = 'concluida'"]
    params  = []

    if ano:
        filtros.append("d.nr_ano = ?")
        params.append(int(ano))

    if mes:
        filtros.append("d.nr_mes = ?")
        params.append(int(mes))

    if regiao:
        filtros.append("f.ds_regiao = ?")
        params.append(regiao)

    if canal:
        filtros.append("f.ds_canal = ?")
        params.append(canal)

    where_clause = "WHERE " + " AND ".join(filtros)

    query = f"""
        SELECT TOP {top}
            d.dt_data        AS data,
            p.nm_produto     AS produto,
            p.ds_categoria   AS categoria,
            c.nm_cliente     AS cliente,
            c.ds_regiao      AS regiao,
            f.ds_canal       AS canal,
            f.qt_quantidade  AS quantidade,
            f.vl_total       AS valor_total
        FROM fct_vendas f
        JOIN dim_data    d ON f.sk_data    = d.sk_data
        JOIN dim_produto p ON f.sk_produto = p.sk_produto
        JOIN dim_cliente c ON f.sk_cliente = c.sk_cliente
        {where_clause}
        ORDER BY d.dt_data DESC, f.vl_total DESC
    """

    try:
        conn    = get_synapse_connection()
        cursor  = conn.cursor()
        cursor.execute(query, params)
        colunas = [col[0] for col in cursor.description]
        linhas  = cursor.fetchall()

        resultados = [dict(zip(colunas, linha)) for linha in linhas]

        # Serializar datas para string
        for r in resultados:
            for k, v in r.items():
                if hasattr(v, "isoformat"):
                    r[k] = v.isoformat()

        resposta = {
            "total":   len(resultados),
            "filtros": {
                "ano": ano, "mes": mes, "regiao": regiao, "canal": canal
            },
            "dados": resultados
        }

        conn.close()
        logging.info(f"fn_api_vendas: retornando {len(resultados)} registros")

        return func.HttpResponse(
            body        = json.dumps(resposta, ensure_ascii=False, indent=2),
            status_code = 200,
            mimetype    = "application/json"
        )

    except Exception as e:
        logging.error(f"fn_api_vendas: erro — {e}")
        return func.HttpResponse(
            body        = json.dumps({"erro": str(e)}, ensure_ascii=False),
            status_code = 500,
            mimetype    = "application/json"
        )
