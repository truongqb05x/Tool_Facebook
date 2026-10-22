import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def check_is_vietnamese(driver):
    """Kiểm tra chi tiết các dấu hiệu tiếng Việt trên trang Facebook."""
    reasons = []
    try:
        # 1. Kiểm tra thuộc tính lang của thẻ <html>
        lang = (driver.execute_script("return document.documentElement.lang || '';") or "").lower().strip()
        if lang.startswith("vi"):
            reasons.append(f"html lang='{lang}'")

        # 2. Kiểm tra meta tags
        meta_locale = (driver.execute_script("""
            var og = document.querySelector('meta[property="og:locale"]');
            if (og && og.content) return og.content;
            var cl = document.querySelector('meta[http-equiv="content-language"]');
            if (cl && cl.content) return cl.content;
            return '';
        """) or "").lower().strip()
        if "vi" in meta_locale:
            reasons.append(f"meta locale='{meta_locale}'")

        # 3. Kiểm tra cookie locale
        for c in driver.get_cookies():
            if c.get("name") == "locale" and "vi" in str(c.get("value", "")).lower():
                reasons.append(f"cookie locale='{c.get('value')}'")

        # 4. Tìm cấu hình JSON Facebook trong page_source
        ps = driver.page_source
        if '"locale":"vi_VN"' in ps or '"locale":"vi"' in ps or '"_js_locale":"vi_VN"' in ps or '"language":"vi"' in ps:
            reasons.append("json config locale='vi_VN'")

        # 5. Tìm phần tử giao diện đặc trưng tiếng Việt
        vi_elements = driver.find_elements(By.XPATH, 
            "//*[contains(text(), 'Trang chủ') or contains(text(), 'Thông báo') or contains(text(), 'Bạn bè') or "
            "contains(text(), 'Tìm kiếm') or contains(text(), 'Bạn đang nghĩ gì') or contains(text(), 'Bảng feed') or "
            "contains(text(), 'Đăng nhập') or contains(text(), 'Tạo tài khoản mới') or contains(text(), 'Tiếng Việt') or "
            "contains(@aria-label, 'Trang chủ') or contains(@aria-label, 'Thông báo') or contains(@placeholder, 'Tìm kiếm')]"
        )
        if vi_elements:
            matched_txt = [e.text.strip() for e in vi_elements if e.text.strip()][:3]
            reasons.append(f"phần tử UI ({', '.join(matched_txt) if matched_txt else 'aria-label/icon'})")

        # 6. Kiểm tra các từ khóa Tiếng Việt trong văn bản body
        try:
            body_text = driver.find_element(By.TAG_NAME, "body").text.lower()
            vi_words = [
                "trang chủ", "bạn đang nghĩ gì", "thông báo", "bạn bè",
                "tìm kiếm", "bình luận", "chia sẻ", "thích", "đăng nhập",
                "tạo tài khoản", "video", "menu", "cài đặt"
            ]
            found_words = [w for w in vi_words if w in body_text]
            if len(found_words) >= 2:
                reasons.append(f"văn bản body ({', '.join(found_words[:3])})")
        except Exception:
            pass

    except Exception:
        pass

    if reasons:
        return True, ", ".join(reasons)
    return False, ""


def change_language_to_vietnamese(driver, flow_type="0", uid=""):
    """
    Kiểm tra và đổi ngôn ngữ sang Tiếng Việt nếu chưa phải Tiếng Việt.
    Trả về True nếu ngôn ngữ đã là Tiếng Việt hoặc đổi thành công, False nếu thất bại.
    """
    uid_tag = f" [{uid}]" if uid else ""
    # 0. ƯU TIÊN HÀNG ĐẦU: Luôn kiểm tra và xử lý modal cảnh báo / checkpoint Dismiss trước tiên!
    try:
        from actions.m_facebook.login.automated_modal import handle_save_device_flow
        print(f"[Thread-{flow_type}]{uid_tag} 🛡️ [ƯU TIÊN] Kiểm tra và xử lý nút Dismiss / cảnh báo hành vi trước khi đổi ngôn ngữ...")
        handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
        time.sleep(1)
    except Exception as e:
        print(f"[Thread-{flow_type}]{uid_tag} Lỗi kiểm tra Dismiss trước đổi ngôn ngữ: {e}")

    is_vi = False
    detect_reason = ""
    start_check = time.time()

    while time.time() - start_check < 25:
        time.sleep(2)
        # Quét dọn modal nếu bất chợt xuất hiện trong lúc chờ tải
        try:
            from actions.m_facebook.login.automated_modal import handle_save_device_flow
            handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
        except Exception:
            pass

        is_vi, detect_reason = check_is_vietnamese(driver)
        if is_vi:
            break

    if is_vi:
        return True

    driver.get("https://m.facebook.com/language/")
    time.sleep(2)
    try:
        from actions.m_facebook.login.automated_modal import handle_save_device_flow
        handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
    except Exception:
        pass

    try:
        print(f"[Thread-{flow_type}]{uid_tag} Đợi các phần tử xuất hiện tối đa 60s...")
        wait_60 = WebDriverWait(driver, 60)
        elem = wait_60.until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Tiếng Việt')]"))
        )

        try:
            click_target = elem.find_element(By.XPATH, "./ancestor::*[@data-focusable='true'][1]")
        except Exception:
            click_target = elem

        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", click_target)
            time.sleep(1)
            click_target.click()
        except Exception:
            driver.execute_script("arguments[0].click();", click_target)


        # Đợi tối đa 60s xem đã về ngôn ngữ việt chưa
        start_time = time.time()
        while time.time() - start_time < 60:
            time.sleep(2)
            c_vi, c_reason = check_is_vietnamese(driver)
            if c_vi:
                print(f"[Thread-{flow_type}] ✅ Xác nhận: Giao diện đã chuyển về Tiếng Việt ({c_reason})!")
                return True

        print(f"[Thread-{flow_type}] ⚠️ Quá 60s chưa xác nhận được đã chuyển sang Tiếng Việt.")
        return False

    except Exception as e:
        print(f"[Thread-{flow_type}] ❌ Lỗi trong quá trình đổi ngôn ngữ: {e}")
        return False
