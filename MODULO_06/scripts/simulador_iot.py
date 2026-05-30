"""
Módulo 06 — Azure Data Explorer e IoT Hub
Simulador de Dispositivos IoT

Pré-requisito:
    pip install azure-iot-device

Configuração:
    1. Crie um dispositivo no IoT Hub (Portal → iothub-dados-curso → Dispositivos → + Adicionar)
    2. Copie a Cadeia de conexão do dispositivo
    3. Cole em DEVICE_CONNECTION_STRING abaixo

Execução:
    python simulador_iot.py
"""

import json
import time
import random
import os
from datetime import datetime, timezone

from azure.iot.device import IoTHubDeviceClient, Message

# ─── CONFIGURAÇÃO ────────────────────────────────────────────

# Cadeia de conexão copiada do Portal Azure → IoT Hub → Dispositivos → sensor-galpao-01
DEVICE_CONNECTION_STRING = os.environ.get(
    "IOT_DEVICE_CONNECTION_STRING",
    "HostName=iothub-dados-curso.azure-devices.net;DeviceId=sensor-galpao-01;SharedAccessKey=SUBSTITUA_PELA_SUA_CHAVE"
)

# Configurações de simulação
DISPOSITIVO_ID   = "sensor-galpao-01"
LOCALIZACAO      = "Galpão A - Setor Norte"
INTERVALO_SEG    = 2       # Enviar a cada 2 segundos
TOTAL_MENSAGENS  = 100     # Parar após N mensagens (0 = infinito)

# Limiares para simular anomalias
TEMP_NORMAL_MIN  = 18.0
TEMP_NORMAL_MAX  = 28.0
TEMP_ANOMALA_MAX = 45.0    # Temperatura de anomalia (1 em 20 eventos)
UMIDADE_MIN      = 40.0
UMIDADE_MAX      = 70.0

# ─── GERAÇÃO DE PAYLOAD ──────────────────────────────────────

def gerar_leitura(anomalia: bool = False) -> dict:
    """Gera uma leitura de sensor simulada."""
    if anomalia:
        temperatura = round(random.uniform(TEMP_ANOMALA_MAX - 5, TEMP_ANOMALA_MAX), 2)
        status = "alerta"
    else:
        temperatura = round(random.uniform(TEMP_NORMAL_MIN, TEMP_NORMAL_MAX), 2)
        status = "normal"

    return {
        "EventTime":   datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "DeviceId":    DISPOSITIVO_ID,
        "Temperatura": temperatura,
        "Umidade":     round(random.uniform(UMIDADE_MIN, UMIDADE_MAX), 2),
        "Localizacao": LOCALIZACAO,
        "Status":      status,
        "NumeroSerie": "SN-2024-001"
    }

# ─── ENVIO PARA IOT HUB ──────────────────────────────────────

def main():
    if "SUBSTITUA" in DEVICE_CONNECTION_STRING:
        print("❌ ERRO: Configure DEVICE_CONNECTION_STRING com a cadeia de conexão do Portal Azure.")
        print("   Portal → iothub-dados-curso → Dispositivos → sensor-galpao-01 → Cadeia de conexão primária")
        return

    print(f"🔌 Conectando ao IoT Hub...")
    client = IoTHubDeviceClient.create_from_connection_string(DEVICE_CONNECTION_STRING)
    client.connect()
    print(f"✅ Conectado! Enviando dados a cada {INTERVALO_SEG}s...")
    print(f"   Pressione Ctrl+C para parar.\n")

    contador = 0
    try:
        while TOTAL_MENSAGENS == 0 or contador < TOTAL_MENSAGENS:
            # Simular anomalia com probabilidade de 5% (1 em 20)
            is_anomalia = random.random() < 0.05

            payload = gerar_leitura(anomalia=is_anomalia)
            mensagem = Message(json.dumps(payload, ensure_ascii=False))
            mensagem.content_encoding = "utf-8"
            mensagem.content_type     = "application/json"

            # Adicionar propriedades customizadas para roteamento no IoT Hub
            mensagem.custom_properties["status"]      = payload["Status"]
            mensagem.custom_properties["dispositivo"] = DISPOSITIVO_ID

            client.send_message(mensagem)
            contador += 1

            emoji = "🚨" if is_anomalia else "📡"
            print(f"{emoji} [{contador:04d}] T={payload['Temperatura']}°C | "
                  f"U={payload['Umidade']}% | Status={payload['Status']}")

            time.sleep(INTERVALO_SEG)

    except KeyboardInterrupt:
        print(f"\n⏹️ Simulação encerrada. Total enviado: {contador} mensagens.")
    finally:
        client.disconnect()
        print("🔌 Desconectado do IoT Hub.")

if __name__ == "__main__":
    main()
