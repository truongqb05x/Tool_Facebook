# -*- coding: utf-8 -*-
"""
Module Comment TuongTacCheo (TTC) - Tương thích với Mode 9 trong mode_handlers.py
Tích hợp trực tiếp với UI WPF qua cấu hình json và hỗ trợ chạy đa luồng.
"""
import time
import os
import sys
import random
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
LOGIC_DIR = os.path.dirname(CURRENT_DIR)
ROOT_DIR = os.path.dirname(LOGIC_DIR)

for p in [ROOT_DIR, LOGIC_DIR, CURRENT_DIR]:
    if p not in sys.path:
        sys.path.insert(0, p)

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

logging.getLogger('seleniumwire').setLevel(logging.CRITICAL)

from utils.driver_utils import create_driver
from config import config
from utils.account_registry import parse_proxy_str, resolve_task_proxy
from utils.helpers import safe_url, is_checkpoint, is_soft_checkpoint, cleanup_seleniumwire, get_profile_path, type_human_like
from core.globals import get_window_pos
from actions.feed_actions import warm_up_account
from actions.utils.read_notifications import read_one_random_notification
from actions.utils.chat_two_ways import run_two_way_chat
from actions.utils.login import login_with_credentials, verify_and_relogin
from actions.utils.change_language_vie import check_and_change_language_to_vi
from actions.TTC.get_job import fetch_ttc_jobs

# Global state cho nhiệm vụ TTC
TTC_JOB_LOCK = threading.Lock()
GLOBAL_TTC_JOBS = []
SEEN_TTC_JOBS = set()
BLOCKED_ACCOUNTS = set()





def get_next_ttc_job(access_token, uid):
    """Lấy job tiếp theo từ hàng đợi chung hoặc gọi API TTC nếu hàng đợi rỗng"""
    global GLOBAL_TTC_JOBS, SEEN_TTC_JOBS
    history_file = getattr(config, "TTC_COMMENTED_FILE", "resources/ttc_commented.txt")
    
    with TTC_JOB_LOCK:
        if GLOBAL_TTC_JOBS:
            return GLOBAL_TTC_JOBS.pop(0)

        # Lấy thêm job mới từ TTC
        print(f"[{uid}] 🔄 Đang lấy thêm job mới từ TuongTacCheo...")
        try:
            # Chỉ get job về từ TTC theo cấu hình mẫu trong get_job.py để các nick cùng chạy
            new_jobs = fetch_ttc_jobs(access_token=access_token)
            if new_jobs and isinstance(new_jobs, list):
                commented_ids = set()
                if os.path.exists(history_file):
                    with open(history_file, "r", encoding="utf-8") as f:
                        commented_ids = set(l.strip() for l in f if l.strip())

                for j in new_jobs:
                    if isinstance(j, dict) and "idpost" in j:
                        jid = str(j.get("idpost"))
                        if jid not in commented_ids and jid not in SEEN_TTC_JOBS:
                            GLOBAL_TTC_JOBS.append(j)
                            SEEN_TTC_JOBS.add(jid)

            if GLOBAL_TTC_JOBS:
                return GLOBAL_TTC_JOBS.pop(0)
        except Exception as e:
            print(f"[{uid}] ❌ Lỗi lấy job TTC: {e}")

    return None


