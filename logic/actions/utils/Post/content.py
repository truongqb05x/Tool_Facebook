# -*- coding: utf-8 -*-
"""
content.py — Nhập nội dung văn bản vào ô soạn thảo bài đăng.
"""
import time
import random
from selenium.webdriver.common.by import By
from utils.helpers import type_human_like

def type_content(driver, uid, post_content=None):
    """Nhập nội dung bài viết vào textbox contenteditable."""
    content = post_content if post_content else f"Hôm nay thật tuyệt vời! {random.randint(1000, 9999)}"
    print(f"[Account-{uid}] Đang nhập nội dung bài viết: '{content}'")

    textbox_xpath = "//div[@role='textbox' and @contenteditable='true']"
    textboxes = driver.find_elements(By.XPATH, textbox_xpath)
    tb = next((t for t in textboxes if t.is_displayed()), None)

    if not tb:
        print(f"[Account-{uid}] Lỗi: Không tìm thấy ô nhập nội dung!")
        return

    try:
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", tb)
        time.sleep(0.5)
        type_human_like(driver, content, element=tb)
    except Exception as e:
        print(f"[Account-{uid}] Lỗi gõ bằng type_human_like, thử fallback... ({e})")
        try:
            driver.execute_script("arguments[0].focus(); arguments[0].click();", tb)
            time.sleep(0.5)
            type_human_like(driver, content, element=None)
        except Exception as e2:
            print(f"[Account-{uid}] Lỗi nhập nội dung fallback: {e2}")

    time.sleep(2)
