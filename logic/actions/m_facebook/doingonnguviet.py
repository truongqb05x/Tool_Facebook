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
    # 0. Đảm bảo modal cảnh báo đã dọn dẹp
    try:
        from actions.m_facebook.login.automated_modal import handle_save_device_flow
        handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
    except Exception:
        pass

    is_vi = False
    detect_reason = ""
    start_check = time.time()

    while time.time() - start_check < 6:
        time.sleep(1.5)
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
        if uid:
            try:
                from actions.utils.change_language_vie import update_account_language
                update_account_language(uid, "vie")
            except Exception:
                pass
        return True

    # Xác định ngôn ngữ ban đầu trước khi chuyển trang đổi ngôn ngữ (us nếu là tiếng Anh, - nếu là tiếng khác)
    initial_lang = "-"
    try:
        cur_lang = (driver.execute_script("return document.documentElement.lang || '';") or "").lower().strip()
        if cur_lang.startswith("en"):
            initial_lang = "us"
        else:
            for c in driver.get_cookies():
                if c.get("name") == "locale" and "en" in str(c.get("value", "")).lower():
                    initial_lang = "us"
                    break
    except Exception:
        pass

    driver.get("https://m.facebook.com/language/")
    time.sleep(2)
    try:
        from actions.m_facebook.login.automated_modal import handle_save_device_flow
        handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
    except Exception:
        pass

    # Kiểm tra ngay nếu bị chuyển hướng về form đăng nhập UID/Password
    try:
        from actions.m_facebook.login.detector import check_has_login_form
        if check_has_login_form(driver):
            print(f"[Thread-{flow_type}]{uid_tag} ❌ Phát hiện form đăng nhập UID/Password khi truy cập URL đổi ngôn ngữ!")
            if uid:
                try:
                    from actions.utils.change_language_vie import update_account_language
                    update_account_language(uid, initial_lang)
                except Exception:
                    pass
            return False
    except Exception:
        pass

    try:
        print(f"[Thread-{flow_type}]{uid_tag} Đợi phần tử Tiếng Việt (tối đa 10s)...")
        wait_10 = WebDriverWait(driver, 10)
        elem = wait_10.until(
            EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Tiếng Việt')]"))
        )

        try:
            click_target = elem.find_element(By.XPATH, "./ancestor::*[@data-focusable='true'][1]")
        except Exception:
            click_target = elem

        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", click_target)
            time.sleep(0.5)
            driver.execute_script("arguments[0].click();", click_target)
        except Exception:
            try:
                click_target.click()
            except Exception:
                pass

        # Đợi tối đa 10s xem đã về ngôn ngữ việt chưa
        start_time = time.time()
        while time.time() - start_time < 10:
            time.sleep(1.5)
            c_vi, c_reason = check_is_vietnamese(driver)
            if c_vi:
                print(f"[Thread-{flow_type}] ✅ Xác nhận: Giao diện đã chuyển về Tiếng Việt ({c_reason})!")
                if uid:
                    try:
                        from actions.utils.change_language_vie import update_account_language
                        update_account_language(uid, "vie")
                    except Exception:
                        pass
                driver.get("https://m.facebook.com/")
                time.sleep(1.5)
                return True

        if uid:
            try:
                from actions.utils.change_language_vie import update_account_language
                update_account_language(uid, initial_lang)
            except Exception:
                pass
        driver.get("https://m.facebook.com/")
        time.sleep(1.5)
        return False

    except Exception as e:
        print(f"[Thread-{flow_type}] ❌ Lỗi trong quá trình đổi ngôn ngữ: {e}")
        if uid:
            try:
                from actions.utils.change_language_vie import update_account_language
                update_account_language(uid, initial_lang)
            except Exception:
                pass
        return False
