"""Send a WhatsApp Cloud API template for a new price alert."""

import argparse
from decimal import Decimal
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re

DATA = Path(__file__).resolve().parent / "panel" / "veri.json"


def configuration(raw):
    config = json.loads(raw)
    if not isinstance(config, dict):
        raise ValueError
    formats = {
        "access_token": r"[!-~]+",
        "phone_number_id": r"[0-9]{5,30}",
        "recipient": r"[1-9][0-9]{6,14}",
    }
    for key, pattern in formats.items():
        value = config.get(key)
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ValueError
    return config


def alert_parameters(data):
    alerts = [item for item in data["indirimler"] if item["tarih"] == data["tarama"]]
    if not alerts:
        return None
    best = max(alerts, key=lambda item: 1 - Decimal(item["fiyat"]) / item["referans"])
    product = " ".join(best["ad"].split())[:120]
    price = f'{Decimal(best["fiyat"]) / 100:,.2f}'.translate(str.maketrans(",.", ".,"))
    return str(len(alerts)), product, f"{price} TL"


def send(config, values):
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": config["recipient"],
        "type": "template",
        "template": {
            "name": "telefon_indirim_bildirimi",
            "language": {"code": "tr"},
            "components": [{
                "type": "body",
                "parameters": [{"type": "text", "text": value} for value in values],
            }],
        },
    }
    connection = HTTPSConnection("graph.facebook.com", timeout=20)
    try:
        connection.request(
            "POST", f'/v24.0/{config["phone_number_id"]}/messages',
            body=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f'Bearer {config["access_token"]}',
                "Content-Type": "application/json",
            },
        )
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            print(f"Meta WhatsApp isteğini reddetti (HTTP {response.status}).")
            return 1
        result = json.loads(response.read(65_536))
        if not result.get("messages", [{}])[0].get("id"):
            print("Meta geçerli bir WhatsApp mesaj kimliği döndürmedi.")
            return 1
    except (OSError, HTTPException, ValueError, AttributeError, IndexError):
        print("Meta WhatsApp API yanıtı doğrulanamadı.")
        return 1
    finally:
        connection.close()
    print("WhatsApp isteği Meta tarafından kabul edildi.")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    raw = os.environ.get("WHATSAPP_CLOUD_CONFIG")
    if not raw:
        print("WhatsApp gönderim ayarı henüz eklenmedi.")
        return int(args.test)
    values = ("1", "Test bildirimi", "0,00 TL") if args.test else alert_parameters(
        json.loads(DATA.read_text(encoding="utf-8"))
    )
    if values is None:
        print("Bu taramada WhatsApp bildirimi gerektiren yeni indirim yok.")
        return 0
    try:
        config = configuration(raw)
    except ValueError:
        print("WhatsApp gönderim ayarının biçimi geçersiz.")
        return 1
    return send(config, values)


if __name__ == "__main__":
    raise SystemExit(main())
