# -*- coding: utf-8 -*-
"""
Các hàm bổ trợ chung (cleanup, URL handling, state detection, language switching)
"""
import time
import random
import unicodedata
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys


def _split_grapheme_clusters(text):
    """Tách chuỗi thành cụm ký tự hoàn chỉnh (gộp dấu tổ hợp vào ký tự gốc, chuẩn hóa xuống dòng)."""
    if not text:
        return []
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    clusters = []
    for ch in normalized:
        if clusters and clusters[-1] != "\n" and unicodedata.category(ch).startswith("M"):
            clusters[-1] += ch
        else:
            clusters.append(ch)
    return clusters


def _insert_text_safely(driver, text_chunk):
    """Chèn ký tự Unicode/non-BMP/tổ hợp an toàn, tránh ChromeDriver cắt mã 16-bit khi gửi phím."""
    try:
        inserted = driver.execute_script(
            "return document.execCommand('insertText', false, arguments[0]);",
            text_chunk,
        )
        if inserted:
            return True
    except Exception:
        pass
    try:
        driver.execute_cdp_cmd("Input.insertText", {"text": text_chunk})
        return True
    except Exception:
        return False


def type_human_like(driver, text, element=None):
    """Giả lập gõ phím từ từ, xử lý xuống dòng cho Facebook và giữ nguyên mọi ký tự Unicode/in đậm."""
    # Focus vào element một lần duy nhất để không làm nhảy con trỏ
    if element:
        try:
            element.click()
            time.sleep(0.2)
        except:
            pass

    for cluster in _split_grapheme_clusters(text):
        if cluster == '\n':
            ActionChains(driver).key_down(Keys.SHIFT).send_keys(Keys.ENTER).key_up(Keys.SHIFT).perform()
            time.sleep(random.uniform(0.1, 0.3))
        elif len(cluster) == 1 and 32 <= ord(cluster) <= 126:
            ActionChains(driver).send_keys(cluster).perform()
            time.sleep(random.uniform(0.01, 0.08))
        else:
            if not _insert_text_safely(driver, cluster):
                try:
                    ActionChains(driver).send_keys(cluster).perform()
                except Exception:
                    pass
            time.sleep(random.uniform(0.01, 0.08))


def cleanup_seleniumwire(driver):
    """Xóa seleniumwire request log và cache browser"""
    try:
        driver.requests.clear()
    except:
        pass



def safe_url(driver):
    """Lấy URL hiện tại một cách an toàn"""
    try:
        return driver.current_url or ""
    except:
        return ""


def normalize_url(url: str):
    """Chuẩn hóa URL"""
    try:
        return (
            url.lower()
            .replace("m.facebook.com", "facebook.com")
            .replace("facebook.me", "facebook.com")
            .rstrip("/")
        )
    except:
        return ""


# Danh sách các checkpoint cứng (tài khoản die, không thể vượt qua)
HARD_CHECKPOINT_IDS = {
    "828281030927956",
}

# Danh sách các checkpoint "nhẹ" (tạm thời) - chỉ bỏ qua, KHÔNG xóa tài khoản
SOFT_CHECKPOINT_IDS = {
    "601051028565049",  
}

def is_checkpoint(driver):
    """Kiểm tra xem hiện tại có ở trang checkpoint không"""
    url = normalize_url(safe_url(driver))
    
    # Kiểm tra ngay nếu nằm trong danh sách checkpoint cứng đã biết
    for cp_id in HARD_CHECKPOINT_IDS:
        if cp_id in url:
            if not getattr(driver, "_hard_cp_notified", False):
                try:
                    from utils.bot_telegram import send_telegram_message
                    msg = f"🚨 <b>PHÁT HIỆN CHECKPOINT</b> 🚨\n\n🌐 <b>ID:</b> <code>{cp_id}</code>\n🔗 <b>URL:</b> {url}"
                    send_telegram_message(msg)
                    driver._hard_cp_notified = True
                except Exception as e:
                    print(f"Lỗi gửi tele: {e}")
            return True
            
    if "checkpoint" in url or "suspended" in url:
        return True
    try:
        src = driver.page_source.lower()
        if "we suspended your account" in src or "chúng tôi đã đình chỉ tài khoản" in src or "vô hiệu hóa" in src or "bị đình chỉ" in src or "your account has been disabled" in src:
            return True
    except:
        pass
    return False


