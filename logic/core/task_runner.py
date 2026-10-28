# -*- coding: utf-8 -*-
"""
Main Script: FB Spam Comment Group with Multi-threading & Persistent Proxies
"""
import time
import shutil
import os
import random
import json
import base64
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from selenium.webdriver.common.by import By

KIOT_PROXY_LOCK = threading.Lock()
KIOT_PROXY_CACHE = {}

from utils.helpers import (
    is_checkpoint, is_soft_checkpoint, safe_url, cleanup_seleniumwire,
    check_and_handle_checkpoint
)
from utils.driver_utils import create_driver
from config import config

# Modular imports
from utils.locks import FILE_LOCK
from utils.account_registry import (
    load_proxy_mapping, save_proxy_mapping,
    get_assigned_proxy, parse_proxy_str,
    load_kiot_mapping, get_assigned_kiot
)
from utils.kiot_proxy import get_new_kiot_proxy, parse_kiot_proxy_string
from utils.file_utils import resolve_user_agent_and_cookies
from actions.utils.login import login_with_credentials

from core.globals import *
from utils.helpers import get_profile_path
from core.mode_handlers import dispatch_execution_mode

def run_account_task(cookie_line, thread_index, max_comments, is_edit_comment="yes", execution_mode=1, warmup_time_sec=None, keyword_list=None, group_join_list=None, out_group_mode=None, out_group_list=None, page_list=None, page_comment_mode="text", delete_page_after_comment=True, ttc_jobs=None, ttc_comment_mode="text", cycle_count=1, task_config=None):
    driver = None
    is_dead = False
    try:
        parts = cookie_line.split("|")
        uid = parts[0]
        
        # Trích xuất ngôn ngữ được truyền trực tiếp từ UI nếu có
        account_lang = ""
        if len(parts) >= 9:
            account_lang = parts[8].strip()
        if not account_lang and task_config and isinstance(task_config, dict):
            acc_langs = task_config.get("AccountLanguages", {})
            if isinstance(acc_langs, dict):
                account_lang = str(acc_langs.get(uid, "")).strip()

        # Bỏ qua tài khoản nếu đã bị block tính năng ở lượt chạy trước trong phiên chạy này
        if execution_mode == 1 and uid in BLOCKED_ACCOUNTS:
            print(f"[{uid}]  Tài khoản này đã bị chặn tính năng ở lượt chạy trước trong phiên này. Bỏ qua.")
            return "SKIPPED_BLOCKED"

        fa2_secret = ""
        cookie_str = ""
        for p in parts[2:]:
            p = p.strip()
            if "c_user=" in p or "sb=" in p or "datr=" in p or ";" in p:
                cookie_str = p
            elif p.isalnum() and len(p) >= 10:
                fa2_secret = p
                
        # Vị trí cửa sổ
        win_pos = get_window_pos(thread_index)
        
        # MẶC ĐỊNH LÀ WWW (Desktop UA):
        # Chỉ khi nào tab có chỉ định IsMobileFacebook == True thì mới bật mobile UA
        is_mobile_task = False
        if task_config and isinstance(task_config, dict):
            is_mobile_task = (task_config.get("IsMobileFacebook") is True or task_config.get("LoginMode") == "m" or task_config.get("ViewMode") == "m")
        
        # --- XỬ LÝ USER-AGENT & COOKIES TỪ COOKIE LINE ---
        user_agent, actual_cookies = resolve_user_agent_and_cookies(
            cookie_str=cookie_str,
            uid=uid,
            is_mobile_task=is_mobile_task
        )
        
        # Proxy handling
        proxy_config = None
        proxy_str = None

        # Trích xuất proxy_field từ cookie_line (cột proxy của account)
        proxy_field = ""
        if len(parts) >= 8:
            proxy_field = parts[7].strip()
        elif len(parts) >= 6:
            p_last = parts[-1].strip()
            if ":" in p_last or (p_last.isalnum() and len(p_last) > 10 and "c_user=" not in p_last and "@" not in p_last):
                proxy_field = p_last
            else:
                proxy_field = parts[5].strip()
        elif len(parts) >= 4:
            p_last = parts[-1].strip()
            if ":" in p_last and "c_user=" not in p_last and "@" not in p_last:
                proxy_field = p_last

        if proxy_field.upper() in ("DIRECT", "NONE", "NULL"):
            proxy_field = ""

        # Ưu tiên: dùng proxy từ task_config (cài đặt Settings UI)
        if task_config:
            proxy_method = task_config.get("ProxyMethod", 0)
            if proxy_method == 1:  # Tĩnh từ Settings
                proxy_list = task_config.get("ProxyList", [])
                if proxy_list:
                    # Phân phối round-robin theo thứ tự của task_config["SelectedAccounts"]
                    selected_accounts = task_config.get("SelectedAccounts", [])
                    try:
                        acc_index = selected_accounts.index(uid)
                    except ValueError:
                        acc_index = 0
                    proxy_str = proxy_list[acc_index % len(proxy_list)]
                    proxy_config = parse_proxy_str(proxy_str)
                    # Sử dụng proxy tĩnh từ cài đặt
            elif proxy_method == 2:  # KiotProxy từ Settings
                kiot_key = task_config.get("KiotProxyKey", "")
                is_reset_dcom = task_config.get("IsResetDcom", False)
                reset_dcom_after = task_config.get("ResetDcomAfter", 2)
                if kiot_key:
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
                        # Sử dụng KiotProxy từ cài đặt
            else:
                # proxy_method == 0 ("Không dùng" từ Settings):
                # Không gán proxy từ Settings. Sẽ dùng proxy sẵn có từ cột proxy của account (proxy_field).
                # Nếu trống thì không gán proxy (chạy Direct).
                pass
        
        # Nếu chưa có proxy từ Settings (ProxyMethod == 0 hoặc proxy tĩnh/kiot rỗng):
        # Dùng proxy sẵn có từ cột proxy của account đó (proxy_field)
        if not proxy_config and proxy_field:
            if ":" not in proxy_field and len(proxy_field) > 10:
                # Kiot Proxy Key provided from UI
                assigned_kiot_key = proxy_field
                kiot_proxy_str = None
                with KIOT_PROXY_LOCK:
                    cached = KIOT_PROXY_CACHE.get(assigned_kiot_key)
                    
                    is_reset_dcom = False
                    reset_dcom_after = 2
                    if task_config:
                        is_reset_dcom = task_config.get("IsResetDcom", False)
                        reset_dcom_after = task_config.get("ResetDcomAfter", 2)
                        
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
                        kiot_proxy_str = get_new_kiot_proxy(assigned_kiot_key)
                        if kiot_proxy_str:
                            KIOT_PROXY_CACHE[assigned_kiot_key] = {
                                "proxy": kiot_proxy_str, 
                                "last_turn": cycle_count,
                                "turns_used": 1
                            }
                    else:
                        kiot_proxy_str = cached.get("proxy") if cached else None
                        # Dùng chung proxy Kiot đã lấy

                if kiot_proxy_str:
                    proxy_config = parse_kiot_proxy_string(kiot_proxy_str)
                    proxy_str = kiot_proxy_str
            else:
                # Static proxy provided from UI
                proxy_str = proxy_field
                proxy_config = parse_proxy_str(proxy_str)
        elif not task_config:
            # Fallback to old file mapping if no proxy passed from UI (chế độ cũ)
            kiot_keys = []
            kiot_file = getattr(config, "KIOT_FILE", "resources/kiot.txt")
            if os.path.exists(kiot_file):
                with open(kiot_file, "r", encoding="utf-8") as f:
                    kiot_keys = [l.strip() for l in f if l.strip()]
                    
            if kiot_keys:
                mapping_kiot = load_kiot_mapping()
                assigned_kiot_key = get_assigned_kiot(uid, kiot_keys, mapping_kiot)
                if assigned_kiot_key:
                    kiot_proxy_str = None
                    with KIOT_PROXY_LOCK:
                        cached = KIOT_PROXY_CACHE.get(assigned_kiot_key)
                        
                        is_reset_dcom = False
                        reset_dcom_after = 2
                        if task_config:
                            is_reset_dcom = task_config.get("IsResetDcom", False)
                            reset_dcom_after = task_config.get("ResetDcomAfter", 2)
                            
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
                            kiot_proxy_str = get_new_kiot_proxy(assigned_kiot_key)
                            if kiot_proxy_str:
                                KIOT_PROXY_CACHE[assigned_kiot_key] = {
                                    "proxy": kiot_proxy_str, 
                                    "last_turn": cycle_count,
                                    "turns_used": 1
                                }
                        else:
                            kiot_proxy_str = cached.get("proxy") if cached else None
                            # Dùng chung proxy Kiot đã lấy

                    if kiot_proxy_str:
                        proxy_config = parse_kiot_proxy_string(kiot_proxy_str)
                        proxy_str = kiot_proxy_str

            # Không dùng proxy nếu chưa được cấu hình
            if not proxy_config or proxy_config == "DIRECT":
                proxy_config = None
                proxy_str = "Direct"
        
        _proxy_display = ":".join((proxy_str or "Direct").split(":")[:2])
        
        custom_profile_dir = task_config.get("ProfilePath") if task_config else None

        # Khởi tạo profile và đăng nhập 1 lần duy nhất (không thử lại, không xóa profile)
        for _ in range(1):
            profile_path = get_profile_path(uid, custom_profile_dir)
            if os.path.exists(profile_path):
                if execution_mode == 2:
                    return "SKIPPED"

            driver, wait, _ = create_driver(
                user_data_dir=profile_path,
                proxy_config=proxy_config,
                window_pos=win_pos,
                user_agent=user_agent,
                is_mobile=is_mobile_task
            )
            if driver:
                setattr(driver, "_account_lang", account_lang)
            
            if execution_mode == 6:
                target_url = "https://m.facebook.com/" if is_mobile_task else "https://www.facebook.com/"
                try:
                    driver.get(target_url)
                except Exception:
                    pass

                # Đang giữ Chrome mở. Đóng cửa sổ để kết thúc.
                # Tự động phát hiện và nhấn Dismiss nếu Facebook hiện cảnh báo hành vi tự động
                try:
                    from actions.m_facebook.login import handle_save_device_flow
                except Exception:
                    handle_save_device_flow = None

                try:
                    while True:
                        _ = driver.window_handles
                        if handle_save_device_flow:
                            try:
                                handle_save_device_flow(driver, uid=uid, flow_type=str(thread_index))
                            except Exception:
                                pass
                        time.sleep(2)
                except Exception:
                    # Trình duyệt đã đóng.
                    pass
                return True

            if execution_mode in (11, "login_user_pass"):
                login_mode = "m"
                if task_config:
                    login_mode = task_config.get("LoginMode", "m")
                    if task_config.get("IsMobileFacebook") is False:
                        login_mode = "www"

                password = parts[1].strip() if len(parts) > 1 else ""

                if login_mode == "m":
                    try:
                        from actions.m_facebook.login import ensure_m_facebook_logged_in
                        email = ""
                        email_password = ""
                        for idx, part in enumerate(parts):
                            part = part.strip()
                            if "@" in part and "." in part and not email:
                                email = part
                                if idx + 1 < len(parts):
                                    email_password = parts[idx + 1].strip()
                                break

                        login_ok = ensure_m_facebook_logged_in(
                            driver=driver,
                            uid=uid,
                            password=password,
                            cookie_str="",  # Tuyệt đối không dùng cookie cho chức năng Login with User|Pass
                            fa2_secret=fa2_secret,
                            email=email,
                            email_password=email_password,
                            account_line=cookie_line,
                            flow_type=str(thread_index),
                            login_method=0,  # 0: Username/Password
                            task_config=task_config
                        )
                        if login_ok:
                            print(f"[{uid}] UI_STATUS|Live")
                            try:
                                from actions.utils.login import is_get_cookie_on_login_enabled
                                if is_get_cookie_on_login_enabled(task_config):
                                    cookies = driver.get_cookies()
                                    cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                                    if 'c_user' in cookie_dict:
                                        from utils.file_utils import update_account_cookie
                                        new_c_str = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
                                        update_account_cookie(uid, new_c_str)
                            except Exception: pass
                            time.sleep(3)
                            return True
                        else:
                            curr_url = (driver.current_url or "").lower()
                            fail_reason = "Đăng nhập thất bại (m.facebook)"
                            try:
                                from actions.m_facebook.login import (
                                    check_is_wrong_credentials_modal,
                                    find_email_otp_modal_elements,
                                    find_check_other_device_modal
                                )
                                from utils.funcapcha import is_facebook_security_checkpoint

                                modal_err = check_is_wrong_credentials_modal(driver)
                                if modal_err:
                                    fail_reason = f"Sai thông tin: {modal_err}"
                                elif is_facebook_security_checkpoint(driver):
                                    fail_reason = "Checkpoint FunCaptcha"
                                elif "checkpoint" in curr_url or "recover" in curr_url:
                                    fail_reason = "Checkpoint tài khoản"
                                elif find_email_otp_modal_elements(driver):
                                    fail_reason = "Lỗi xác minh Email OTP"
                                elif find_check_other_device_modal(driver):
                                    fail_reason = "Yêu cầu phê duyệt thiết bị khác"
                                elif driver.find_elements(By.XPATH, "//input[@name='approvals_code'] | //input[@id='approvals_code']"):
                                    fail_reason = "Yêu cầu mã 2FA TOTP (thất bại)"
                            except Exception:
                                pass

                            print(f"[{uid}] UI_STATUS|Die")
                            print(f"[{uid}] UI_NOTE|{fail_reason}")
                            print(f"[{uid}] ❌ Đăng nhập m.facebook thất bại ({fail_reason}).")
                            try:
                                from utils.file_utils import update_account_note
                                update_account_note(uid, fail_reason)
                            except Exception: pass
                            time.sleep(2)
                            return False
                    except Exception as e_m:
                        fail_reason = f"Lỗi: {e_m}"
                        print(f"[{uid}] ❌ Lỗi ngoại lệ khi đăng nhập m.facebook: {e_m}")
                        print(f"[{uid}] UI_STATUS|Die")
                        print(f"[{uid}] UI_NOTE|{fail_reason}")
                        try:
                            from utils.file_utils import update_account_note
                            update_account_note(uid, fail_reason)
                        except Exception: pass
                        return False
                else:
                    try:
                        print(f"[{uid}] Mở https://www.facebook.com/...")
                        driver.get("https://www.facebook.com/")
                        time.sleep(3)

                        curr_url = driver.current_url or ""
                        cookies = driver.get_cookies()
                        is_already_logged = False
                        if any(c['name'] == 'c_user' for c in cookies):
                            if "login" not in curr_url and "checkpoint" not in curr_url:
                                is_already_logged = True

                        if is_already_logged:
                            print(f"[{uid}] ✅ Trình duyệt đã có phiên đăng nhập sẵn.")
                            try:
                                from actions.utils.change_language_vie import check_and_change_language_to_vi
                                check_and_change_language_to_vi(driver, uid, account_lang=account_lang, task_config=task_config)
                            except Exception as e_lang:
                                print(f"[{uid}] Lỗi khi kiểm tra/đổi ngôn ngữ (profile đã login): {e_lang}")

                            time.sleep(2)
                            curr_url = (driver.current_url or "").lower()
                            cookies = driver.get_cookies()
                            if any(c.get('name') == 'c_user' for c in cookies) and "login" not in curr_url and "checkpoint" not in curr_url:
                                login_ok = True
                            else:
                                print(f"[{uid}] ⚠️ Phiên đăng nhập bị mất sau khi kiểm tra ngôn ngữ, thử đăng nhập lại bằng User/Pass...")
                                login_ok = login_with_credentials(driver, uid, password, fa2_secret=fa2_secret)
                        else:
                            login_ok = login_with_credentials(driver, uid, password, fa2_secret=fa2_secret)

                        if login_ok and login_ok not in ["BLOCKED_LOGIN", "INVALID_REQUEST"]:
                            print(f"[{uid}] UI_STATUS|Live")
                            print(f"[{uid}] ✅ Đăng nhập www.facebook thành công.")
                            try:
                                from actions.utils.login import is_get_cookie_on_login_enabled
                                if is_get_cookie_on_login_enabled(task_config):
                                    cookies = driver.get_cookies()
                                    cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                                    if 'c_user' in cookie_dict:
                                        from utils.file_utils import update_account_cookie
                                        new_c_str = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
                                        update_account_cookie(uid, new_c_str)
                            except Exception: pass
                            time.sleep(3)
                            return True
                        else:
                            curr_url = (driver.current_url or "").lower()
                            fail_reason = "Đăng nhập thất bại (www.facebook)"
                            if login_ok == "BLOCKED_LOGIN":
                                fail_reason = "Sai mật khẩu / thông tin đăng nhập"
                            elif login_ok == "INVALID_REQUEST":
                                fail_reason = "Lỗi 2FA Invalid Request"
                            elif "checkpoint" in curr_url or "two_step" in curr_url or "auth_platform" in curr_url:
                                fail_reason = "Checkpoint / Xác minh danh tính"
                            elif "login" in curr_url:
                                fail_reason = "Không thể đăng nhập (sai pass / bị chặn)"

                            print(f"[{uid}] UI_STATUS|Die")
                            print(f"[{uid}] UI_NOTE|{fail_reason}")
                            print(f"[{uid}] ❌ Đăng nhập www.facebook thất bại ({fail_reason}).")
                            try:
                                from utils.file_utils import update_account_note
                                update_account_note(uid, fail_reason)
                            except Exception: pass
                            time.sleep(2)
                            return False
                    except Exception as e_www:
                        fail_reason = f"Lỗi: {e_www}"
                        print(f"[{uid}] ❌ Lỗi ngoại lệ khi đăng nhập www.facebook: {e_www}")
                        print(f"[{uid}] UI_STATUS|Die")
                        print(f"[{uid}] UI_NOTE|{fail_reason}")
                        try:
                            from utils.file_utils import update_account_note
                            update_account_note(uid, fail_reason)
                        except Exception: pass
                        return False
            
            # --- KIỂM TRA CHẾ ĐỘ M.FACEBOOK (CHO MODE 1 SPAM GROUP & MODE 5 THAM GIA NHÓM) ---
            is_mobile_mode = (execution_mode in (1, 5) and task_config and task_config.get("IsMobileFacebook", False))
            if is_mobile_mode:
                try:
                    from actions.m_facebook.login import ensure_m_facebook_logged_in
                    password = parts[1].strip() if len(parts) > 1 else ""
                    login_ok = ensure_m_facebook_logged_in(
                        driver=driver,
                        uid=uid,
                        password=password,
                        cookie_str=cookie_str,
                        fa2_secret=fa2_secret,
                        account_line=cookie_line,
                        flow_type=str(thread_index),
                        task_config=task_config
                    )
                    if not login_ok:
                        # Đăng nhập m.facebook không thành công.
                        is_dead = True
                        return False
                    login_verified = True
                    break
                except Exception as e_mlogin:
                    is_dead = True
                    return False

            # --- SMART LOGIN LOGIC ---
            driver.get("https://www.facebook.com/")
            time.sleep(5) # Chờ redirect
            
            current_cookies = driver.get_cookies()
            has_c_user = False
            found_c_user_val = "None"
            for c in current_cookies:
                if c['name'] == 'c_user':
                    found_c_user_val = str(c['value'])
                    if uid in found_c_user_val:
                        has_c_user = True
                        break
            
            is_logged_in = False
            if has_c_user:
                # Nếu có cookie, check xem có bị đá ra trang login không
                try:
                    # Chờ xem có element của người dùng đã login không (ví dụ: aria-label="Facebook")
                    # Nếu thấy nút login hoặc "Đăng nhập" thì chắc chắn là logout
                    login_els = driver.find_elements(By.NAME, "login") or \
                                driver.find_elements(By.ID, "loginbutton") or \
                                driver.find_elements(By.XPATH, "//*[text()='Đăng nhập' or text()='Log In']")
                    
                    if login_els:
                        # Tìm thấy nút Login dù đã có cookie. Có thể session đã die.
                        pass
                    else:
                        is_logged_in = True
                except Exception as e:
                    # Lỗi khi quét nút login
                    pass
            
            if is_logged_in:
                # Session cũ vẫn còn hiệu lực
                pass
            else:
                login_method = 0
                try:
                    curr = os.getcwd()
                    for _ in range(4):
                        candidate = os.path.join(curr, "settings.json")
                        if os.path.exists(candidate):
                            with open(candidate, "r", encoding="utf-8") as f:
                                settings_data = json.load(f)
                                login_method = settings_data.get("loginMethod", 0)
                            break
                        curr = os.path.dirname(curr)
                except:
                    pass

                if login_method == 1 or login_method == 2:
                    # Tính toán expiry: 1 năm kể từ hiện tại
                    expiry_time = int(time.time()) + (365 * 24 * 3600)
                    
                    for cookie_dict in actual_cookies:
                        try: 
                            cookie_dict["domain"] = ".facebook.com"
                            cookie_dict["path"] = "/"
                            cookie_dict["expiry"] = expiry_time # Ép persistent
                            driver.add_cookie(cookie_dict)
                        except Exception as e_cook:
                            pass
                    driver.refresh()
                    time.sleep(8)
    
            # Check status sau khi nạp (hoặc dùng session cũ)
            current_url = safe_url(driver)
            
            # --- KIỂM TRA TRẠNG THÁI LOGIN TRƯỚC KHI CHẠY ---
            if execution_mode != 6:
                is_mobile = task_config.get("IsMobileFacebook", False) if task_config else False
                cp_status = check_and_handle_checkpoint(driver, uid, context="Trước khi chạy task", is_mobile=is_mobile, task_config=task_config)
                if cp_status == "SKIPPED_SOFT_CHECKPOINT":
                    return "SKIPPED_SOFT_CHECKPOINT"
                elif cp_status == "HARD_CHECKPOINT":
                    is_dead = True
                    return False
    
            # Kiểm tra xem có đúng UID không
            def verify_uid(dr, target_uid):
                curr_url = safe_url(dr)
                # 1. Check URL
                if target_uid in curr_url or f"profile.php?id={target_uid}" in curr_url or "/me" in curr_url:
                    return True
                # 2. Check cookie
                cookies = dr.get_cookies()
                if any(c['name'] == 'c_user' and str(c['value']) == str(target_uid) for c in cookies):
                    return True
                # 3. Check page source
                ps = dr.page_source
                if f'\"userID\":\"{target_uid}\"' in ps or f'\"ACCOUNT_ID\":\"{target_uid}\"' in ps:
                    return True
                return False
    
            # --- XÁC MINH TRẠNG THÁI LOGIN & FALLBACK LOGIN ---
            login_verified = verify_uid(driver, uid)
            
            if not login_verified:
                driver.get("https://www.facebook.com/me")
                time.sleep(5)
                login_verified = verify_uid(driver, uid)
                
            if login_verified:
                try:
                    from actions.utils.change_language_vie import check_and_change_language_to_vi
                    check_and_change_language_to_vi(driver, uid, account_lang=account_lang, task_config=task_config)
                except Exception as e_lang:
                    print(f"[{uid}] Lỗi khi check/đổi ngôn ngữ (profile đã login): {e_lang}")
    
            if not login_verified:
                password = parts[1].strip() if len(parts) > 1 else ""
                login_result = login_with_credentials(driver, uid, password, fa2_secret=fa2_secret)
                if login_result == "INVALID_REQUEST":
                    print(f"[{uid}] ❌ Lỗi 'Invalid request' 2FA. Bỏ qua tài khoản này.")
                    return "SKIPPED_BLOCKED"
                elif login_result:
                    time.sleep(5)
                    if verify_uid(driver, uid):
                        login_verified = True
                        try:
                            new_cookies = driver.get_cookies()
                            
                            # Ép cookie thành persistent để profile lưu lại sau khi tắt Chrome
                            expiry_time = int(time.time()) + (365 * 24 * 3600)
                            for c in new_cookies:
                                try:
                                    c_copy = c.copy()
                                    c_copy['expiry'] = expiry_time
                                    driver.add_cookie(c_copy)
                                except:
                                    pass
                                    
                            cookie_pairs = [f"{c['name']}={c['value']}" for c in new_cookies]
                            new_cookie_str = "; ".join(cookie_pairs)
                            
                            if user_agent:
                                import base64
                                ua_b64 = base64.b64encode(user_agent.encode('utf-8')).decode('utf-8')
                                new_cookie_str += f"; useragent={ua_b64}"
                                
                            with FILE_LOCK:
                                acc_file = config.COOKIE_FILE
                                if os.path.exists(acc_file):
                                    with open(acc_file, "r", encoding="utf-8") as f:
                                        lines = f.readlines()
                                    new_lines = []
                                    updated = False
                                    for l in lines:
                                        if l.strip() == cookie_line.strip():
                                            l_parts = l.strip().split("|")
                                            if len(l_parts) >= 3:
                                                l_parts[2] = new_cookie_str
                                                new_line = "|".join(l_parts)
                                                new_lines.append(new_line + "\n")
                                                cookie_line = new_line
                                                updated = True
                                            else:
                                                new_lines.append(l)
                                        else:
                                            new_lines.append(l)
                                    if updated:
                                        with open(acc_file, "w", encoding="utf-8") as f:
                                            f.writelines(new_lines)
                                        print(f"[{uid}]  Đã cập nhật cookie mới vào file.")
                        except Exception as e_upd:
                            print(f"[{uid}]  Lỗi khi cập nhật cookie: {e_upd}")
                    else:
                        print(f"[{uid}]  Đã login nhưng không xác minh được UID (URL: {safe_url(driver)}).")
                        print(f"[{uid}] UI_LOGIN_FAILED")
                        return False
                else:
                    print(f"[{uid}]  Login bằng credentials thất bại.")
                    #print(f"[{uid}] UI_STATUS|Die")
                    print(f"[{uid}] UI_LOGIN_FAILED")
                    return False
            
            if login_verified:
                break

        if not login_verified and execution_mode != 6:
            return False

        # Call the dispatcher
        res = dispatch_execution_mode(driver, wait, uid, execution_mode, max_comments, is_edit_comment, warmup_time_sec, keyword_list, group_join_list, out_group_mode, out_group_list, page_list, page_comment_mode, delete_page_after_comment, ttc_jobs, ttc_comment_mode, cycle_count, task_config, parts, win_pos, proxy_config, user_agent)
        
        # --- KIỂM TRA CHECKPOINT SAU KHI THỰC HIỆN LOGIC ---
        if driver and execution_mode != 6:
            is_mobile = task_config.get("IsMobileFacebook", False) if task_config else False
            cp_status = check_and_handle_checkpoint(driver, uid, context="Sau khi chạy task", is_mobile=is_mobile, task_config=task_config)
            if cp_status == "HARD_CHECKPOINT":
                is_dead = True
                return False
            elif cp_status == "SKIPPED_SOFT_CHECKPOINT":
                return "SKIPPED_SOFT_CHECKPOINT"

        if type(res) == tuple and len(res) == 3:
            result_val, is_dead, driver = res
            if result_val is not True:
                return result_val
        else:
            return res

    except Exception as e:
        import traceback
        try:
            print(f"[{uid if 'uid' in dir() else '?'}] ❌ EXCEPTION trong run_account_task: {e}")
            traceback.print_exc()
        except Exception:
            pass
        return False
    finally:
        if driver:
            try:
                cleanup_seleniumwire(driver)
                driver.quit()
                time.sleep(1) # Chờ process giải phóng file
            except: pass
            