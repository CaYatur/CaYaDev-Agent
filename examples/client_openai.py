"""Tilvar API'sini resmi OpenAI Python istemcisiyle kullanma örnekleri.

pip install openai
set TILVAR_API_KEY=tlv_...   (PowerShell: $env:TILVAR_API_KEY="tlv_...")
"""
import json
import os

from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8800/v1", api_key=os.environ["TILVAR_API_KEY"])
MODEL = "tilvar"

# 1) Basit istek: sunucu araçları (web arama, hesap makinesi...) sunucuda otomatik çalışır
r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": "1234*5678 hesapla"}])
print(r.choices[0].message.content)
print("Kaynaklar:", getattr(r, "sources", None) or (r.model_extra or {}).get("sources"))

# 2) Stream
stream = client.chat.completions.create(model=MODEL, stream=True,
                                        messages=[{"role": "user", "content": "Bugün tarih ne?"}])
for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
    extra = chunk.model_extra or {}
    if extra.get("sources"):
        print("\nKaynaklar:", extra["sources"])
print()

# 3) İstemci aracı: sunucuda ÇALIŞMAZ, tool_calls olarak size döner
tools = [{"type": "function", "function": {
    "name": "siparis_durumu", "description": "Sipariş durumunu getirir",
    "parameters": {"type": "object", "properties": {"siparis_no": {"type": "string"}}, "required": ["siparis_no"]}}}]
messages = [{"role": "user", "content": "12345 numaralı siparişimin durumu ne? (siparis_durumu)"}]
r = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
msg = r.choices[0].message
if r.choices[0].finish_reason == "tool_calls":
    messages.append(msg.model_dump(exclude_none=True))
    for tc in msg.tool_calls:
        args = json.loads(tc.function.arguments)
        result = {"siparis_no": args.get("siparis_no"), "durum": "kargoda"}  # kendi kodunuz
        messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result, ensure_ascii=False)})
    r = client.chat.completions.create(model=MODEL, messages=messages, tools=tools)
print(r.choices[0].message.content)