def _click_element_reliably(driver, btn):
    """Bấm nút trên modal/checkpoint (hỗ trợ cả JS click và Selenium click)."""
    if not btn:
        return False
    try:
        driver.execute_script("arguments[0].scrollIntoView({behavior: 'instant', block: 'center'});", btn)
    except Exception:
        pass
    try:
        driver.execute_script("arguments[0].click();", btn)
        return True
    except Exception:
        pass
    try:
        btn.click()
        return True
    except Exception:
        return False


def handle_save_device_flow(driver, uid="", flow_type="0"):
    """
    Xử lý màn hình save-device / cảnh báo hành vi tự động (checkpoint 601051028565049) trên www.facebook.com.
    """
    try:
        curr_url = (driver.current_url or "").lower()
        is_save_device = "save-device" in curr_url or "save_device" in curr_url
        is_automated_cp = any(k in curr_url for k in ("601051028565049", "checkpoint", "automated", "suspect"))

        if not is_save_device and not is_automated_cp:
            return False

        if is_save_device:
            driver.refresh()
            time.sleep(3)
            curr_url = (driver.current_url or "").lower()
            is_save_device = "save-device" in curr_url or "save_device" in curr_url
            is_automated_cp = any(k in curr_url for k in ("601051028565049", "checkpoint", "automated", "suspect"))
            if not is_save_device and not is_automated_cp:
                return True

        if is_automated_cp:
            dismiss_selectors = [
                "//button[contains(translate(., 'DISMISS', 'dismiss'), 'dismiss') or contains(translate(@value, 'DISMISS', 'dismiss'), 'dismiss')]",
                "//*[@role='button'][contains(translate(., 'DISMISS', 'dismiss'), 'dismiss')]",
                "//button[contains(., 'Bỏ qua') or contains(., 'Đóng')]",
                "//*[@role='button'][contains(., 'Bỏ qua') or contains(., 'Đóng')]",
                "//form[contains(@action, 'checkpoint')]//button[@type='submit']",
            ]
            for sel in dismiss_selectors:
                try:
                    for b in driver.find_elements(By.XPATH, sel):
                        if b.is_displayed() and _click_element_reliably(driver, b):
                            time.sleep(3)
                            driver.get("https://www.facebook.com/")
                            time.sleep(2)
                            return True
                except Exception:
                    pass

        if is_save_device:
            for sel in [
                "//button[@value='OK' or @name='ok' or contains(., 'Lưu')]",
                "//div[@role='button'][contains(., 'OK') or contains(., 'Lúc khác') or contains(., 'Not Now')]",
                "//a[contains(@href, 'save-device') or contains(., 'Lúc khác') or contains(., 'Not Now')]",
            ]:
                try:
                    for b in driver.find_elements(By.XPATH, sel):
                        if b.is_displayed() and _click_element_reliably(driver, b):
                            time.sleep(2)
                            return True
                except Exception:
                    pass
    except Exception:
        pass
    return False