def execute_comment_on_post(driver, uid, job_link, job_id, comments_list):
    """
    Thực hiện comment bài viết Facebook từ link TTC.
    comments_list: list dict [{'Content': '...', 'CommentType': 'Text'/'Image', 'ImagePath': '...'}]
    """
    history_file = getattr(config, "TTC_COMMENTED_FILE", "resources/ttc_commented.txt")

    try:
        print(f"[{uid}] 📄 [TTC] Truy cập bài viết: {job_link}...")
        driver.get(job_link)
        time.sleep(5)

        if "/reel/" in driver.current_url:
            print(f"[{uid}] ⚠️ Link là Facebook Reel, bỏ qua: {driver.current_url}")
            return False

        # Chọn 1 nội dung bình luận từ cấu hình
        if comments_list:
            chosen_cfg = random.choice(comments_list)
        else:
            chosen_cfg = {"Content": "Up bài nhé", "CommentType": "Text", "ImagePath": ""}

        is_image_comment = chosen_cfg.get("CommentType") == "Image"
        content = chosen_cfg.get("Content", "").strip()
        image_path = chosen_cfg.get("ImagePath", "").strip()

        # Tìm textbox comment
        textbox_xpath = '//div[@role="textbox"]'
        comment_input = None
        try:
            comment_input = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.XPATH, textbox_xpath))
            )
        except Exception:
            pass

        if not comment_input:
            print(f"[{uid}] ❌ Không tìm thấy ô comment trên bài viết TTC.")
            return False

        print(f"[{uid}] ✍️ Bắt đầu gửi comment TTC...")
        time.sleep(random.uniform(3, 6))

        if is_image_comment and image_path and os.path.exists(image_path):
            # CHẾ ĐỘ COMMENT ẢNH
            ActionChains(driver).move_to_element(comment_input).click().perform()
            time.sleep(random.uniform(2, 3))

            file_input = None
            try:
                attach_btn = driver.find_element(
                    By.XPATH,
                    "//div[@aria-label='Đính kèm một ảnh hoặc video' or @aria-label='Attach a photo or video']/ancestor::li//input[@type='file']"
                )
                file_input = attach_btn
            except Exception:
                pass

            if not file_input:
                try:
                    els = driver.find_elements(By.CSS_SELECTOR, "#focused-state-actions-list input[type='file']")
                    if els: file_input = els[0]
                except Exception:
                    pass

            if not file_input:
                try:
                    els = driver.find_elements(By.CSS_SELECTOR, "form[role='presentation'] input[type='file']")
                    if els: file_input = els[0]
                except Exception:
                    pass

            if not file_input:
                print(f"[{uid}] ❌ Không tìm thấy input file đính kèm ảnh.")
                return False

            file_input.send_keys(os.path.abspath(image_path))
            print(f"[{uid}] 🖼️ Đã tải ảnh lên: {os.path.basename(image_path)}")

            if content:
                try:
                    type_human_like(driver, content)
                except Exception:
                    pass

            # Chờ nút Đăng hoặc Submit
            submitted = False
            start_wait = time.time()
            while time.time() - start_wait < 30:
                for submit_xpath in [
                    "//div[@id='focused-state-composer-submit']//div[@role='button' and not(@aria-disabled='true')]",
                    "//div[@aria-label='Đăng bình luận' and @role='button' and not(@aria-disabled='true')]",
                    "//div[@aria-label='Post comment' and @role='button' and not(@aria-disabled='true')]",
                ]:
                    try:
                        btn = driver.find_element(By.XPATH, submit_xpath)
                        if btn.is_displayed():
                            btn.click()
                            submitted = True
                            print(f"[{uid}] ✅ Đã bấm nút đăng comment ảnh thành công.")
                            break
                    except Exception:
                        continue
                if submitted:
                    break
                time.sleep(1)

            if not submitted:
                ActionChains(driver).send_keys(Keys.ENTER).perform()

            time.sleep(10)
        else:
            # CHẾ ĐỘ COMMENT TEXT
            if not content:
                content = "Check inbox nhé"
            ActionChains(driver).move_to_element(comment_input).click().perform()
            time.sleep(1)
            type_human_like(driver, content)
            time.sleep(1)
            ActionChains(driver).send_keys(Keys.ENTER).perform()
            print(f"[{uid}] ✅ Đã gửi comment text: '{content}'")
            time.sleep(5)

        # Kiểm tra Modal chặn tính năng Facebook
        try:
            block_modal_selectors = [
                "//*[contains(text(), 'Giờ bạn chưa dùng được tính năng này')]",
                "//*[contains(text(), 'chưa dùng được tính năng này')]",
                "//*[contains(text(), 'giới hạn tần suất bạn đăng bài')]",
            ]
            for sel in block_modal_selectors:
                if driver.find_elements(By.XPATH, sel):
                    print(f"[{uid}] ⚠️ Phát hiện modal chặn tính năng của Facebook!")
                    try:
                        ok_btns = driver.find_elements(By.XPATH, "//div[@role='button']//span[text()='OK']")
                        if ok_btns: ok_btns[0].click()
                    except Exception:
                        pass
                    return "BLOCK_MODAL_DETECTED"
        except Exception:
            pass

        # Lưu lịch sử TTC đã làm
        if job_id:
            try:
                os.makedirs(os.path.dirname(os.path.abspath(history_file)), exist_ok=True)
                with open(history_file, "a", encoding="utf-8") as f:
                    f.write(f"{job_id}\n")
            except Exception:
                pass

        return True

    except Exception as e:
        print(f"[{uid}] ❌ Lỗi xử lý comment TTC: {e}")
        return False


