# -*- coding: utf-8 -*-
import os
import json
import time
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

def get_accounts_file_path():
    """Tìm đường dẫn chính xác tới file accounts.json từ các thư mục khả dĩ."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        "accounts.json",
        os.path.join(os.getcwd(), "accounts.json"),
        os.path.join(os.path.dirname(os.getcwd()), "accounts.json"),
        os.path.join(base_dir, "accounts.json"),
        os.path.join(os.path.dirname(base_dir), "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(base_dir)), "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(base_dir))), "accounts.json"),
        os.path.join(os.getcwd(), "bin", "Debug", "net9.0-windows", "accounts.json"),
        os.path.join(os.getcwd(), "bin", "Release", "net9.0-windows", "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(base_dir))), "bin", "Debug", "net9.0-windows", "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(base_dir))), "bin", "Release", "net9.0-windows", "accounts.json"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def get_account_language(uid_or_username, driver=None, task_config=None, explicit_lang=""):
    """
    Lấy giá trị cột ngôn ngữ hiện tại của tài khoản:
    1. Ưu tiên explicit_lang được truyền trực tiếp từ UI
    2. Lấy từ driver._account_lang nếu đã được gán
    3. Lấy từ task_config['AccountLanguages'] nếu có
    4. Fallback: đọc từ file accounts.json
    Trả về chuỗi ngôn ngữ ('us', 'vie', '-', v.v.) hoặc '' nếu cột trống / chưa có.
    """
    if explicit_lang and str(explicit_lang).strip():
        return str(explicit_lang).strip()

    if driver and getattr(driver, "_account_lang", None):
        d_lang = str(getattr(driver, "_account_lang", "")).strip()
        if d_lang:
            return d_lang

    if task_config and isinstance(task_config, dict):
        acc_langs = task_config.get("AccountLanguages", {})
        if isinstance(acc_langs, dict):
            target = str(uid_or_username).strip()
            if target in acc_langs and str(acc_langs[target]).strip():
                return str(acc_langs[target]).strip()

    if not uid_or_username:
        return ""
    accounts_path = get_accounts_file_path()
    if not accounts_path:
        return ""
    try:
        with open(accounts_path, 'r', encoding='utf-8') as f:
            app_data = json.load(f)
        accounts = app_data.get("Accounts", []) if isinstance(app_data, dict) else (app_data if isinstance(app_data, list) else [])
        target = str(uid_or_username).strip()
        for acc in accounts:
            if str(acc.get("Uid", "")).strip() == target or str(acc.get("UserName", "")).strip() == target:
                lang = acc.get("Language")
                if lang is not None:
                    return str(lang).strip()
                return ""
    except Exception:
        pass
    return ""


def update_account_language(uid_or_username, lang_str, driver=None):
    """Cập nhật giá trị ngôn ngữ (us, vie, -) của tài khoản vào accounts.json và driver cache."""
    if not uid_or_username:
        return
    if driver is not None:
        try:
            setattr(driver, "_account_lang", str(lang_str).strip())
        except Exception:
            pass

    accounts_path = get_accounts_file_path()
    if not accounts_path:
        return

    try:
        from utils.locks import FILE_LOCK
        lock_ctx = FILE_LOCK
    except Exception:
        import threading
        lock_ctx = threading.Lock()

    with lock_ctx:
        try:
            with open(accounts_path, 'r', encoding='utf-8') as f:
                app_data = json.load(f)
                
            modified = False
            accounts = app_data.get("Accounts", [])
            target = str(uid_or_username).strip()
            for acc in accounts:
                if str(acc.get("Uid", "")).strip() == target or str(acc.get("UserName", "")).strip() == target:
                    if acc.get("Language") != lang_str:
                        acc["Language"] = lang_str
                        modified = True
                    break
                    
            if modified:
                with open(accounts_path, 'w', encoding='utf-8') as fw:
                    json.dump(app_data, fw, ensure_ascii=False, indent=2)
                print(f"[{target}] Đã cập nhật ngôn ngữ '{lang_str}' vào accounts.json.")
            
            # Luôn phát tín hiệu UI_LANGUAGE để UI cập nhật theo thời gian thực
            print(f"[{target}] UI_LANGUAGE|{lang_str}", flush=True)
        except Exception as e:
            print(f"[{uid_or_username}] Lỗi khi cập nhật ngôn ngữ vào accounts.json: {e}")

def check_and_change_language_to_vi(driver, username, account_lang="", task_config=None):
    """
    Kiểm tra ngôn ngữ của tài khoản và cập nhật vào accounts.json:
    - Nếu cột ngôn ngữ đã có giá trị ('us', 'vie', '-', ...) -> bỏ qua hoàn toàn, không đổi hay cập nhật lại.
    - Nếu cột ngôn ngữ còn trống:
      + Nếu là tiếng Việt ('vi') -> cập nhật 'vie', không cần đổi.
      + Nếu là tiếng Anh ('en'/'us') hoặc ngôn ngữ khác -> ghi nhận ngôn ngữ ban đầu ('us' hoặc '-'), tiến hành đổi sang Tiếng Việt:
        * Đổi thành công: cập nhật ngôn ngữ vừa đổi là 'vie'.
        * Đổi thất bại: cập nhật ngôn ngữ trước đó ('us' hoặc '-').
    """
    if not driver:
        return True
    if getattr(driver, "_lang_checked", False):
        return True

    # 1. Nếu tài khoản đã có ngôn ngữ (truyền từ UI hoặc trong accounts.json) thì bỏ qua
    existing_lang = get_account_language(username, driver=driver, task_config=task_config, explicit_lang=account_lang)
    if existing_lang:
        print(f"[{username}] Cột ngôn ngữ đã có '{existing_lang}', bỏ qua kiểm tra/đổi ngôn ngữ.")
        setattr(driver, "_lang_checked", True)
        setattr(driver, "_account_lang", existing_lang)
        return True

    # 1. Kiểm tra nếu bị văng ra form đăng nhập (nhập UID / Password)
    try:
        from utils.helpers import is_logged_out
        has_login_form = is_logged_out(driver)
        if not has_login_form:
            inputs_pass = driver.find_elements(By.CSS_SELECTOR, "input[type='password'], input[name='pass']")
            if inputs_pass and any(el.is_displayed() for el in inputs_pass):
                has_login_form = True

        if has_login_form:
            print(f"[{username}] ⚠️ Phát hiện form đăng nhập UID/Pass trước khi đổi ngôn ngữ. Hủy đổi ngôn ngữ.")
            return False
    except Exception as e:
        print(f"[{username}] Lỗi khi kiểm tra form đăng nhập: {e}")

    # 2. Ưu tiên kiểm tra và xử lý nút Dismiss / checkpoint trước khi đổi ngôn ngữ
    try:
        from utils.helpers import check_and_handle_checkpoint
        cp_status = check_and_handle_checkpoint(driver, username, context="Trước khi đổi ngôn ngữ")
        if cp_status in ["HARD_CHECKPOINT", "SKIPPED_SOFT_CHECKPOINT"]:
            print(f"[{username}] ⚠️ Dính checkpoint ({cp_status}) trước khi đổi ngôn ngữ. Dừng đổi ngôn ngữ.")
            return False
    except Exception:
        pass

    setattr(driver, "_lang_checked", True)

    def do_click(xpath, fallback_texts=None):
        end_time = time.time() + 30
        while time.time() < end_time:
            try:
                elements = driver.find_elements(By.XPATH, xpath)
                for el in elements:
                    try:
                        if el.is_displayed() or el.get_attribute("aria-hidden") == "false" or True:
                            driver.execute_script("arguments[0].click();", el)
                            time.sleep(1)
                            return
                    except:
                        pass
                
                if fallback_texts:
                    success = driver.execute_script("""
                        var texts = arguments[0];
                        var els = document.querySelectorAll('span, div');
                        for(var i=0; i<els.length; i++) {
                            var text = els[i].innerText;
                            if (text && els[i].children.length === 0) {
                                text = text.trim();
                                for(var j=0; j<texts.length; j++) {
                                    if (text === texts[j] || text.includes(texts[j])) {
                                        els[i].click();
                                        return true;
                                    }
                                }
                            }
                        }
                        return false;
                    """, fallback_texts)
                    if success:
                        time.sleep(1)
                        return
            except Exception:
                pass
            time.sleep(1)
        print(f"[{username}] ⚠️ Không thể click vào phần tử: {fallback_texts if fallback_texts else xpath}")
        raise Exception("Timeout click")

    max_retries = 1
    for attempt in range(max_retries):
        initial_lang = "-"
        try:
            current_lang = ""
            for _ in range(5):
                current_lang = driver.execute_script("return document.documentElement.lang || '';")
                if current_lang:
                    break
                time.sleep(1)

            lang_code = (current_lang or "").strip().lower()
            
            if lang_code.startswith("vi"):
                #Ngôn ngữ hiện tại đã là Tiếng Việt.
                update_account_language(username, "vie", driver=driver)
                return True
            else:
                initial_lang = "us" if lang_code.startswith("en") else "-"
                wait_time = random.uniform(10, 30)
                time.sleep(wait_time)
                
                try:
                    # 1. Tìm nút Account / Your profile và click
                    do_click("//div[@role='button' and (contains(@aria-label, 'Your profile') or contains(@aria-label, 'Trang cá nhân của bạn') or contains(@aria-label, 'Account') or contains(@aria-label, 'Tài khoản'))]")
                    
                    # 2. Tìm và click Cài đặt
                    do_click("//span[contains(text(), 'Settings & privacy') or contains(text(), 'Cài đặt & quyền riêng tư') or text()='Cài đặt' or text()='Settings']", ["Settings & privacy", "Cài đặt & quyền riêng tư", "Cài đặt", "Settings"])
                    
                    # 3. Tìm và click Ngôn ngữ
                    do_click("//span[contains(text(), 'Language') or contains(text(), 'Ngôn ngữ')]", ["Language", "Ngôn ngữ"])
                    
                    # 4. Tìm và click Facebook Language
                    do_click("//span[contains(text(), 'Facebook Language') or contains(text(), 'Ngôn ngữ trên Facebook') or contains(text(), 'Ngôn ngữ của Facebook')]", ["Facebook Language", "Ngôn ngữ trên Facebook", "Ngôn ngữ của Facebook"])
                    
                    # 5. Chọn Tiếng Việt
                    do_click("//span[text()='Tiếng Việt' or contains(text(), 'Tiếng Việt')]", ["Tiếng Việt"])
                    
                    try:
                        WebDriverWait(driver, 30).until(
                            lambda d: (d.execute_script("return document.documentElement.lang;") or "").strip().lower().startswith("vi")
                        )
                        # Đổi ngôn ngữ thành công!
                        update_account_language(username, "vie", driver=driver)
                        return True
                    except Exception:
                        final_lang = driver.execute_script("return document.documentElement.lang;")
                        if final_lang and final_lang.strip().lower().startswith("vi"):
                            update_account_language(username, "vie", driver=driver)
                            return True
                        else:
                            raise Exception("Không thể xác nhận ngôn ngữ đổi thành công.")
                            
                except Exception as inner_e:
                    print(f"[{username}] ⚠️ Lỗi trong tiến trình đổi ngôn ngữ: {inner_e}")
                    if attempt < max_retries - 1:
                        print(f"[{username}] Đang F5 (refresh) lại trang và thử lại...")
                        driver.refresh()
                        time.sleep(30)
                        continue
                    else:
                        print(f"[{username}] ❌ Đã thử {max_retries} lần nhưng không đổi được ngôn ngữ.")
                        update_account_language(username, initial_lang, driver=driver)
                        return False
                
        except Exception as ex:
            print(f"[{username}] ⚠️ Lỗi khi thao tác đổi ngôn ngữ (Lần {attempt+1}): {ex}")
            if attempt < max_retries - 1:
                print(f"[{username}] Đang F5 (refresh) lại trang và thử lại...")
                driver.refresh()
                time.sleep(30)
            else:
                print(f"[{username}] ❌ Thất bại hoàn toàn sau {max_retries} lần thử.")
                update_account_language(username, initial_lang, driver=driver)
                return False
