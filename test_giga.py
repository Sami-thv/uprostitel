
import os
from dotenv import load_dotenv
from gigachat import GigaChat

load_dotenv()

credentials = os.getenv("GIGACHAT_CREDENTIALS")

if not credentials:
    raise RuntimeError("Не найден GIGACHAT_CREDENTIALS в .env")

print("Подключаемся к GigaChat-3-Pro...")

with GigaChat(
    credentials=credentials,
    scope=os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
    model="GigaChat-3-Pro",
    ca_bundle_file="russian_trusted_root_ca_pem.crt",
    base_url="https://api.giga.chat/v1"
) as client:

    response = client.chat.create(
        "Привет! Объясни простыми словами, что такое приказ университета."
    )

    print("\nОтвет модели:")
    print(response)

print("\nТест завершён!")