def run_single_account_ttc(account_line, slot_index, task_config, cycle_count=1):
    """Xử lý toàn bộ quy trình cho một tài khoản Facebook chạy Comment TTC"""
    parts = account_line.split("|")
    uid = parts[0].strip()
    password = parts[1].strip() if len(parts) > 1 else ""
    fa2_secret = ""
    cookie_str = ""

    for p in parts[2:]:
        p = p.strip()
        if not p:
            continue
        if "c_user=" in p or "sb=" in p or "datr=" in p:
            cookie_str = p
        elif p.isalnum() and len(p) >= 10:
            fa2_secret = p

    proxy_field = ""
    if len(parts) >= 5:
        p_last = parts[-1].strip()
        if ":" in p_last or (p_last.isalnum() and len(p_last) > 10 and "c_user=" not in p_last):
            proxy_field = p_last
    elif len(parts) >= 4:
        p_last = parts[-1].strip()
        if ":" in p_last and "c_user=" not in p_last:
            proxy_field = p_last

    proxy_config, proxy_str = resolve_task_proxy(uid, proxy_field, task_config, cycle_count)
    custom_profile_dir = task_config.get("ProfilePath") or task_config.get("profilePath")
    profile_path = get_profile_path(uid, custom_profile_dir=custom_profile_dir)
    win_pos = get_window_pos(slot_index)

    _proxy_display = ":".join((proxy_str or "Direct").split(":")[:2])
    print(f"[{uid}] 🚀 Bắt đầu tài khoản với slot #{slot_index} (Proxy: {_proxy_display})...")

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

        # Kiểm tra Login và Đăng nhập lại theo phương thức hệ thống (Cookie / Password / 2FA / Tự động)
        print(f"[{uid}] 🔍 Đang kiểm tra trạng thái đăng nhập...")
        is_logged_in = verify_and_relogin(driver, uid, task_config)

        if not is_logged_in:
            print(f"[{uid}] ❌ Đăng nhập thất bại!")
            print(f"[{uid}] UI_STATUS|Die")
            return False

        try:
            check_and_change_language_to_vi(driver, uid)
        except Exception:
            pass

        print(f"[{uid}] ✅ Đăng nhập thành công!")
        print(f"[{uid}] UI_STATUS|Live")

        # ── Hành động trước khi comment (ActionBeforePost) ──
        if task_config.get("ActionBeforePost"):
            cfg = task_config.get("ConfigBeforePost", {})
            print(f"[{uid}] ⚙️ Thực hiện hành động trước khi comment...")
            if cfg.get("IsScrollFeed"):
                feed_time = cfg.get("ScrollTimeMax", 45)
                warm_up_account(driver, uid, warmup_time=feed_time, cfg=cfg)
            if cfg.get("IsReadNotifications"):
                for _ in range(cfg.get("ReadNotificationsCount", 1)):
                    read_one_random_notification(driver, uid)
            if cfg.get("IsChatWithEachOther"):
                run_two_way_chat(driver=driver, uid=uid, task_config=task_config)

        # ── Quy trình thực thi Comment TTC (Mode 9) ──
        ttc_token = task_config.get("TtcAccessToken", "").strip()
        comments_list = task_config.get("TtcCommentsList", [])
        max_comments = int(task_config.get("MaxComments", 5))
        delay_min = int(task_config.get("DelayMin", 15))
        delay_max = int(task_config.get("DelayMax", 30))
        if delay_max < delay_min:
            delay_max = delay_min

        success_count = 0
        retry_no_job = 0
        while success_count < max_comments:
            job = get_next_ttc_job(ttc_token, uid)
            if not job:
                retry_no_job += 1
                wait_time = random.randint(10, 15)
                print(f"[{uid}] ⏳ Tạm thời chưa có job mới từ TTC, chờ {wait_time}s để thử lại (Lần {retry_no_job})...")
                time.sleep(wait_time)
                continue

            retry_no_job = 0

            job_id = job.get("idpost")
            job_link = job.get("link")
            if not job_id or not job_link:
                continue

            res = execute_comment_on_post(driver, uid, job_link, job_id, comments_list)

            if res == "BLOCK_MODAL_DETECTED":
                print(f"[{uid}] 🛑 Bị chặn tính năng bình luận. Dừng tài khoản này.")
                BLOCKED_ACCOUNTS.add(uid)
                break

            if res is True:
                success_count += 1
                print(f"[{uid}] ✅ Comment thành công Job TTC: {job_id} ({success_count}/{max_comments})")
                print(f"[{uid}] UI_PROGRESS_SUCCESS")
            else:
                print(f"[{uid}] ⚠️ Không comment được Job TTC: {job_id}")

            if success_count < max_comments:
                d_wait = random.randint(delay_min, delay_max)
                print(f"[{uid}] ⏳ Nghỉ {d_wait}s trước khi làm job TTC tiếp theo...")
                time.sleep(d_wait)

        # ── Hành động sau khi comment (ActionAfterPost) ──
        if task_config.get("ActionAfterPost"):
            cfg = task_config.get("ConfigAfterPost", {})
            print(f"[{uid}] ⚙️ Thực hiện hành động sau khi hoàn thành comment...")
            if cfg.get("IsScrollFeed"):
                feed_time = cfg.get("ScrollTimeMax", 45)
                warm_up_account(driver, uid, warmup_time=feed_time, cfg=cfg)
            if cfg.get("IsReadNotifications"):
                for _ in range(cfg.get("ReadNotificationsCount", 1)):
                    read_one_random_notification(driver, uid)
            if cfg.get("IsChatWithEachOther"):
                run_two_way_chat(driver=driver, uid=uid, task_config=task_config)

        print(f"[{uid}] 🎉 Hoàn thành nhiệm vụ Comment TTC ({success_count} lượt comment)!")
        return True

    except Exception as e:
        print(f"[{uid}] ❌ Lỗi tiến trình tài khoản TTC: {e}")
        return False
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
            cleanup_seleniumwire(driver)


