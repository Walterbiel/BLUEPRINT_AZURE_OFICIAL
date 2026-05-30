"""
Módulo 07 — Azure Functions e APIs para Dados
Função: fn_ingestao_diaria — Ingestão agendada de API externa

Trigger: Timer (Cron: 0 6 * * * — todo dia às 06h UTC)
Ação:    Chama a BrasilAPI e salva resultado em ADLS raw/

Pré-requisito:
    - Function App com Managed Identity habilitada
    - Role 'Storage Blob Data Contributor' no stdadoscurso
    - pip install azure-functions azure-storage-file-datalake azure-identity requests
"""

import azure.functions as func
import logging
import json
import os
import requests
from datetime import datetime, timezone
from azure.identity import ManagedIdentityCredential
from azure.storage.filedatalake import DataLakeServiceClient


# ─── CONFIGURAÇÃO ────────────────────────────────────────────

STORAGE_ACCOUNT = os.environ.get("STORAGE_ACCOUNT_NAME", "stdadoscurso")
API_BASE_URL    = "https://brasilapi.com.br/api"


def get_adls_client() -> DataLakeServiceClient:
    """Cria cliente ADLS Gen2 usando Managed Identity (sem senhas)."""
    credential = ManagedIdentityCredential()
    return DataLakeServiceClient(
        account_url = f"https://{STORAGE_ACCOUNT}.dfs.core.windows.net",
        credential  = credential
    )


def salvar_no_lake(dados: dict | list, caminho: str) -> None:
    """Salva dados JSON no ADLS Gen2."""
    client = get_adls_client()
    fs     = client.get_file_system_client("raw")

    # Criar diretório se não existir
    pasta  = "/".join(caminho.split("/")[:-1])
    try:
        fs.create_directory(pasta)
    except Exception:
        pass  # Diretório já existe

    # Upload do arquivo
    file_client = fs.get_file_client(caminho)
    conteudo    = json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8")
    file_client.upload_data(conteudo, overwrite=True)
    logging.info(f"✅ Salvo: raw/{caminho} ({len(conteudo)} bytes)")


# ─── HANDLER PRINCIPAL ───────────────────────────────────────

def main(timer: func.TimerRequest) -> None:
    """
    Executado todo dia às 06h UTC pelo Timer Trigger.
    Ingere cotações de moedas da BrasilAPI e salva em raw/.
    """
    now = datetime.now(timezone.utc)
    logging.info(f"fn_ingestao_diaria: iniciando em {now.isoformat()}")

    if timer.past_due:
        logging.warning("Timer com atraso — execução ocorreu após o horário agendado")

    # ─── Chamar BrasilAPI ────────────────────────────────────

    moedas = ["USD", "EUR", "GBP", "JPY", "BTC"]
    data_str = now.strftime("%Y-%m-%d")
    resultados = []

    for moeda in moedas:
        try:
            url = f"{API_BASE_URL}/taxas-conversao/v1/{moeda}/BRL"
            response = requests.get(url, timeout=10)
            response.raise_for_status()

            dados_moeda = response.json()
            dados_moeda["_meta"] = {
                "fonte":      "BrasilAPI",
                "dt_ingestao": now.isoformat(),
                "moeda":      moeda
            }
            resultados.append(dados_moeda)
            logging.info(f"✅ Cotação {moeda}/BRL obtida")

        except requests.RequestException as e:
            logging.warning(f"⚠️ Falha ao obter {moeda}/BRL: {e}")

    # ─── Salvar no ADLS ──────────────────────────────────────

    if resultados:
        timestamp_arquivo = now.strftime("%Y%m%d_%H%M%S")
        caminho = (
            f"fonte=api-brasilapi/"
            f"ano={now.year}/"
            f"mes={now.month:02d}/"
            f"dia={now.day:02d}/"
            f"cotacoes_{timestamp_arquivo}.json"
        )
        salvar_no_lake(resultados, caminho)
        logging.info(f"fn_ingestao_diaria: {len(resultados)}/{len(moedas)} cotações salvas")
    else:
        logging.error("fn_ingestao_diaria: nenhuma cotação obtida — verificar API")