def is_soft_checkpoint(driver):
    """
    Kiểm tra xem checkpoint hiện tại có phải loại "nhẹ" (tạm thời) không.
    Nếu True → chỉ bỏ qua tài khoản, KHÔNG xóa.
    Nếu False → checkpoint cứng, xóa tài khoản bình thường.
    """
    try:
        url = safe_url(driver)
        ps_lower = (driver.page_source or "").lower()
        has_automated_text = any(kw in ps_lower for kw in [
            "automated behavior", "suspect automated behavior", "automated activity",
            "hành vi tự động", "nghi ngờ hành vi tự động", "hoạt động tự động",
            "comportamiento automatizado", "comportamento automatizado", "comportement automatisé"
        ])
        is_soft = any(cp_id in url for cp_id in SOFT_CHECKPOINT_IDS) or has_automated_text
        if is_soft:
            if handle_save_device_flow(driver):
                time.sleep(2)
                return True

            try:
                dismiss_selectors = [
                    "button[value='Dismiss']",
                    "button[value='dismiss']",
                    "//button[translate(normalize-space(@value), 'DISMISS', 'dismiss')='dismiss']",
                    "//button[@type='submit' and (contains(., 'Dismiss') or contains(., 'Bỏ qua'))]",
                    "//div[(@aria-label='Dismiss' or @aria-label='Bỏ qua') and @role='button']",
                    "//*[@role='button' or self::button][contains(., 'Dismiss') or contains(., 'Bỏ qua')]"
                ]
                clicked = False
                for sel in dismiss_selectors:
                    if sel.startswith("//"):
                        btns = driver.find_elements(By.XPATH, sel)
                    else:
                        btns = driver.find_elements(By.CSS_SELECTOR, sel)
                    for b in btns:
                        if b.is_displayed():
                            _click_element_reliably(driver, b)
                            print("Đã click nút Dismiss.")
                            clicked = True
                            time.sleep(2)
                            break
                    if clicked:
                        break
                if not clicked:
                    print("Không tìm thấy nút Dismiss trên soft checkpoint.")
            except Exception as e:
                print(f"Không thể click nút Dismiss: {e}")
            return True
    except:
        pass
    return False


import threading

CHECKPOINT_LOCK = threading.Lock()
DIE_ACCOUNTS_SET = set()
CHECKPOINT_STOP_CONFIG = {
    "enabled": False,
    "limit": 1
}

def configure_checkpoint_stop(task_config=None, enabled=None, limit=None):
    with CHECKPOINT_LOCK:
        if task_config:
            CHECKPOINT_STOP_CONFIG["enabled"] = bool(task_config.get("IsStopOnCheckpoint", False))
            try:
                CHECKPOINT_STOP_CONFIG["limit"] = max(1, int(task_config.get("StopOnCheckpointCount", 1)))
            except:
                CHECKPOINT_STOP_CONFIG["limit"] = 1
        if enabled is not None:
            CHECKPOINT_STOP_CONFIG["enabled"] = bool(enabled)
        if limit is not None:
            try:
                CHECKPOINT_STOP_CONFIG["limit"] = max(1, int(limit))
            except:
                pass

def reset_checkpoint_counter():
    with CHECKPOINT_LOCK:
        DIE_ACCOUNTS_SET.clear()


def check_and_handle_checkpoint(driver, uid, context="", task_config=None):
    """
    Kiểm tra và xử lý toàn diện checkpoint (cả soft và hard).
    Trả về:
        - "LIVE": Tài khoản bình thường, không checkpoint
        - "SOFT_CLEARED": Đã vượt qua soft checkpoint
        - "SKIPPED_SOFT_CHECKPOINT": Vẫn dính soft checkpoint sau khi Dismiss
        - "HARD_CHECKPOINT": Checkpoint cứng / die
    """
    if task_config:
        configure_checkpoint_stop(task_config)

    try:
        current_url = safe_url(driver)
        if "checkpoint" in current_url.lower() or is_checkpoint(driver):
            tag = f"[{context}] " if context else ""
            if is_soft_checkpoint(driver):
                print(f"[{uid}] {tag}Đã xử lý CHECKPOINT TẠM THỜI (Dismiss). Đang load lại trang...")
                driver.get("https://www.facebook.com/")
                time.sleep(5)
                if is_checkpoint(driver):
                    print(f"[{uid}] {tag}Vẫn còn CHECKPOINT sau khi Dismiss. Bỏ qua tài khoản, KHÔNG xóa.")
                    return "SKIPPED_SOFT_CHECKPOINT"
                else:
                    print(f"[{uid}] {tag}Đã vượt CHECKPOINT TẠM THỜI thành công, tiếp tục chạy.")
                    return "SOFT_CLEARED"
            else:
                print(f"[{uid}] {tag}🚨 PHÁT HIỆN CHECKPOINT CỨNG -> Dừng tài khoản.")
                print(f"[{uid}] UI_STATUS|Die")
                print(f"[{uid}] UI_REMOVE|{uid}")
                try:
                    from utils.bot_telegram import send_telegram_message
                    msg = f"🚨 <b>PHÁT HIỆN CHECKPOINT</b> 🚨\n\n👤 <b>UID:</b> <code>{uid}</code>\n📍 <b>Vị trí:</b> {context}\n🔗 <b>URL:</b> {current_url}"
                    send_telegram_message(msg)
                except Exception:
                    pass

                # --- Kiểm tra điều kiện Tạm dừng tool khi die ---
                with CHECKPOINT_LOCK:
                    DIE_ACCOUNTS_SET.add(str(uid).strip())
                    die_count = len(DIE_ACCOUNTS_SET)
                    if CHECKPOINT_STOP_CONFIG.get("enabled", False):
                        limit = CHECKPOINT_STOP_CONFIG.get("limit", 1)
                        print(f"[{uid}] ⚠️ [CHECKPOINT MONITOR] Đã có {die_count}/{limit} tài khoản bị checkpoint (die).")
                        if die_count >= limit:
                            print(f"[SYSTEM] 🚨 ĐÃ ĐẠT GIỚI HẠN CHECKPOINT ({die_count}/{limit}). TẠM DỪNG TIẾN TRÌNH TOOL!")
                            print("UI_STOP_TOOL")
                            try:
                                driver.quit()
                            except: pass
                            import os
                            os._exit(0)

                return "HARD_CHECKPOINT"
    except Exception as e:
        print(f"[{uid}] Lỗi khi kiểm tra checkpoint: {e}")
    return "LIVE"


