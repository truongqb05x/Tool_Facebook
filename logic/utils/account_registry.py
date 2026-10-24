# -*- coding: utf-8 -*-
import os
import json
import threading
import random
from utils.driver_utils import load_user_agents, get_random_ua, resolve_resource_path

# Constants
ACCOUNT_PROXY_FILE = resolve_resource_path("account_proxy.json")
ACCOUNT_KIOT_FILE = resolve_resource_path("account_kiot.json")
ACCOUNT_UA_FILE = resolve_resource_path("account_ua.json")
ACCOUNT_MOBILE_UA_FILE = resolve_resource_path("account_mobile_ua.json")

# Locks
PROXY_MAP_LOCK = threading.Lock()
KIOT_MAP_LOCK = threading.Lock()
UA_MAP_LOCK = threading.Lock()

def load_proxy_mapping():
    """Tải mapping UID -> Proxy từ JSON"""
    with PROXY_MAP_LOCK:
        if os.path.exists(ACCOUNT_PROXY_FILE):
            try:
                with open(ACCOUNT_PROXY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                return {}
        return {}

def save_proxy_mapping(mapping):
    """Lưu mapping UID -> Proxy vào JSON"""
    with PROXY_MAP_LOCK:
        os.makedirs(os.path.dirname(ACCOUNT_PROXY_FILE), exist_ok=True)
        with open(ACCOUNT_PROXY_FILE, "w", encoding="utf-8") as f:
            json.dump(mapping, f, indent=4)

def load_kiot_mapping():
    """Tải mapping UID -> Kiot Key từ JSON"""
    with KIOT_MAP_LOCK:
        if os.path.exists(ACCOUNT_KIOT_FILE):
            try:
                with open(ACCOUNT_KIOT_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                return {}
        return {}

def save_kiot_mapping(mapping):
    """Lưu mapping UID -> Kiot Key vào JSON"""
    with KIOT_MAP_LOCK:
        os.makedirs(os.path.dirname(ACCOUNT_KIOT_FILE), exist_ok=True)
        with open(ACCOUNT_KIOT_FILE, "w", encoding="utf-8") as f:
            json.dump(mapping, f, indent=4)

def load_ua_mapping(is_mobile=False):
    """Tải mapping UID -> UserAgent từ JSON"""
    with UA_MAP_LOCK:
        file_path = ACCOUNT_MOBILE_UA_FILE if is_mobile else ACCOUNT_UA_FILE
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                return {}
        return {}

def save_ua_mapping(mapping, is_mobile=False):
    """Lưu mapping UID -> UserAgent vào JSON"""
    with UA_MAP_LOCK:
        file_path = ACCOUNT_MOBILE_UA_FILE if is_mobile else ACCOUNT_UA_FILE
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(mapping, f, indent=4)

def get_assigned_ua(uid, mapping, is_mobile=False):
    """Lấy UserAgent đã gán hoặc gán mới từ file useragent.txt (hoặc useragent_mobie.txt nếu mobile). Mặc định là www (desktop)."""
    if uid in mapping:
        return mapping[uid]
    
    # Nếu chưa có, lấy ngẫu nhiên 1 cái từ file tương ứng rồi cố định luôn
    uas = load_user_agents(is_mobile=is_mobile)
    if not uas and not is_mobile:
        from utils.driver_utils import DEFAULT_DESKTOP_UA
        uas = [DEFAULT_DESKTOP_UA]
        
    if uas:
        new_ua = get_random_ua(uas)
        if new_ua:
            mapping[uid] = new_ua
            save_ua_mapping(mapping, is_mobile=is_mobile)
            return new_ua
    return None

def load_mobile_ua_mapping():
    return load_ua_mapping(is_mobile=True)

def get_assigned_mobile_ua(uid, mapping):
    return get_assigned_ua(uid, mapping, is_mobile=True)

def get_assigned_proxy(uid, all_proxies, mapping):
    """Lấy proxy đã gán hoặc gán proxy mới duy nhất cho UID"""
    if not all_proxies:
        return None
        
    if uid in mapping:
        return mapping[uid]
    
    # Tìm proxy chưa được gán cho ai
    assigned_proxies = set(mapping.values())
    for proxy in all_proxies:
        proxy_str = f"{proxy['host']}:{proxy['port']}:{proxy['user']}:{proxy['pass']}"
        if proxy_str not in assigned_proxies:
            mapping[uid] = proxy_str
            save_proxy_mapping(mapping)
            return proxy_str
            
    # Nếu hết proxy mới, dùng đại một cái
    print(f"⚠️ Hết proxy duy nhất cho UID {uid}, chọn ngẫu nhiên...")
    if all_proxies:
        p = random.choice(all_proxies)
        return f"{p['host']}:{p['port']}:{p['user']}:{p['pass']}"
    return None

def get_assigned_kiot(uid, all_keys, mapping):
    """Lấy Kiot Key đã gán hoặc gán mới duy nhất cho UID"""
    if not all_keys:
        return None
        
    if uid in mapping:
        return mapping[uid]
    
    assigned_keys = set(mapping.values())
    for key in all_keys:
        if key not in assigned_keys:
            mapping[uid] = key
            save_kiot_mapping(mapping)
            return key
            
    print(f"⚠️ Hết Kiot Key duy nhất cho UID {uid}, chọn ngẫu nhiên...")
    if all_keys:
        k = random.choice(all_keys)
        return k
    return None

def parse_proxy_str(proxy_str):
    if not proxy_str: return None
    parts = proxy_str.split(":")
    if len(parts) == 2:
        return {"host": parts[0], "port": parts[1], "user": "1", "pass": "1"}
    elif len(parts) >= 4:
        return {"host": parts[0], "port": parts[1], "user": parts[2], "pass": parts[3]}
    return None

def resolve_task_proxy(uid, raw_proxy_field="", task_config=None, cycle_count=1):
    """
    Đồng bộ logic phân giải proxy hoàn toàn với task_runner.py / TabSpamGroup:
    1. ProxyMethod từ Settings:
       - 0: Không dùng proxy từ Settings -> Dùng proxy sẵn có từ cột proxy của account đó, nếu trống thì không gán proxy (DIRECT)
       - 1: Proxy Tĩnh từ ProxyList (round-robin theo SelectedAccounts)
       - 2: KiotProxy động (theo KiotProxyKey có cache & reset DCOM)
    2. Fallback sang proxy gắn theo tài khoản nếu proxy_method == 0 hoặc chưa có proxy từ Settings.
    """
    proxy_config = None
    proxy_str = None

    if raw_proxy_field and raw_proxy_field.strip().upper() in ("DIRECT", "NONE", "NULL"):
        raw_proxy_field = ""

    if task_config:
        proxy_method = task_config.get("ProxyMethod", 0)
        if proxy_method == 1:  # Tĩnh
            proxy_list = task_config.get("ProxyList", [])
            if proxy_list:
                selected_accounts = task_config.get("SelectedAccounts", [])
                try:
                    acc_index = selected_accounts.index(uid)
                except ValueError:
                    acc_index = 0
                proxy_str = proxy_list[acc_index % len(proxy_list)]
                proxy_config = parse_proxy_str(proxy_str)
        elif proxy_method == 2:  # KiotProxy
            kiot_key = task_config.get("KiotProxyKey", "")
            is_reset_dcom = task_config.get("IsResetDcom", False)
            reset_dcom_after = task_config.get("ResetDcomAfter", 2)
            if kiot_key:
                from utils.kiot_proxy import get_new_kiot_proxy, parse_kiot_proxy_string
                from core.globals import KIOT_PROXY_LOCK, KIOT_PROXY_CACHE
                kiot_proxy_str = None
                with KIOT_PROXY_LOCK:
                    cached = KIOT_PROXY_CACHE.get(kiot_key)
                    need_new = False
                    if not cached:
                        need_new = True
                    else:
                        if not is_reset_dcom:
                            need_new = False
                        else:
                            if cached.get("last_turn") != cycle_count:
                                turns_used = cached.get("turns_used", 1)
                                if turns_used >= reset_dcom_after:
                                    need_new = True
                                else:
                                    cached["last_turn"] = cycle_count
                                    cached["turns_used"] = turns_used + 1
                                    need_new = False
                            else:
                                need_new = False

                    if need_new:
                        kiot_proxy_str = get_new_kiot_proxy(kiot_key)
                        if kiot_proxy_str:
                            KIOT_PROXY_CACHE[kiot_key] = {
                                "proxy": kiot_proxy_str,
                                "last_turn": cycle_count,
                                "turns_used": 1
                            }
                    else:
                        kiot_proxy_str = cached.get("proxy") if cached else None

                if kiot_proxy_str:
                    proxy_config = parse_kiot_proxy_string(kiot_proxy_str)
                    proxy_str = kiot_proxy_str
        else:
            # proxy_method == 0 ("Không dùng" từ Settings):
            # Không gán proxy từ Settings. Dùng proxy sẵn có từ cột proxy của account.
            # Nếu trống thì không gán proxy (chạy Direct).
            pass

    # Fallback sang proxy riêng gắn theo tài khoản nếu chưa có proxy từ Settings
    if not proxy_config and raw_proxy_field:
        raw_proxy_clean = raw_proxy_field.strip()
        if ":" not in raw_proxy_clean and len(raw_proxy_clean) > 10:
            from utils.kiot_proxy import get_new_kiot_proxy, parse_kiot_proxy_string
            from core.globals import KIOT_PROXY_LOCK, KIOT_PROXY_CACHE
            assigned_kiot_key = raw_proxy_clean
            kiot_proxy_str = None
            with KIOT_PROXY_LOCK:
                cached = KIOT_PROXY_CACHE.get(assigned_kiot_key)
                if not cached:
                    kiot_proxy_str = get_new_kiot_proxy(assigned_kiot_key)
                    if kiot_proxy_str:
                        KIOT_PROXY_CACHE[assigned_kiot_key] = {"proxy": kiot_proxy_str}
                else:
                    kiot_proxy_str = cached.get("proxy")
            if kiot_proxy_str:
                proxy_config = parse_kiot_proxy_string(kiot_proxy_str)
                proxy_str = kiot_proxy_str
        else:
            proxy_str = raw_proxy_clean
            proxy_config = parse_proxy_str(proxy_str)

    if not proxy_config or proxy_config == "DIRECT":
        proxy_config = None
        proxy_str = "Direct"

    return proxy_config, proxy_str