def run_comment_ttc(config_file_path=None):
    """Entry point chính để chạy tiến trình Comment TTC đa luồng."""
    if not config_file_path:
        config_file_path = "ttc_config.json"

    if not os.path.exists(config_file_path):
        print(f"❌ Không tìm thấy file cấu hình: {config_file_path}")
        return

    with open(config_file_path, "r", encoding="utf-8") as f:
        task_config = json.load(f)

    if "DisableImageLoad" in task_config:
        config.DISABLE_IMAGE_LOAD = bool(task_config.get("DisableImageLoad"))
    elif "disableImageLoad" in task_config:
        config.DISABLE_IMAGE_LOAD = bool(task_config.get("disableImageLoad"))

    accounts = task_config.get("Accounts", [])
    if not accounts:
        print("❌ Không có tài khoản nào trong cấu hình!")
        return

    max_threads = int(task_config.get("MaxThreads", 3))
    is_repeat = task_config.get("IsRepeat", False)
    repeat_count = int(task_config.get("RepeatCount", 1)) if is_repeat else 1
    if repeat_count < 1:
        repeat_count = 1

    is_reset_dcom = task_config.get("IsResetDcom", False)
    reset_dcom_after = int(task_config.get("ResetDcomAfter", 5))
    accounts_processed = 0

    print(f"🚀 BẮT ĐẦU TIẾN TRÌNH COMMENT TTC ({len(accounts)} tài khoản, {max_threads} luồng, {repeat_count} vòng lặp)")

    cycle = 1
    while cycle <= repeat_count:
        if is_repeat:
            print(f"\n🔄 BẮT ĐẦU VÒNG LẶP THỨ {cycle}/{repeat_count}...")

        batch_id = 0
        for i in range(0, len(accounts), max_threads):
            batch = accounts[i:i + max_threads]
            proxy_turn = f"{cycle}_{batch_id}"
            print(f"\n📦 Chạy đợt #{batch_id + 1} ({len(batch)} tài khoản)...")

            with ThreadPoolExecutor(max_workers=max_threads) as executor:
                futures = []
                for idx, acc_line in enumerate(batch):
                    slot = idx % max_threads
                    futures.append(executor.submit(run_single_account_ttc, acc_line, slot, task_config, proxy_turn))

                    # Giãn cách mở tài khoản giữa các luồng
                    delay_acc_min = int(task_config.get("DelayAccountMin", 0))
                    delay_acc_max = int(task_config.get("DelayAccountMax", 0))
                    if delay_acc_max > 0 and idx < len(batch) - 1:
                        delay_s = random.randint(delay_acc_min, delay_acc_max)
                        time.sleep(delay_s)

                for fut in futures:
                    try:
                        fut.result()
                    except Exception as ex:
                        print(f"❌ Lỗi luồng: {ex}")

            accounts_processed += len(batch)
            batch_id += 1
            if batch_id > 0:
                print("UI_CLEAR_LOG")

            # Xử lý Reset DCOM sau N tài khoản
            if is_reset_dcom and reset_dcom_after > 0 and accounts_processed >= reset_dcom_after:
                print(f"🔄 Đã chạy qua {accounts_processed} tài khoản → Tiến hành Reset DCOM lấy IP mới...")
                try:
                    import subprocess
                    subprocess.run(["net", "stop", "RasMan"], capture_output=True, text=True, timeout=15)
                    time.sleep(2)
                    subprocess.run(["net", "start", "RasMan"], capture_output=True, text=True, timeout=15)
                    time.sleep(8)
                    from core.globals import KIOT_PROXY_LOCK, KIOT_PROXY_CACHE
                    with KIOT_PROXY_LOCK:
                        KIOT_PROXY_CACHE.clear()
                    accounts_processed = 0
                except Exception as e_dcom:
                    print(f"⚠️ Lỗi reset DCOM: {e_dcom}")

        cycle += 1
        if cycle <= repeat_count:
            print(f" Nghỉ 60s trước khi sang vòng lặp tiếp theo...")
            time.sleep(60)

    print("\n🏁 TẤT CẢ TIẾN TRÌNH COMMENT TTC ĐÃ HOÀN THÀNH!")


if __name__ == "__main__":
    cfg_arg = sys.argv[1] if len(sys.argv) > 1 else "ttc_config.json"
    run_comment_ttc(cfg_arg)