def is_facebook_home(driver):
    """Kiểm tra xem hiện tại có ở trang chủ Facebook không"""
    url = normalize_url(safe_url(driver))
    home_urls = [
        "https://www.facebook.com",
        "https://facebook.com",
        "https://www.facebook.com/",
        "https://facebook.com/",
        "https://www.facebook.com/?sk=welcome",
        "https://facebook.com/?sk=welcome"
    ]
    return url in home_urls or "facebook.com/home.php" in url

def is_logged_out(driver):
    """Kiểm tra xem trình duyệt có đang ở màn hình login (bị văng cookie) không"""
    url = safe_url(driver).lower()
    if "facebook.com/login" in url:
        return True
    try:
        els = driver.find_elements(By.NAME, "login") or driver.find_elements(By.XPATH, "//button[@name='login']")
        if els:
            return True
        els_pass = driver.find_elements(By.NAME, "pass")
        if els_pass:
            return True
    except:
        pass
    return False

def is_http_pool_timeout(e):
    """Kiểm tra có phải lỗi HTTPConnectionPool Read Timeout không"""
    msg = str(e).lower()
    return "httpconnectionpool" in msg and "read timed out" in msg



def wait_for_page_load(driver, timeout=15):
    """Đợi trang tải ổn định nhưng không đợi hoàn tất 100%"""
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    
    try:
        # Chỉ đợi body xuất hiện là đủ để thao tác
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
    except:
        # Nếu quá timeout mà vẫn chưa load xong, ép trình duyệt dừng lại để làm việc tiếp
        try:
            driver.execute_script("window.stop();")
            print("⚠️ Ép dừng tải trang (window.stop) do quá thời gian.")
        except:
            pass

import os
import shutil
import json
from config import config
from utils.locks import FILE_LOCK

def get_global_profile_dir_from_settings():
    curr = os.getcwd()
    for _ in range(4):
        candidate = os.path.join(curr, "settings.json")
        if os.path.exists(candidate):
            try:
                with open(candidate, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                    p = settings.get("ProfilePath", "") or settings.get("profilePath", "")
                    if p: return p
            except:
                pass
        curr = os.path.dirname(curr)
    return None

def get_profile_path(uid, custom_profile_dir=None):
    """Tính toán đường dẫn tuyệt đối của thư mục profile cho một UID"""
    if not custom_profile_dir:
        custom_profile_dir = get_global_profile_dir_from_settings()
        
    profile_dir = custom_profile_dir if custom_profile_dir else getattr(config, "PROFILE_DIR", "profiles")
    if not profile_dir:
        profile_dir = "profiles"
    if not os.path.isabs(profile_dir):
        profile_dir = os.path.join(os.getcwd(), profile_dir)
    return os.path.join(profile_dir, uid)

