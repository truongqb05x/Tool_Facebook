# file_utils.py
import json
import os
def read_file(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return [l.strip() for l in f if l.strip()]
    except:
        return []

def write_file(path, lines):
    with open(path, "w", encoding="utf-8") as f:
        for l in lines:
            f.write(l + "\n")

def append_file(path, line):
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def get_valid_tokens_from_accounts(accounts_path):
    import json
    valid_tokens = []
    try:
        with open(accounts_path, 'r', encoding='utf-8') as f:
            accounts_data = json.load(f)
            for acc in accounts_data.get("Accounts", []):
                t = acc.get("Token", "").strip()
                if t:
                    valid_tokens.append(acc)
    except:
        pass
    return valid_tokens

def remove_token_from_accounts(accounts_path, uid):
    import json
    try:
        with open(accounts_path, 'r', encoding='utf-8') as f:
            accounts_data = json.load(f)
            
        modified = False
        for acc in accounts_data.get("Accounts", []):
            if acc.get("Uid") == uid:
                acc["Token"] = ""
                modified = True
                
        if modified:
            with open(accounts_path, 'w', encoding='utf-8') as fw:
                json.dump(accounts_data, fw, ensure_ascii=False, indent=2)
    except:
        pass

def update_account_cookie(uid, cookie_str):
    candidates = [
        os.path.join(os.getcwd(), "accounts.json"),
        os.path.join(os.path.dirname(os.getcwd()), "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "accounts.json"),
        "accounts.json"
    ]
    accounts_path = None
    for p in candidates:
        if os.path.exists(p):
            accounts_path = p
            break

    if not accounts_path:
        return

    try:
        with open(accounts_path, 'r', encoding='utf-8') as f:
            app_data = json.load(f)
            
        modified = False
        accounts = app_data.get("Accounts", [])
        for acc in accounts:
            if acc.get("Uid") == uid:
                acc["Cookie"] = cookie_str
                modified = True
                break
                
        if modified:
            with open(accounts_path, 'w', encoding='utf-8') as fw:
                json.dump(app_data, fw, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[{uid}] Lỗi khi cập nhật cookie vào accounts.json: {e}")

def update_account_note(uid, note_str):
    if not uid:
        return
    candidates = [
        os.path.join(os.getcwd(), "accounts.json"),
        os.path.join(os.path.dirname(os.getcwd()), "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "accounts.json"),
        "accounts.json"
    ]
    accounts_path = None
    for p in candidates:
        if os.path.exists(p):
            accounts_path = p
            break

    target = str(uid).strip()
    if not accounts_path:
        print(f"[{target}] UI_NOTE|{note_str}", flush=True)
        return

    try:
        with open(accounts_path, 'r', encoding='utf-8') as f:
            app_data = json.load(f)
            
        modified = False
        accounts = app_data.get("Accounts", [])
        for acc in accounts:
            if str(acc.get("Uid", "")).strip() == target or str(acc.get("UserName", "")).strip() == target:
                existing_note = acc.get("Note", "") or ""
                if existing_note:
                    if note_str not in existing_note:
                        acc["Note"] = f"{existing_note} | {note_str}"
                        modified = True
                else:
                    acc["Note"] = note_str
                    modified = True
                break
                
        if modified:
            with open(accounts_path, 'w', encoding='utf-8') as fw:
                json.dump(app_data, fw, ensure_ascii=False, indent=2)
            print(f"[{target}] Đã cập nhật note '{note_str}' vào accounts.json.")
        print(f"[{target}] UI_NOTE|{note_str}", flush=True)
    except Exception as e:
        print(f"[{target}] Lỗi khi cập nhật note vào accounts.json: {e}")
        print(f"[{target}] UI_NOTE|{note_str}", flush=True)


def resolve_user_agent_and_cookies(cookie_str, uid, is_mobile_task=False):
    """
    Xử lý tách cookie và User-Agent từ chuỗi cookie_str và uid:
    - Trích xuất useragent từ cookie (giải mã Base64 nếu có).
    - Tách danh sách actual_cookies (loại bỏ useragent).
    - Nếu là task mobile: lấy UA từ file useragent_mobie.txt.
    - Nếu là WWW / Desktop: đảm bảo dùng Desktop UA chuẩn (từ mapping hoặc DEFAULT_DESKTOP_UA).
    Trả về: (user_agent, actual_cookies)
    """
    import base64
    from utils.account_registry import (
        load_mobile_ua_mapping, get_assigned_mobile_ua,
        load_ua_mapping, get_assigned_ua
    )
    from utils.driver_utils import DEFAULT_DESKTOP_UA

    user_agent = None
    actual_cookies = []
    for c in (cookie_str or "").split(";"):
        c = c.strip()
        if not c:
            continue
        if "=" in c:
            k, v = c.split("=", 1)
            k = k.strip()
            v = v.strip()
            if k.lower() == "useragent":
                # Chỉ dùng UA trong file account khi đang ở chế độ www bình thường
                if not is_mobile_task:
                    try:
                        # Thử giải mã Base64 (vì account.txt thường encode UA)
                        user_agent = base64.b64decode(v).decode('utf-8')
                    except Exception:
                        user_agent = v
            else:
                actual_cookies.append({"name": k, "value": v})

    if is_mobile_task:
        # Khi chọn m: khởi tạo Chrome dùng UA từ file useragent_mobie.txt
        mapping_mobile_ua = load_mobile_ua_mapping()
        user_agent = get_assigned_mobile_ua(uid, mapping_mobile_ua)
    else:
        # MẶC ĐỊNH CHO TẤT CẢ CÁC TAB KHÁC & WWW: Luôn đảm bảo dùng Desktop UA
        # Nếu UA trong cookie không hợp lệ hoặc chứa chuỗi mobile (iphone/android/mobile), dùng Desktop UA chuẩn
        if not user_agent or any(m in user_agent.lower() for m in ["iphone", "android", "mobile"]):
            mapping_ua = load_ua_mapping()
            user_agent = get_assigned_ua(uid, mapping_ua)
            if not user_agent:
                user_agent = DEFAULT_DESKTOP_UA

    return user_agent, actual_cookies

