# -*- coding: utf-8 -*-
"""
Module hỗ trợ giải FunCaptcha (Arkose Labs) trên Facebook tự động qua OMOCaptcha Extension.
"""
import os
import time
from selenium.webdriver.common.by import By


def is_facebook_security_checkpoint(driver) -> bool:
    """
    Kiểm tra trang hiện tại có phải màn hình Running security checks / FunCaptcha không.
    """
    try:
        # Kiểm tra nhanh URL
        curr_url = (driver.current_url or "").lower()
        if "601051028565049" in curr_url:
            return False
        try:
            ps = (driver.page_source or "").lower()
            if "automated behavior" in ps or "hành vi tự động" in ps:
                return False
        except Exception:
            pass
        if "checkpoint" in curr_url:
            return True

        # Kiểm tra tiêu đề / nội dung trang
        page_text = ""
        try:
            body = driver.find_element(By.TAG_NAME, "body")
            page_text = (body.text or "").lower()
        except Exception:
            pass

        checkpoint_keywords = [
            "running security checks",
            "complete a challenge to verify you're a human",
            "solve a puzzle to continue",
            "trình kiểm tra bảo mật",
            "xác minh bạn là con người",
            "hoàn thành thử thách",
            "kiểm tra bảo mật"
        ]

        for kw in checkpoint_keywords:
            if kw in page_text:
                return True

        # Kiểm tra sự xuất hiện của iframe arkose / funcaptcha
        iframes = driver.find_elements(By.XPATH, "//iframe[contains(@src, 'arkose') or contains(@src, 'funcaptcha') or contains(@id, 'arkose') or contains(@id, 'fc-iframe')]")
        if iframes:
            return True

    except Exception:
        pass
    return False


def find_and_click_start_recursive(driver, depth: int = 0, max_depth: int = 4, log_prefix: str = "[Captcha]") -> bool:
    """
    Duyệt đệ quy tìm và nhấn nút 'Start' / 'Bắt đầu' của Arkose Labs
    (nút này thường nằm sâu bên trong iframe#arkose-captcha).
    """
    if depth > max_depth:
        return False

    # 1. Tìm nút Start ở frame hiện tại
    start_selectors = [
        "//button[contains(translate(., 'START', 'start'), 'start') or contains(., 'Bắt đầu')]",
        "//div[@role='button'][contains(translate(., 'START', 'start'), 'start') or contains(., 'Bắt đầu')]",
        "//a[@role='button'][contains(translate(., 'START', 'start'), 'start') or contains(., 'Bắt đầu')]",
        "//a[contains(translate(., 'START', 'start'), 'start')]",
        "button[aria-label*='Start' i]",
        "button[type='button']"
    ]

    for sel in start_selectors:
        try:
            if sel.startswith("//"):
                btns = driver.find_elements(By.XPATH, sel)
            else:
                btns = driver.find_elements(By.CSS_SELECTOR, sel)

            for btn in btns:
                text = (btn.text or btn.get_attribute("aria-label") or "").strip().lower()
                if "start" in text or "bắt đầu" in text:
                    try:
                        print(f"{log_prefix} 👉 Tìm thấy nút '{btn.text or text}', đang nhấn...")
                        btn.click()
                        return True
                    except Exception:
                        try:
                            driver.execute_script("arguments[0].click();", btn)
                            return True
                        except Exception:
                            pass
        except Exception:
            pass

    # 2. Duyệt các iframe con
    child_frames = driver.find_elements(By.TAG_NAME, "iframe")
    for cf in child_frames:
        try:
            driver.switch_to.frame(cf)
            if find_and_click_start_recursive(driver, depth=depth + 1, max_depth=max_depth, log_prefix=log_prefix):
                return True
            driver.switch_to.parent_frame()
        except Exception:
            try:
                driver.switch_to.parent_frame()
            except Exception:
                pass

    return False


def solve_facebook_funcaptcha_extension(driver, timeout: int = 1200, log_prefix: str = "[Captcha-Extension]") -> bool:
    """
    Giải FunCaptcha (Arkose Labs) trên Facebook bằng OMOCaptcha Extension:
    - Bấm nút 'Start' nếu Arkose đang đợi bấm nút bắt đầu.
    - Để Extension OMOCaptcha tự động phát hiện, trích xuất dải ảnh sprite gốc,
      tính toán nấc xoay và submit hoàn toàn tự động.
    - Giám sát trạng thái checkpoint cho đến khi vượt qua thành công.
    - Thời gian chờ: 1200 giây (20 phút).
    """

    start_time = time.time()
    last_start_click = 0

    while time.time() - start_time < timeout:
        driver.switch_to.default_content()

        # Kiểm tra nếu đã vượt qua checkpoint
        if not is_facebook_security_checkpoint(driver):
            elapsed = time.time() - start_time
            print(f"{log_prefix} VƯỢT CHECKPOINT THÀNH CÔNG! Extension OMOCaptcha đã giải xong ({elapsed:.1f}s).")
            return True

        # Hỗ trợ click nút 'Start' nếu Arkose đang chờ click bắt đầu
        if time.time() - start_time < 30 and (time.time() - last_start_click > 4):
            driver.switch_to.default_content()
            if find_and_click_start_recursive(driver, log_prefix=log_prefix):
                last_start_click = time.time()

        time.sleep(1.5)

    driver.switch_to.default_content()
    if not is_facebook_security_checkpoint(driver):
        print(f"{log_prefix} 🎉 Captcha đã hoàn thành!")
        return True

    print(f"{log_prefix} ⚠️ Hết thời gian chờ Extension giải Captcha ({timeout}s / {timeout//60} phút)!")
    return False


def solve_facebook_funcaptcha(
    driver,
    api_key: str = None,
    provider: str = None,
    timeout: int = 1200,
    proxy: dict = None,
    log_prefix: str = "[Captcha]",
    **kwargs
) -> bool:
    """
    Hàm giải FunCaptcha trên Facebook (sử dụng OMOCaptcha Extension).
    """
    return solve_facebook_funcaptcha_extension(driver, timeout=timeout, log_prefix=log_prefix)
