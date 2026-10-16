# -*- coding: utf-8 -*-
"""
Module đăng bài nhóm Facebook (Post Groups)
Tích hợp trực tiếp với UI WPF qua cấu hình json và hỗ trợ chạy đa luồng.
"""
import time
import os
import re
import sys
import random
import json
import base64
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

# Thiết lập đường dẫn import
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
LOGIC_DIR = os.path.dirname(CURRENT_DIR)
ROOT_DIR = os.path.dirname(LOGIC_DIR)

for p in [ROOT_DIR, LOGIC_DIR, CURRENT_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Ẩn các log lỗi ồn ào của seleniumwire
logging.getLogger('seleniumwire').setLevel(logging.CRITICAL)

from utils.driver_utils import create_driver
from config import config
from utils.account_registry import parse_proxy_str
from utils.helpers import safe_url, is_checkpoint, is_soft_checkpoint, cleanup_seleniumwire, get_profile_path
from core.globals import get_window_pos
from actions.feed_actions import warm_up_account

def spin_text(text):
    """Xử lý cú pháp spin text {nội dung 1|nội dung 2|nội dung 3}"""
    if not text:
        return ""
    pattern = re.compile(r'\{([^{}]+)\}')
    while True:
        match = pattern.search(text)
        if not match:
            break
        choices = match.group(1).split('|')
        text = text[:match.start()] + random.choice(choices) + text[match.end():]
    return text

# ─────────────────────────────────────────────────────────────
# Script click tương thích React (mousedown + mouseup + click)
# ─────────────────────────────────────────────────────────────
_REACT_CLICK = """
var el = arguments[0];
['mousedown', 'mouseup', 'click'].forEach(function(evt) {
    el.dispatchEvent(new MouseEvent(evt, {
        view: window, bubbles: true, cancelable: true, buttons: 1
    }));
});
"""

def _do_click(driver, xpath, fallback_texts=None, timeout=30):
    """Click phần tử theo XPath; fallback tìm span theo text nếu cần."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            els = driver.find_elements(By.XPATH, xpath)
            for el in els:
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                    time.sleep(0.3)
                    if el.is_displayed():
                        try:
                            ActionChains(driver).move_to_element(el).click().perform()
                            time.sleep(0.8)
                            return True
                        except Exception:
                            pass
                    driver.execute_script("arguments[0].click();", el)
                    time.sleep(0.8)
                    return True
                except Exception:
                    pass

            if fallback_texts:
                ok = driver.execute_script("""
                    var texts = arguments[0].map(t => t.toLowerCase());
                    for (var sp of document.querySelectorAll('span')) {
                        var txt = (sp.innerText || sp.textContent || '').trim().toLowerCase();
                        if (texts.some(t => txt.includes(t))) {
                            var cur = sp;
                            while (cur && cur !== document.body) {
                                if (cur.getAttribute('role') === 'button' ||
                                    (cur.tagName === 'DIV' && cur.getAttribute('aria-label'))) {
                                    break;
                                }
                                cur = cur.parentElement;
                            }
                            var target = cur || sp;
                            target.scrollIntoView({block:'center'});
                            ['mousedown','mouseup','click'].forEach(ev =>
                                target.dispatchEvent(new MouseEvent(ev,
                                    {view:window,bubbles:true,cancelable:true,buttons:1})));
                            return true;
                        }
                    }
                    return false;
                """, fallback_texts)
                if ok:
                    time.sleep(0.8)
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False

def _wait_editor_ready(driver, uid, timeout=45):
    """Chờ ô nhập bài viết sẵn sàng."""
    deadline = time.time() + timeout
    tb_xpaths = [
        "//div[@role='dialog']//div[@role='textbox' and @contenteditable='true']",
        "//div[@role='textbox'][@data-lexical-editor='true']",
        "//div[@role='textbox'][contains(@aria-label,'Tạo bài viết') or contains(@aria-placeholder,'Tạo bài viết') or contains(@aria-label,'bài viết công khai') or contains(@aria-placeholder,'bài viết công khai')]",
        "//div[@role='textbox' and @contenteditable='true']",
    ]

    print(f"[{uid}] Đang chờ ô input bài viết sẵn sàng (tối đa {timeout}s)...")
    while time.time() < deadline:
        try:
            # 1. Popup Chọn đối tượng
            ck_xpath = (
                "//span[translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='công khai'"
                " or translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='public']"
            )
            luu_xpath = "//div[contains(@aria-label,'Lưu') or contains(@aria-label,'Save')][@role='button']"
            ck_els = driver.find_elements(By.XPATH, ck_xpath)
            luu_els = driver.find_elements(By.XPATH, luu_xpath)
            if ck_els and any(e.is_displayed() for e in ck_els) and luu_els and any(e.is_displayed() for e in luu_els):
                print(f"[{uid}] Xử lý popup 'Chọn đối tượng' → chọn Công khai và Lưu...")
                _do_click(driver, ck_xpath, ["công khai", "public"], timeout=5)
                time.sleep(0.5)
                _do_click(driver, luu_xpath, ["lưu", "save"], timeout=5)
                time.sleep(1)

            # 2. Popup Tiếp tục
            tiep_xpath = (
                "//div[@aria-label='Tiếp tục' or @aria-label='Continue'][@role='button']"
                " | //span[text()='Tiếp tục' or text()='Continue']"
            )
            tiep_els = driver.find_elements(By.XPATH, tiep_xpath)
            if tiep_els and any(e.is_displayed() for e in tiep_els):
                _do_click(driver, tiep_xpath, ["tiếp tục", "continue"], timeout=5)
                time.sleep(0.5)

            # 3. Tìm ô input
            for xp in tb_xpaths:
                els = driver.find_elements(By.XPATH, xp)
                for el in els:
                    if not el.is_displayed():
                        continue
                    sz = el.size
                    if sz.get('width', 0) < 50 or sz.get('height', 0) < 15:
                        continue
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                    time.sleep(0.3)
                    try:
                        p_els = el.find_elements(By.TAG_NAME, "p")
                        target_click = p_els[0] if (p_els and p_els[0].is_displayed()) else el
                        ActionChains(driver).move_to_element(target_click).click().perform()
                    except Exception:
                        driver.execute_script("arguments[0].focus(); arguments[0].click();", el)
                    time.sleep(0.8)
                    return el
        except Exception:
            pass
        time.sleep(1)

    return None

def _type_text(driver, uid, content, tb=None):
    """Gõ nội dung bài viết với tốc độ tự nhiên."""
    def _find_tb():
        tb_xpaths = [
            "//div[@role='dialog']//div[@role='textbox' and @contenteditable='true']",
            "//div[@role='textbox'][@data-lexical-editor='true']",
            "//div[@role='textbox'][contains(@aria-label,'Tạo bài viết') or contains(@aria-placeholder,'Tạo bài viết') or contains(@aria-label,'bài viết công khai') or contains(@aria-placeholder,'bài viết công khai')]",
            "//div[@role='textbox' and @contenteditable='true']",
        ]
        for xp in tb_xpaths:
            try:
                els = driver.find_elements(By.XPATH, xp)
                el = next((t for t in els if t.is_displayed() and t.size.get('width', 0) > 50), None)
                if el:
                    return el
            except Exception:
                pass
        return None

    def _char_delay(ch, idx):
        if ch in '.!?…':
            return random.uniform(0.30, 0.60)
        if ch in ',;:':
            return random.uniform(0.15, 0.30)
        if ch == ' ':
            return random.uniform(0.10, 0.20)
        return random.uniform(0.04, 0.12)

    for retry in range(3):
        target_tb = _find_tb() or tb
        if not target_tb:
            time.sleep(1)
            continue

        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", target_tb)
            time.sleep(0.3)
            try:
                p_els = target_tb.find_elements(By.TAG_NAME, "p")
                click_target = p_els[0] if (p_els and p_els[0].is_displayed()) else target_tb
                ActionChains(driver).move_to_element(click_target).click().perform()
            except Exception:
                driver.execute_script("arguments[0].focus(); arguments[0].click();", target_tb)
            time.sleep(0.5)

            target_tb = _find_tb() or target_tb
            print(f"[{uid}] Bắt đầu nhập nội dung ({len(content)} ký tự)...")

            typed = 0
            stale_hit = False
            for i, ch in enumerate(content):
                if typed > 0 and typed % 40 == 0:
                    fresh = _find_tb()
                    if fresh:
                        tb = fresh

                try:
                    try:
                        active = driver.switch_to.active_element
                        active.send_keys(ch)
                    except Exception as ex:
                        ex_s = str(ex)
                        if "BMP" in ex_s or "surrogate" in ex_s.lower():
                            driver.execute_script("document.execCommand('insertText', false, arguments[0]);", ch)
                        elif "stale" in ex_s.lower() or "no such element" in ex_s.lower():
                            stale_hit = True
                            break
                        else:
                            raise
                    typed += 1
                    time.sleep(_char_delay(ch, i))
                except Exception as e:
                    if "stale" in str(e).lower():
                        stale_hit = True
                        break
                    raise

            if stale_hit:
                time.sleep(1)
                continue

            print(f"[{uid}] ✅ Đã nhập xong nội dung.")
            time.sleep(0.8)
            return

        except Exception as e:
            if "stale" in str(e).lower():
                time.sleep(1)
                continue
            print(f"[{uid}] Lỗi nhập nội dung: {e}")
            return

def _upload_image(driver, uid, image_path=None):
    """Upload ảnh hoặc video vào bài đăng."""
    file_path = image_path
    if file_path and os.path.isdir(file_path):
        # Nếu truyền vào thư mục, chọn 1 file media ngẫu nhiên
        valid_ext = ('.png', '.jpg', '.jpeg', '.gif', '.mp4', '.mov', '.avi', '.webp')
        imgs = [os.path.join(file_path, f) for f in os.listdir(file_path) if f.lower().endswith(valid_ext)]
        file_path = random.choice(imgs) if imgs else None

    if not file_path or not os.path.exists(file_path):
        return

    input_xpaths = [
        "//div[@role='dialog']//div[contains(@aria-label,'Ảnh/video') or contains(@aria-label,'Photo/video')]/ancestor::div[.//input[@type='file']][1]//input[@type='file']",
        "//div[@role='dialog']//input[@type='file' and contains(@accept, 'video')]",
        "//div[@role='dialog'][.//div[@role='textbox']]//input[@type='file']",
        "//input[@type='file' and contains(@accept, 'video') and contains(@accept, 'mkv')]",
    ]

    file_input = None
    for xp in input_xpaths:
        try:
            els = driver.find_elements(By.XPATH, xp)
            for el in els:
                file_input = el
                break
            if file_input:
                break
        except Exception:
            pass

    if not file_input:
        print(f"[{uid}] ⚠️ Không tìm thấy ô tải file media!")
        return

    try:
        file_input.send_keys(file_path)
        print(f"[{uid}] ✅ Đã tải file lên form: {os.path.basename(file_path)}")
        time.sleep(random.uniform(3.0, 5.0))
    except Exception as e:
        print(f"[{uid}] ❌ Lỗi upload media: {e}")

def _click_publish(driver, uid) -> bool:
    """Bấm nút Đăng và chờ dialog đóng."""
    xpaths = [
        "//div[@role='dialog']//div[@aria-label='Đăng' or @aria-label='Post'][@role='button']",
        "//div[@aria-label='Đăng' or @aria-label='Post'][@role='button']",
        "//div[@role='button'][.//span[translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='đăng'"
        " or translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='post']]",
        "//div[contains(@aria-label,'Đăng') or contains(@aria-label,'Post')][@role='button']",
    ]

    DIALOG_XPATH = "//div[@role='dialog'][.//div[@role='textbox'] or contains(@aria-label,'Tạo bài viết') or contains(@aria-label,'Create')]"

    def _dialog_visible():
        try:
            els = driver.find_elements(By.XPATH, DIALOG_XPATH)
            return any(e.is_displayed() for e in els)
        except Exception:
            return False

    def _wait_dialog_close(timeout=60):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if not _dialog_visible():
                return True
            time.sleep(1)
        return False

    time.sleep(random.uniform(1.5, 2.5))
    deadline_btn = time.time() + 45
    while time.time() < deadline_btn:
        for xp in xpaths:
            try:
                for el in driver.find_elements(By.XPATH, xp):
                    if not el.is_displayed():
                        continue
                    if str(el.get_attribute("aria-disabled")).lower() == "true":
                        continue
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                    time.sleep(0.4)
                    try:
                        el.click()
                    except Exception:
                        driver.execute_script(_REACT_CLICK, el)
                    print(f"[{uid}] ✅ Đã bấm nút Đăng, chờ xác nhận...")
                    return _wait_dialog_close(timeout=60)
            except Exception:
                pass
        time.sleep(1.5)

    _do_click(driver, " | ".join(xpaths), ["đăng", "post"], timeout=10)
    return _wait_dialog_close(timeout=60)

def post_to_group(driver, uid, group_url, post_content=None, image_path=None) -> bool:
    """Thực hiện đăng bài vào một nhóm cụ thể."""
    group_url = group_url.rstrip("/")
    if not group_url.startswith("http"):
        group_url = f"https://www.facebook.com/groups/{group_url}"

    print(f"[{uid}] 🚀 Truy cập nhóm: {group_url}")
    driver.get(group_url)
    time.sleep(random.uniform(4, 6))

    open_xpaths = [
        "//div[@role='button'][@tabindex='0'][.//span[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'bạn viết gì đi') or contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'write something')]]",
        "//div[@role='button'][.//span[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'viết gì') or contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'nghĩ gì') or contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'mind')]]",
        "//div[@aria-label='Tạo bài viết' or @aria-label='Create post'][@role='button']",
    ]
    fallback_texts = [
        "bạn viết gì đi", "viết gì đi", "viết gì",
        "write something", "nghĩ gì", "mind", "tạo bài viết", "create post",
    ]

    for attempt in range(3):
        print(f"[{uid}] (Lần {attempt+1}) Mở khung đăng bài nhóm...")
        clicked = False
        for xp in open_xpaths:
            if _do_click(driver, xp, timeout=5):
                clicked = True
                break
        if not clicked:
            _do_click(driver, open_xpaths[0], fallback_texts, timeout=12)

        tb_el = _wait_editor_ready(driver, uid, timeout=45)
        if not tb_el:
            print(f"[{uid}] Không tìm thấy khung soạn thảo, tải lại trang nhóm...")
            driver.get(group_url)
            time.sleep(random.uniform(4, 6))
            continue

        try:
            content = post_content or ""
            if content:
                _type_text(driver, uid, content, tb=tb_el)
            if image_path:
                _upload_image(driver, uid, image_path)
            time.sleep(random.uniform(1.5, 2.5))
        except Exception as e:
            print(f"[{uid}] Lỗi soạn thảo: {e}")
            return False

        return _click_publish(driver, uid)

    return False

def verify_uid(dr, t_uid):
    """Kiểm tra tài khoản đã đăng nhập đúng UID chưa."""
    curr_url = safe_url(dr)
    if t_uid in curr_url or f"profile.php?id={t_uid}" in curr_url or "/me" in curr_url:
        return True
    try:
        cookies = dr.get_cookies()
        if any(c['name'] == 'c_user' and str(c['value']) == str(t_uid) for c in cookies):
            return True
        ps = dr.page_source
        if f'"userID":"{t_uid}"' in ps or f'"ACCOUNT_ID":"{t_uid}"' in ps:
            return True
    except Exception:
        pass
    return False

def run_single_account_post(cookie_line, slot_index, task_config):
    """Xử lý quy trình đăng bài nhóm cho 1 tài khoản."""
    parts = cookie_line.split("|")
    uid = parts[0].strip()
    password = parts[1].strip() if len(parts) > 1 else ""
    fa2_secret = ""
    cookie_str = ""

    for p in parts[2:]:
        p = p.strip()
        if "c_user=" in p or "sb=" in p or "datr=" in p or ";" in p:
            cookie_str = p
        elif p.isalnum() and len(p) >= 10:
            fa2_secret = p

    proxy_str = None
    if len(parts) >= 4:
        last_part = parts[-1].strip()
        if ":" in last_part and "c_user=" not in last_part and "sb=" not in last_part:
            proxy_str = last_part

    proxy_config = parse_proxy_str(proxy_str) if proxy_str else None
    profile_path = get_profile_path(uid)
    win_pos = get_window_pos(slot_index)

    print(f"[{uid}] 🚀 Bắt đầu tài khoản với slot #{slot_index}...")
    if proxy_str:
        print(f"[{uid}] 🌐 Sử dụng proxy: {proxy_str}")

    actual_cookies = []
    if cookie_str:
        for c in cookie_str.split(";"):
            c = c.strip()
            if "=" in c:
                k, v = c.split("=", 1)
                actual_cookies.append({"name": k.strip(), "value": v.strip()})

    driver = None
    try:
        driver, wait, _ = create_driver(
            user_data_dir=profile_path,
            proxy_config=proxy_config,
            window_pos=win_pos
        )

        driver.get("https://www.facebook.com/")
        time.sleep(5)

        # Kiểm tra Checkpoint
        curr_url = safe_url(driver)
        if "checkpoint" in curr_url.lower() or is_checkpoint(driver):
            if is_soft_checkpoint(driver):
                driver.get("https://www.facebook.com/")
                time.sleep(4)
            if is_checkpoint(driver):
                print(f"[{uid}] ❌ Tài khoản bị CHECKPOINT!")
                print(f"[{uid}] UI_STATUS|Die")
                return False

        # Kiểm tra Login
        is_logged_in = verify_uid(driver, uid)
        if not is_logged_in:
            if actual_cookies:
                expiry_time = int(time.time()) + (365 * 24 * 3600)
                for c_dict in actual_cookies:
                    try:
                        c_dict["domain"] = ".facebook.com"
                        c_dict["path"] = "/"
                        c_dict["expiry"] = expiry_time
                        driver.add_cookie(c_dict)
                    except Exception:
                        pass
                driver.refresh()
                time.sleep(6)
                is_logged_in = verify_uid(driver, uid)

            if not is_logged_in and password:
                print(f"[{uid}] Thử đăng nhập lại bằng thông tin tài khoản...")
                login_with_credentials(driver, uid, password, fa2_secret=fa2_secret)
                time.sleep(5)
                is_logged_in = verify_uid(driver, uid)

        if not is_logged_in:
            print(f"[{uid}] ❌ Đăng nhập thất bại!")
            print(f"[{uid}] UI_STATUS|Die")
            return False

        print(f"[{uid}] ✅ Đăng nhập thành công!")

        # ── Hành động trước khi đăng bài (ActionBeforePost) ──
        if task_config.get("ActionBeforePost"):
            cfg = task_config.get("ConfigBeforePost", {})
            print(f"[{uid}] ⚙️ Thực hiện hành động trước khi đăng bài...")
            if cfg.get("IsScrollFeed"):
                feed_time = cfg.get("ScrollTimeMax", 45)
                warm_up_account(driver, uid, warmup_time=feed_time, cfg=cfg)
            if cfg.get("IsReadNotifications"):
                for _ in range(cfg.get("ReadNotificationsCount", 1)):
                    read_one_random_notification(driver, uid)
            if cfg.get("IsChatWithEachOther"):
                run_two_way_chat(driver=driver, uid=uid, task_config=task_config)

        # ── Đăng bài vào danh sách nhóm (CustomGroupPostsList) ──
        posts_list = task_config.get("CustomGroupPostsList", [])
        max_posts = int(task_config.get("MaxPostsPerAcc", 3))
        delay_min = int(task_config.get("DelayMin", 15))
        delay_max = int(task_config.get("DelayMax", 30))
        if delay_max < delay_min:
            delay_max = delay_min

        scanned_joined_groups = None
        success_count = 0

        for post_item in posts_list:
            if success_count >= max_posts:
                print(f"[{uid}] Đã đạt giới hạn {max_posts} bài đăng cho tài khoản này.")
                break

            target_gid = str(post_item.get("GroupId", "")).strip()
            raw_content = post_item.get("Content", "")
            final_content = spin_text(raw_content)
            media_path = post_item.get("MediaPath", "")
            post_type = post_item.get("PostType", "Text")

            target_urls = []
            if not target_gid or target_gid == "Nhóm đã tham gia" or target_gid.lower() == "all":
                if scanned_joined_groups is None:
                    print(f"[{uid}] 🔍 Quét danh sách các nhóm tài khoản đã tham gia...")
                    scanned_joined_groups = get_joined_groups(driver, uid=uid) or []
                if scanned_joined_groups:
                    chosen = random.choice(scanned_joined_groups)
                    gid_val = chosen.get("uid") if chosen.get("uid") != "N/A" else chosen.get("link")
                    target_urls.append(gid_val)
                else:
                    print(f"[{uid}] ⚠️ Không tìm thấy nhóm nào tài khoản đã tham gia.")
            else:
                target_urls.append(target_gid)

            for g_url in target_urls:
                if success_count >= max_posts:
                    break

                res = post_to_group(driver, uid, g_url, post_content=final_content, image_path=media_path)
                if res:
                    success_count += 1
                    print(f"[{uid}] ✅ Đăng bài thành công vào: {g_url} ({success_count}/{max_posts})")
                    print(f"[{uid}] UI_PROGRESS_SUCCESS")
                else:
                    print(f"[{uid}] ⚠️ Đăng bài không thành công vào: {g_url}")

                if success_count < max_posts:
                    d_wait = random.randint(delay_min, delay_max)
                    print(f"[{uid}] ⏳ Nghỉ {d_wait}s trước bài tiếp theo...")
                    time.sleep(d_wait)

        # ── Hành động sau khi đăng bài (ActionAfterPost) ──
        if task_config.get("ActionAfterPost"):
            cfg = task_config.get("ConfigAfterPost", {})
            print(f"[{uid}] ⚙️ Thực hiện hành động sau khi đăng bài...")
            if cfg.get("IsScrollFeed"):
                feed_time = cfg.get("ScrollTimeMax", 45)
                warm_up_account(driver, uid, warmup_time=feed_time, cfg=cfg)
            if cfg.get("IsReadNotifications"):
                for _ in range(cfg.get("ReadNotificationsCount", 1)):
                    read_one_random_notification(driver, uid)
            if cfg.get("IsChatWithEachOther"):
                run_two_way_chat(driver=driver, uid=uid, task_config=task_config)

        print(f"[{uid}] 🎉 Hoàn thành nhiệm vụ đăng bài nhóm ({success_count} bài đăng)!")
        return True

    except Exception as e:
        print(f"[{uid}] ❌ Lỗi tiến trình tài khoản: {e}")
        return False
    finally:
        if driver:
            try:
                cleanup_seleniumwire(driver)
                driver.quit()
            except Exception:
                pass

def run_post_groups(task_config):
    """Entry point chính để chạy tiến trình Đăng bài nhóm đa luồng."""
    accounts = task_config.get("SelectedAccountsInfo", [])
    if not accounts:
        print("❌ Không có tài khoản nào được chọn để chạy.")
        return

    max_threads = int(task_config.get("MaxThreads", 2))
    is_repeat = task_config.get("IsRepeat", False)
    repeat_count = int(task_config.get("RepeatCount", 1)) if is_repeat else 1
    if repeat_count < 1:
        repeat_count = 1

    is_reset_dcom = task_config.get("IsResetDcom", False)
    reset_dcom_after = int(task_config.get("ResetDcomAfter", 5))
    accounts_processed = 0

    cycle = 1
    while cycle <= repeat_count:
        if is_repeat:
            #print(f"\n🔄 BẮT ĐẦU VÒNG LẶP THỨ {cycle}/{repeat_count}...")
            pass

        batch_id = 0
        for i in range(0, len(accounts), max_threads):
            batch = accounts[i:i + max_threads]
            print(f"\n📦 Chạy đợt #{batch_id + 1} ({len(batch)} tài khoản)...")

            with ThreadPoolExecutor(max_workers=max_threads) as executor:
                futures = []
                for idx, acc_line in enumerate(batch):
                    slot = idx % max_threads
                    futures.append(executor.submit(run_single_account_post, acc_line, slot, task_config))
                for f in futures:
                    try:
                        f.result()
                    except Exception as ex:
                        print(f"❌ Lỗi luồng: {ex}")

            accounts_processed += len(batch)
            batch_id += 1

            # Xử lý Reset DCOM sau N tài khoản
            if is_reset_dcom and reset_dcom_after > 0 and accounts_processed >= reset_dcom_after:
                print(f"🔄 Đã chạy qua {accounts_processed} tài khoản → Tiến hành Reset DCOM lấy IP mới...")
                try:
                    import subprocess
                    subprocess.run(["net", "stop", "RasMan"], capture_output=True, text=True, timeout=15)
                    time.sleep(2)
                    subprocess.run(["net", "start", "RasMan"], capture_output=True, text=True, timeout=15)
                    time.sleep(8)
                    accounts_processed = 0
                except Exception as e_dcom:
                    print(f"⚠️ Lỗi reset DCOM: {e_dcom}")

        cycle += 1
        if cycle <= repeat_count:
            print(f" Nghỉ 60s trước khi sang vòng lặp tiếp theo...")
            time.sleep(60)

if __name__ == "__main__":
    config_file = "post_group_config.json"
    if len(sys.argv) > 1:
        config_file = sys.argv[1].strip()

    if os.path.exists(config_file):
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                cfg_data = json.load(f)
            run_post_groups(cfg_data)
        except Exception as err:
            print(f"❌ Lỗi khi đọc file config '{config_file}': {err}")
    else:
        print(f"❌ Không tìm thấy file cấu hình: {config_file}")
