import requests
import json
import os

def _load_telegram_credentials():
    """Tìm settings.json ở publish/workspace/bin và trả về (bot_token, chat_id)."""
    tool_root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    candidates = [
        os.path.join(tool_root, "settings.json"),
        os.path.join(os.getcwd(), "settings.json"),
        os.path.join(tool_root, "bin", "Debug", "net9.0-windows", "settings.json"),
        os.path.join(tool_root, "bin", "Release", "net9.0-windows", "settings.json"),
        os.path.abspath("settings.json"),
    ]
    seen = set()
    for candidate in candidates:
        norm = os.path.normcase(os.path.abspath(candidate))
        if norm in seen:
            continue
        seen.add(norm)
        if not os.path.exists(candidate):
            continue
        try:
            with open(candidate, "r", encoding="utf-8") as f:
                settings = json.load(f)
            bot_token = str(settings.get("telegramBotToken", "")).strip()
            chat_id = str(settings.get("telegramChatId", "")).strip()
            if bot_token and chat_id:
                return bot_token, chat_id
        except Exception:
            continue
    return "", ""


def send_telegram_message(text):
    """
    Gửi thông báo Telegram sử dụng cấu hình từ settings.json
    """
    try:
        bot_token, chat_id = _load_telegram_credentials()

        if not bot_token or not chat_id:
            return False

        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        response = requests.post(
            url,
            data={
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML"
            },
            timeout=10
        )
        return response.status_code == 200
    except Exception as e:
        print(f"Lỗi khi gửi thông báo Telegram: {e}")
        return False
