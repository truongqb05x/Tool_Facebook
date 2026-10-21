import time
import os
import random
import json
import re
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

from utils.helpers import type_human_like
from utils.funcapcha import (
    is_facebook_security_checkpoint,
    solve_facebook_funcaptcha
)
from .doingonnguviet import change_language_to_vietnamese

try:
    from actions.utils.hotmail.login_hotmail import get_facebook_otp_from_hotmail
except ImportError:
    try:
        from Logic.actions.utils.hotmail.login_hotmail import get_facebook_otp_from_hotmail
    except ImportError:
        get_facebook_otp_from_hotmail = None


def click_bloks_button(driver, element, name="Nút"):
    """
    Thử tất cả các phương pháp bấm đối với phần tử giao diện Facebook Bloks UI (m.facebook.com):
    1. CDP Native Mouse Events (Chrome DevTools Protocol - mô phỏng chuột phần cứng, isTrusted = True).
    2. CDP Native Touch Events (TouchStart, TouchEnd tại tọa độ tâm).
    3. Selenium ActionChains (move_to_element -> click_and_hold -> release).
    4. Phím Accessibility Enter & Space (hỗ trợ role='button' tabindex='0').
    5. JavaScript PointerEvent + MouseEvent + TouchEvent kích hoạt đầy đủ lifecycle trên cả:
       - Phần tử chỉ định (element)
       - Phần tử cha có 'cursor: pointer' / 'pointer-events: auto'
       - Phần tử con text/span
    6. Native .click() & driver.execute_script("arguments[0].click();").
    """
    if not element:
        return False

    success = False

    # 0. Cuộn phần tử vào chính giữa viewport
    try:
        driver.execute_script("arguments[0].scrollIntoView({behavior: 'instant', block: 'center', inline: 'center'});", element)
        time.sleep(0.1)
    except Exception:
        pass

    # Lấy tọa độ và kích thước
    rect = None
    try:
        rect = driver.execute_script("""
            var r = arguments[0].getBoundingClientRect();
            return {
                x: Math.round(r.left + r.width / 2),
                y: Math.round(r.top + r.height / 2),
                w: Math.round(r.width),
                h: Math.round(r.height)
            };
        """, element)
    except Exception:
        pass

    # 1. CDP Native Mouse Click (isTrusted = True, cấp phần cứng trình duyệt)
    if rect and rect.get('w', 0) > 0 and rect.get('h', 0) > 0:
        cx, cy = rect['x'], rect['y']
        try:
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": cx, "y": cy})
            time.sleep(0.03)
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {
                "type": "mousePressed", "x": cx, "y": cy, "button": "left", "clickCount": 1
            })
            time.sleep(0.06)
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {
                "type": "mouseReleased", "x": cx, "y": cy, "button": "left", "clickCount": 1
            })
            success = True
        except Exception:
            pass

        # 2. CDP Native Touch Click (cho giao diện mobile m.facebook.com)
        try:
            driver.execute_cdp_cmd("Input.dispatchTouchEvent", {
                "type": "touchStart",
                "touchPoints": [{"x": cx, "y": cy}]
            })
            time.sleep(0.05)
            driver.execute_cdp_cmd("Input.dispatchTouchEvent", {
                "type": "touchEnd",
                "touchPoints": []
            })
            success = True
        except Exception:
            pass

    # 3. Selenium ActionChains
    try:
        actions = ActionChains(driver)
        actions.move_to_element(element).pause(0.05).click().perform()
        success = True
    except Exception:
        pass

    # 4. Phím Accessibility ENTER và SPACE (Bloks role="button" tabindex="0")
    try:
        driver.execute_script("arguments[0].focus();", element)
        element.send_keys(Keys.ENTER)
        success = True
    except Exception:
        try:
            element.send_keys(Keys.SPACE)
            success = True
        except Exception:
            pass

    # 5. JavaScript Toàn diện: Kích hoạt chuỗi sự kiện Pointer/Mouse/Touch trên element, cha cursor:pointer, và con span
    try:
        js_trigger = """
        var el = arguments[0];
        if (!el) return false;

        var targets = [el];
        try {
            var parent = el.closest ? el.closest('[style*="cursor: pointer"], [style*="cursor:pointer"], [data-bloks-visibility-state]') : null;
            if (parent && targets.indexOf(parent) === -1) targets.push(parent);
            var span = el.querySelector ? el.querySelector('span') : null;
            if (span && targets.indexOf(span) === -1) targets.push(span);
        } catch(e) {}

        var r = el.getBoundingClientRect();
        var cx = r.left + r.width / 2;
        var cy = r.top + r.height / 2;

        targets.forEach(function(target) {
            try {
                // Pointer events
                if (window.PointerEvent) {
                    target.dispatchEvent(new PointerEvent('pointerdown', {
                        bubbles: true, cancelable: true, composed: true, view: window,
                        clientX: cx, clientY: cy, button: 0, buttons: 1, isPrimary: true
                    }));
                    target.dispatchEvent(new PointerEvent('pointerup', {
                        bubbles: true, cancelable: true, composed: true, view: window,
                        clientX: cx, clientY: cy, button: 0, buttons: 0, isPrimary: true
                    }));
                }
                // Mouse events
                ['mousedown', 'mouseup', 'click'].forEach(function(type) {
                    target.dispatchEvent(new MouseEvent(type, {
                        bubbles: true, cancelable: true, composed: true, view: window,
                        clientX: cx, clientY: cy, button: 0, buttons: (type === 'mousedown' ? 1 : 0)
                    }));
                });
                // Touch events
                if (window.TouchEvent && window.Touch) {
                    var t = new Touch({ identifier: Date.now(), target: target, clientX: cx, clientY: cy });
                    target.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, cancelable: true, touches: [t] }));
                    target.dispatchEvent(new TouchEvent('touchend', { bubbles: true, cancelable: true, touches: [] }));
                }
                // Native click
                target.click();
            } catch(err) {}
        });
        return true;
        """
        driver.execute_script(js_trigger, element)
        success = True
    except Exception:
        pass

    # 6. Fallback native element.click()
    try:
        element.click()
        success = True
    except Exception:
        pass

    return success


def find_email_otp_modal_elements(driver):
    """
    Phát hiện và trích xuất các phần tử của màn hình Checkpoint yêu cầu mã OTP gửi về Email.
    Hỗ trợ chuẩn xác 100% đa ngôn ngữ (Tiếng Việt, Tiếng Anh, Tiếng Tây Ban Nha, Tiếng Nga, v.v.):
    1. Ô nhập mã: input[inputmode='numeric'] (thuộc tính kỹ thuật HTML chuẩn cho mã OTP số).
    2. Link gửi lại mã: Thẻ role='link' hoặc có label/text chứa 'code'/'mã'.
    3. Nút Tiếp tục (Continue): Thẻ role='button' có style xanh hoặc aria-label Tiếp tục/Continue.
    4. Email đích: Regex trích xuất địa chỉ email dạng mask (ví dụ: j**********3@hotmail.com).
    """
    try:
        driver.switch_to.default_content()

        # 1. Quét tìm ô nhập mã numeric
        input_els = driver.find_elements(By.CSS_SELECTOR, "input[inputmode='numeric']")
        if not input_els:
            input_els = driver.find_elements(
                By.XPATH,
                "//input[@type='text' or @type='number' or not(@type)][contains(translate(@aria-label, 'CODE', 'code'), 'code') or contains(@aria-label, 'mã') or contains(@placeholder, 'code') or contains(@placeholder, 'mã')]"
            )

        target_input = None
        for inp in input_els:
            try:
                if inp.is_displayed():
                    target_input = inp
                    break
            except Exception:
                pass

        if not target_input:
            return None

        # 2. Quét nội dung trang để tìm email bị ẩn (masked email)
        page_text = ""
        try:
            body = driver.find_element(By.TAG_NAME, "body")
            page_text = body.text or ""
        except Exception:
            pass

        masked_email = None
        email_match = re.search(r'([a-zA-Z0-9_\*\.\-]{2,}@[a-zA-Z0-9_\*\.\-]+\.[a-zA-Z]{2,})', page_text)
        if email_match:
            masked_email = email_match.group(1)

        # 3. Tìm link hoặc nút bấm 'Get a new code' (Lấy mã mới)
        resend_el = None
        resend_selectors = [
            "[role='link'][label='Get a new code']",
            "[role='link'][aria-label='Get a new code']",
            "span[label='Get a new code']",
            "//span[@role='link' or @label][contains(translate(@label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'code') or contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'code') or contains(., 'mã mới') or contains(., 'gửi lại')]",
            "//div[@role='link' or @role='button'][contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'new code') or contains(., 'mã mới')]",
            "[role='link']"
        ]
        for sel in resend_selectors:
            try:
                if sel.startswith("//"):
                    found = driver.find_elements(By.XPATH, sel)
                else:
                    found = driver.find_elements(By.CSS_SELECTOR, sel)
                for el in found:
                    if el.is_displayed():
                        resend_el = el
                        break
                if resend_el:
                    break
            except Exception:
                pass

        # 4. Tìm nút 'Continue' (Tiếp tục)
        continue_el = None
        continue_selectors = [
            "//div[@role='button'][@aria-label='Continue' or @aria-label='Tiếp tục' or contains(translate(@aria-label, 'CONTINUE', 'continue'), 'continue') or contains(translate(., 'CONTINUE', 'continue'), 'continue') or contains(., 'Tiếp tục')]",
            "//button[@type='submit' or contains(translate(., 'CONTINUE', 'continue'), 'continue') or contains(., 'Tiếp tục')]",
            "div[role='button'][aria-label='Continue']",
            "div[role='button'][aria-label='Tiếp tục']"
        ]
        for sel in continue_selectors:
            try:
                if sel.startswith("//"):
                    found = driver.find_elements(By.XPATH, sel)
                else:
                    found = driver.find_elements(By.CSS_SELECTOR, sel)
                for el in found:
                    if el.is_displayed():
                        continue_el = el
                        break
                if continue_el:
                    break
            except Exception:
                pass

        # Fallback tìm div[role='button'] có màu xanh
        if not continue_el:
            try:
                btns = driver.find_elements(By.CSS_SELECTOR, "div[role='button']")
                for b in btns:
                    html_b = b.get_attribute("outerHTML") or ""
                    if "rgb(0, 100, 224)" in html_b and b.is_displayed():
                        continue_el = b
                        break
            except Exception:
                pass

        return {
            "input_el": target_input,
            "resend_el": resend_el,
            "continue_el": continue_el,
            "masked_email": masked_email
        }
    except Exception:
        return None


def handle_email_otp_flow(driver, email, email_password, flow_type="0") -> bool:
    """
    Quy trình xử lý hoàn chỉnh màn hình yêu cầu mã OTP gửi về Email:
    1. Nhận diện modal và thông tin email đích.
    2. Gọi get_facebook_otp_from_hotmail để mở tab mới đăng nhập Hotmail lấy mã.
    3. Nếu quá 10 lần kiểm tra không có mã:
       - Bấm nút 'Get a new code' (Lấy mã mới) trên Facebook.
       - Chờ gửi mã mới và quét Hotmail lần 2 (tối đa 10 lần tiếp theo).
    4. Nếu vẫn không có mã: Trả về False (báo lỗi).
    5. Nếu có mã: Nhập mã vào ô và bấm 'Continue'.
    """
    email_modal = find_email_otp_modal_elements(driver)
    if not email_modal:
        return False

    masked = email_modal.get("masked_email") or "Hotmail/Outlook"
    print(f"[Thread-{flow_type}] 📧 PHÁT HIỆN CHECKPOINT YÊU CẦU MÃ XÁC MINH EMAIL ({masked})!")

    if not email or not email_password:
        print(f"[Thread-{flow_type}] ❌ Không tìm thấy thông tin Email/Mật khẩu Hotmail trong dữ liệu tài khoản để đăng nhập lấy mã!")
        return False

    if not get_facebook_otp_from_hotmail:
        print(f"[Thread-{flow_type}] ❌ Chưa nạp được hàm get_facebook_otp_from_hotmail từ module hotmail!")
        return False

    # LẦN 1: Mở tab mới đăng nhập Hotmail và quét tối đa 10 lần
    print(f"[Thread-{flow_type}] 🚀 Mở tab mới đăng nhập Hotmail ({email}) để lấy mã OTP lần 1...")
    otp = get_facebook_otp_from_hotmail(
        driver,
        email=email,
        password=email_password,
        flow_type=flow_type,
        max_attempts=10,
        retry_delay=5
    )

    # Nếu sau 10 lần không có mã -> bấm Get a new code và kiểm tra tiếp lần 2
    if not otp:
        print(f"[Thread-{flow_type}] ⚠️ Quá 10 lần không nhận được mã OTP từ Hotmail. Đang bấm 'Get a new code' để yêu cầu mã mới...")
        time.sleep(1)

        # Lấy lại element resend phòng trường hợp DOM thay đổi
        email_modal = find_email_otp_modal_elements(driver)
        resend_btn = email_modal.get("resend_el") if email_modal else None

        if resend_btn:
            click_bloks_button(driver, resend_btn, name="Get a new code")
            print(f"[Thread-{flow_type}] 👉 Đã bấm 'Get a new code' thành công! Chờ 5s Facebook gửi mã mới...")
            time.sleep(5)
        else:
            print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy nút 'Get a new code', tiếp tục thử kiểm tra lại hòm thư...")

        # LẦN 2: Quét Hotmail tiếp 10 lần tìm mã mới
        print(f"[Thread-{flow_type}] 🔄 Kiểm tra hòm thư Hotmail lần 2 để tìm mã mới...")
        otp = get_facebook_otp_from_hotmail(
            driver,
            email=email,
            password=email_password,
            flow_type=flow_type,
            max_attempts=10,
            retry_delay=5
        )

    # Kiểm tra kết quả cuối cùng
    if not otp:
        print(f"[Thread-{flow_type}] ❌ LỖI: Đã quá 10 lần không có mã, bấm lấy mã mới nhưng vẫn không nhận được mã OTP từ Hotmail!")
        return False

    print(f"[Thread-{flow_type}] 🎉 Đã lấy được mã OTP Facebook: {otp}. Đang điền vào giao diện Facebook...")
    time.sleep(1)

    # Lấy lại ô nhập input
    email_modal = find_email_otp_modal_elements(driver)
    if not email_modal or not email_modal.get("input_el"):
        print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy ô nhập OTP trên Facebook!")
        return False

    input_el = email_modal["input_el"]
    try:
        input_el.clear()
    except Exception:
        pass
    time.sleep(0.5)
    type_human_like(driver, otp, element=input_el)
    time.sleep(1)

    # Bấm Continue bằng click_bloks_button (đa phương pháp CDP, ActionChains, Keyboard, JS)
    continue_btn = None
    continue_selectors = [
        "//div[@role='button'][@aria-label='Continue' or @aria-label='Tiếp tục' or contains(translate(@aria-label, 'CONTINUE', 'continue'), 'continue') or contains(translate(., 'CONTINUE', 'continue'), 'continue') or contains(., 'Tiếp tục')]",
        "//button[@type='submit' or contains(translate(., 'CONTINUE', 'continue'), 'continue') or contains(., 'Tiếp tục')]",
        "div[role='button'][aria-label='Continue']",
        "div[role='button'][aria-label='Tiếp tục']",
        "//span[contains(text(), 'Continue') or contains(text(), 'Tiếp tục')]"
    ]
    for sel in continue_selectors:
        try:
            if sel.startswith("//"):
                found = driver.find_elements(By.XPATH, sel)
            else:
                found = driver.find_elements(By.CSS_SELECTOR, sel)
            for b in found:
                if b.is_displayed():
                    if b.tag_name.lower() == "span":
                        try:
                            parent_b = b.find_element(By.XPATH, "./ancestor::div[@role='button']")
                            if parent_b and parent_b.is_displayed():
                                continue_btn = parent_b
                                break
                        except Exception:
                            pass
                    continue_btn = b
                    break
            if continue_btn:
                break
        except Exception:
            pass

    if not continue_btn:
        try:
            btns = driver.find_elements(By.CSS_SELECTOR, "div[role='button']")
            for b in btns:
                html_b = b.get_attribute("outerHTML") or ""
                if "rgb(0, 100, 224)" in html_b and b.is_displayed():
                    continue_btn = b
                    break
        except Exception:
            pass

    if continue_btn:
        print(f"[Thread-{flow_type}] 👉 Đang nhấn nút 'Continue' bằng click_bloks_button (CDP + ActionChains + Keyboard + JS)...")
        click_bloks_button(driver, continue_btn, name="Continue Button")
    else:
        print(f"[Thread-{flow_type}] 👉 Không tìm thấy nút Continue, gửi phím Enter trên ô nhập OTP...")
        try:
            input_el.send_keys(Keys.ENTER)
        except Exception:
            pass

    time.sleep(5)
    return True


def find_check_other_device_modal(driver):
    """
    Phát hiện màn hình xác minh 'Check your other device' (Phê duyệt từ thiết bị khác / Notification on another device).
    Đặc điểm:
    - Tiêu đề/chữ: 'Check your other device', 'Waiting for approval', 'Approve from the other device to continue',
      'Kiểm tra thiết bị khác', 'Chờ phê duyệt', v.v.
    - Có nút bấm 'Try another way' (Thử cách khác).
    Trả về phần tử nút 'Try another way' nếu phát hiện, ngược lại None.
    """
    try:
        driver.switch_to.default_content()

        # 1. Tìm nút Try another way trước
        try_selectors = [
            "//div[@role='button'][@aria-label='Try another way' or @aria-label='Thử cách khác' or contains(translate(@aria-label, 'TRY ANOTHER WAY', 'try another way'), 'try another') or contains(., 'Try another way') or contains(., 'Thử cách khác')]",
            "//button[contains(translate(., 'TRY ANOTHER WAY', 'try another way'), 'try another') or contains(., 'Thử cách khác')]",
            "//span[contains(text(), 'Try another way') or contains(text(), 'Thử cách khác')]",
            "//div[contains(@style, 'cursor: pointer') and (.//span[contains(text(), 'Try another way') or contains(text(), 'Thử cách khác')])]",
            "div[role='button'][aria-label='Try another way']",
            "div[role='button'][aria-label='Thử cách khác']",
            "div[role='button'][aria-label*='Try another']"
        ]

        btn_try = None
        for sel in try_selectors:
            try:
                if sel.startswith("//"):
                    found = driver.find_elements(By.XPATH, sel)
                else:
                    found = driver.find_elements(By.CSS_SELECTOR, sel)
                for b in found:
                    if b.is_displayed():
                        if b.tag_name.lower() == "span":
                            try:
                                btn_parent = b.find_element(By.XPATH, "./ancestor::div[@role='button']")
                                if btn_parent and btn_parent.is_displayed():
                                    btn_try = btn_parent
                                    break
                            except Exception:
                                pass
                        btn_try = b
                        break
                if btn_try:
                    break
            except Exception:
                pass

        if not btn_try:
            return None

        # 2. Kiểm tra xem ngữ cảnh có phải màn hình Other Device không
        page_text = ""
        try:
            body = driver.find_element(By.TAG_NAME, "body")
            page_text = (body.text or "").lower()
        except Exception:
            pass

        keywords = [
            "other device", "waiting for approval", "approve from the other device",
            "thiết bị khác", "chờ phê duyệt", "phê duyệt từ thiết bị khác",
            "otro dispositivo", "esperando aprobación",
            "другое устройство", "ожидание одобрения"
        ]

        for kw in keywords:
            if kw in page_text:
                return btn_try

        # Nếu có nút 'Try another way' và không phải màn hình chọn phương thức hay OTP
        if not driver.find_elements(By.CSS_SELECTOR, "input[inputmode='numeric']") and not driver.find_elements(By.CSS_SELECTOR, "div[role='radio']"):
            return btn_try

    except Exception:
        pass
    return None


def find_choose_confirm_way_modal(driver):
    """
    Phát hiện màn hình 'Choose a way to confirm that it's you' (Chọn phương thức xác minh danh tính).
    Đặc điểm:
    - Danh sách các tùy chọn dạng role='radio'.
    - Một trong các radio là Email: có text/aria-label chứa 'Email' hoặc địa chỉ email mask (vd: j*************s@outlook.com).
    - Có nút bấm Tiếp tục (Continue / Tiếp tục).
    Trả về dict: {"email_radio": el, "continue_btn": el} hoặc None.
    """
    try:
        driver.switch_to.default_content()

        radios = driver.find_elements(By.CSS_SELECTOR, "div[role='radio'], [role='radio']")
        if not radios:
            return None

        email_radio = None
        for r in radios:
            try:
                aria_lbl = (r.get_attribute("aria-label") or "").lower()
                r_text = (r.text or "").lower()
                combined = f"{aria_lbl} {r_text}"
                if "email" in combined or re.search(r'[\w\*\.\-]+@[\w\.\-]+', combined):
                    email_radio = r
                    break
            except Exception:
                pass

        if not email_radio:
            return None

        # Tìm nút Continue
        continue_btn = None
        cont_selectors = [
            "//div[@role='button'][@aria-label='Continue' or @aria-label='Tiếp tục' or contains(translate(@aria-label, 'CONTINUE', 'continue'), 'continue') or contains(., 'Continue') or contains(., 'Tiếp tục')]",
            "//button[@type='submit' or contains(translate(., 'CONTINUE', 'continue'), 'continue') or contains(., 'Tiếp tục')]",
            "div[role='button'][aria-label='Continue']",
            "div[role='button'][aria-label='Tiếp tục']"
        ]
        for sel in cont_selectors:
            try:
                if sel.startswith("//"):
                    found = driver.find_elements(By.XPATH, sel)
                else:
                    found = driver.find_elements(By.CSS_SELECTOR, sel)
                for b in found:
                    if b.is_displayed():
                        continue_btn = b
                        break
                if continue_btn:
                    break
            except Exception:
                pass

        if not continue_btn:
            try:
                btns = driver.find_elements(By.CSS_SELECTOR, "div[role='button']")
                for b in btns:
                    html_b = b.get_attribute("outerHTML") or ""
                    if "rgb(0, 100, 224)" in html_b and b.is_displayed():
                        continue_btn = b
                        break
            except Exception:
                pass

        return {
            "email_radio": email_radio,
            "continue_btn": continue_btn
        }
    except Exception:
        pass
    return None


def handle_check_other_device_flow(driver, email=None, email_password=None, flow_type="0", max_retries=2) -> bool:
    """
    Quy trình xử lý màn hình 'Check your other device':
    1. Nhấn 'Try another way' (áp dụng nhiều phương pháp: CDP mouse, CDP touch, ActionChains, Keyboard, Full JS events).
       Thử lại tối đa max_retries lần nếu chưa chuyển màn hình.
    2. Chờ màn hình 'Choose a way to confirm that it's you'.
    3. Chọn radio 'Email' và nhấn 'Continue'.
    4. Đợi màn hình OTP xuất hiện -> Tự động kích hoạt handle_email_otp_flow.
    """
    for attempt in range(1, max_retries + 1):
        btn_try = find_check_other_device_modal(driver)
        if not btn_try:
            # Có thể đã chuyển sang màn hình chọn cách xác minh hoặc OTP
            if find_choose_confirm_way_modal(driver) or find_email_otp_modal_elements(driver):
                break
            time.sleep(1)
            btn_try = find_check_other_device_modal(driver)
            if not btn_try:
                break

        print(f"[Thread-{flow_type}] 📱 Phát hiện màn hình 'Check your other device' (Yêu cầu phê duyệt từ thiết bị khác)!")
        print(f"[Thread-{flow_type}] 👉 Đang nhấn nút 'Try another way' bằng nhiều phương pháp (CDP + ActionChains + Keyboard + JS, lần thử {attempt}/{max_retries})...")
        
        click_bloks_button(driver, btn_try, name="Try another way")

        # Đợi và kiểm tra chuyển trạng thái
        choose_modal = None
        for _ in range(7):
            time.sleep(1)
            choose_modal = find_choose_confirm_way_modal(driver)
            if choose_modal:
                break
            if find_email_otp_modal_elements(driver):
                break

        if choose_modal:
            print(f"[Thread-{flow_type}] 📋 Đã mở danh sách phương thức xác minh ('Choose a way to confirm')!")
            email_radio = choose_modal.get("email_radio")
            if email_radio:
                print(f"[Thread-{flow_type}] 👉 Đang chọn tùy chọn: Email...")
                click_bloks_button(driver, email_radio, name="Email Radio")
                time.sleep(1.5)

            # Lấy lại nút Continue phòng DOM update
            choose_modal = find_choose_confirm_way_modal(driver)
            continue_btn = choose_modal.get("continue_btn") if choose_modal else None
            if continue_btn:
                print(f"[Thread-{flow_type}] 👉 Đang nhấn nút 'Continue'...")
                click_bloks_button(driver, continue_btn, name="Continue Button")
            else:
                print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy nút Continue sau khi chọn Email!")

            time.sleep(4)

            # Chờ màn hình nhập mã OTP email ('Check your email')
            for _ in range(8):
                if find_email_otp_modal_elements(driver):
                    print(f"[Thread-{flow_type}] ✅ Đã chuyển tiếp thành công sang form nhập OTP Email!")
                    if email and email_password:
                        return handle_email_otp_flow(driver, email, email_password, flow_type=flow_type)
                    return True
                time.sleep(1)

            return True

        if find_email_otp_modal_elements(driver):
            print(f"[Thread-{flow_type}] ✅ Đã chuyển tiếp trực tiếp sang form nhập OTP Email!")
            if email and email_password:
                return handle_email_otp_flow(driver, email, email_password, flow_type=flow_type)
            return True

        # Nếu vẫn còn ở modal Try another way, vòng lặp sẽ tiếp tục thử lần 2
        print(f"[Thread-{flow_type}] ⏳ Chưa chuyển màn hình, kiểm tra lại...")

    print(f"[Thread-{flow_type}] ⚠️ Đã thử {max_retries} lần nhấn 'Try another way' nhưng không chuyển tiếp được sang phương thức Email.")
    return False


def check_is_wrong_credentials_modal(driver):
    """
    Kiểm tra modal báo sai thông tin đăng nhập / bị chặn đăng nhập đa ngôn ngữ.
    Ví dụ:
    - Tiếng Nga: Неверные данные / Неверное имя пользователя или пароль / ОК
    - Tiếng Anh: Wrong credentials / Invalid username or password / OK
    - Tiếng Việt: Thông tin không chính xác / Tên người dùng hoặc mật khẩu không hợp lệ / OK
    - Tiếng Tây Ban Nha / Bồ Đào Nha: Credenciales incorrectas / Nombre de usuario o contraseña incorrectos
    - Tiếng Pháp: Identifiants non valides / Nom d'utilisateur ou mot de passe incorrect
    - Tiếng Đức: Falsche Anmeldedaten / Ungültiger Benutzername oder Passwort
    """
    try:
        err_keywords = [
            "неверные данные", "неверное имя пользователя", "неверный пароль",
            "wrong credentials", "invalid username or password", "incorrect username or password", "wrong username or password",
            "thông tin đăng nhập không chính xác", "tên người dùng hoặc mật khẩu không đúng", "sai tên đăng nhập hoặc mật khẩu",
            "credenciales incorrectas", "nombre de usuario o contraseña incorrectos",
            "credenciais incorretas", "nome de usuário ou senha incorretos",
            "identifiants non valides", "nom d'utilisateur ou mot de passe incorrect",
            "falsche anmeldedaten", "ungültiger benutzername oder passwort",
            "credenziali errate", "nome utente o password errati",
            "kredensial salah", "nama pengguna atau kata sandi salah",
            "ข้อมูลประจำตัวไม่ถูกต้อง", "凭据错误", "帳號或密碼錯誤", "用户名或密码不正确",
            "بيانات اعتماد خاطئة"
        ]

        exclude_keywords = [
            "connexion impossible", "une erreur inattendue", "unexpected error", "connection error",
            "lỗi kết nối", "lỗi không mong đợi", "error inesperado", "fehler beim verbinden",
            "errore di connessione", "ошибка соединения", "network error", "try again later",
            "thử lại sau", "réessayez", "reconnecter", "s'est produite", "please try again",
            "something went wrong", "đã xảy ra lỗi"
        ]

        containers = driver.find_elements(
            By.XPATH,
            "//*[contains(@class, 'wbloks_74')] | //*[@role='dialog'][.//*[@role='heading']]"
        )
        for c in containers:
            try:
                if not c.is_displayed():
                    continue
                text = c.text.strip()
                aria = c.get_attribute("aria-label") or ""
                combined = f"{aria} {text}".strip().lower()

                if any(excl in combined for excl in exclude_keywords):
                    continue

                if any(k in combined for k in err_keywords):
                    return c.text.replace("\n", " | ")
            except Exception:
                pass

        ps = driver.page_source
        for phrase in ["Неверные данные", "Wrong credentials", "Identifiants non valides", "Credenciales incorrectas", "Falsche Anmeldedaten"]:
            if phrase in ps:
                return phrase

    except Exception:
        pass
def find_suspect_automated_behavior_modal(driver):
    """
    Kiểm tra và tìm nút Dismiss trên modal cảnh báo hành vi tự động:
    'We suspect automated behavior on your account'
    Hỗ trợ chuẩn xác 100% mọi ngôn ngữ (Tiếng Anh, Tiếng Việt, Tây Ban Nha, Bồ Đào Nha, Pháp, Nga, Đức, v.v.):
    - Tìm theo class HTML đặc trưng của Facebook:
      div._857a button, //div[contains(@class, '_857a')]//button
      hoặc button thuộc container chứa class _856_ / _8579 / _55wo
    - Tìm theo attribute value hoặc text: 'Dismiss', 'Bỏ qua', 'Descartar', 'Ignorar', 'Закрыть',...
    - Nhận diện text cảnh báo hành vi tự động đa ngôn ngữ.
    Trả về WebElement của nút Dismiss nếu tìm thấy, ngược lại None.
    """
    try:
        driver.switch_to.default_content()

        # 1. Danh sách selector nút Dismiss tối ưu độc lập ngôn ngữ (qua class _857a đặc trưng)
        # và kết hợp đa ngôn ngữ
        dismiss_selectors = [
            # Selector cấu trúc class Facebook m-basic/touch (độc lập 100% ngôn ngữ)
            "div._857a button",
            "._857a button",
            "//div[contains(@class, '_857a')]//button",
            "//div[contains(@class, '_856_') or contains(@class, '_8579')]/ancestor::div[contains(@class, '_55wo') or contains(@class, '_56bf')]//button",
            "//div[contains(@class, '_857a')]//*[@role='button']",

            # Selector theo text / value đa ngôn ngữ
            "//button[@value='Dismiss' or contains(translate(@value, 'DISMISS', 'dismiss'), 'dismiss')]",
            "//button[contains(translate(., 'DISMISS', 'dismiss'), 'dismiss')]",
            "//button[@value='Bỏ qua' or contains(., 'Bỏ qua') or contains(., 'Đóng')]",
            "//button[contains(translate(., 'DESCARTAR', 'descartar'), 'descartar') or contains(., 'Dispensar') or contains(., 'Ignorer') or contains(., 'Закрыть') or contains(., 'Пропустить') or contains(., 'Verwerfen') or contains(., 'Abaikan') or contains(., '忽略') or contains(., '閉じる') or contains(., '닫기')]",
            "//button[contains(@class, '_54k8') and (@type='submit') and (contains(., 'Dismiss') or contains(., 'Bỏ qua') or contains(@value, 'Dismiss'))]"
        ]

        for sel in dismiss_selectors:
            try:
                if sel.startswith("//"):
                    found = driver.find_elements(By.XPATH, sel)
                else:
                    found = driver.find_elements(By.CSS_SELECTOR, sel)
                for btn in found:
                    if btn.is_displayed():
                        return btn
            except Exception:
                pass

        # 2. Quét nội dung trang kiểm tra từ khóa cảnh báo hành vi tự động đa ngôn ngữ
        page_text = ""
        try:
            body = driver.find_element(By.TAG_NAME, "body")
            page_text = (body.text or "").lower()
        except Exception:
            pass

        automated_keywords = [
            "automated behavior", "suspect automated behavior",
            "hành vi tự động", "nghi ngờ hành vi tự động",
            "comportamiento automatizado", "actividad automatizada",
            "comportamento automatizado", "atividade automatizada",
            "comportement automatisé",
            "автоматизированные действия", "подозрение на автоматизированные",
            "automatisiertes verhalten",
            "perilaku otomatis",
            "سلوك آلي",
            "自动行为", "自动化行为",
            "自動化された動作", "自動アクティビティ",
            "자동화된 동작"
        ]

        if any(kw in page_text for kw in automated_keywords):
            cand_btns = driver.find_elements(
                By.XPATH,
                "//div[contains(@class, '_55wo') or contains(@class, '_56bf')]//button[@type='submit' or @data-sigil='touchable' or contains(@class, '_54k8')]"
            )
            for b in cand_btns:
                if b.is_displayed():
                    return b

    except Exception:
        pass
    return None


def handle_save_device_flow(driver, uid="", flow_type="0") -> bool:
    """
    Xử lý khi URL chuyển đến https://m.facebook.com/login/save-device/ hoặc xuất hiện modal
    cảnh báo hành vi tự động ('We suspect automated behavior on your account'):
    1. Kiểm tra URL hoặc sự tồn tại của modal cảnh báo.
    2. Bấm nút Dismiss đa ngôn ngữ nếu có cảnh báo.
    3. Xử lý màn hình lưu thông tin đăng nhập / thiết bị (OK / Lúc khác / Not now).
    4. Tự động chuyển tiếp vào trang chủ https://m.facebook.com/ khi đã có cookie xác thực.
    """
    try:
        curr_url = (driver.current_url or "").lower()
        is_save_device = "save-device" in curr_url or "save_device" in curr_url

        # 1. Kiểm tra modal cảnh báo hành vi tự động
        dismiss_btn = find_suspect_automated_behavior_modal(driver)
        if dismiss_btn:
            print(f"[Thread-{flow_type}] [{uid}] ⚠️ Phát hiện modal cảnh báo hành vi tự động ('We suspect automated behavior on your account')!")
            print(f"[Thread-{flow_type}] [{uid}] 👉 Đang nhấn nút Dismiss (Bỏ qua cảnh báo)...")
            click_bloks_button(driver, dismiss_btn, name="Dismiss Automated Behavior")
            time.sleep(2.5)

            # Thử lại nếu modal vẫn còn chưa đóng
            recheck_btn = find_suspect_automated_behavior_modal(driver)
            if recheck_btn:
                try:
                    driver.execute_script("arguments[0].click();", recheck_btn)
                    time.sleep(1.5)
                except Exception:
                    pass

            curr_url = (driver.current_url or "").lower()
            is_save_device = "save-device" in curr_url or "save_device" in curr_url

        # 2. Nếu đang ở trang save-device
        if is_save_device:
            print(f"[Thread-{flow_type}] [{uid}] 📱 Đang ở màn hình /login/save-device/...")
            time.sleep(1)

            # Tìm nút OK hoặc Lúc khác / Not Now trên save-device
            save_device_selectors = [
                "//button[@value='OK' or @name='ok' or contains(translate(., 'OK', 'ok'), 'ok') or contains(., 'Lưu')]",
                "//input[@type='submit' and (@value='OK' or contains(@value, 'OK') or contains(@value, 'Lưu'))]",
                "//button[@type='submit' and not(contains(@value, 'Cancel')) and not(contains(@value, 'Dismiss'))]",
                "//a[contains(@href, 'save-device') or contains(translate(., 'NOT NOW', 'not now'), 'not now') or contains(., 'Lúc khác') or contains(., 'Để sau')]",
                "//button[contains(translate(., 'NOT NOW', 'not now'), 'not now') or contains(., 'Lúc khác')]"
            ]

            for sel in save_device_selectors:
                try:
                    btns = driver.find_elements(By.XPATH, sel)
                    clicked = False
                    for b in btns:
                        if b.is_displayed():
                            click_bloks_button(driver, b, name="Save Device Action")
                            clicked = True
                            time.sleep(2)
                            break
                    if clicked:
                        break
                except Exception:
                    pass

            # 3. Nếu cookie c_user đã xuất hiện mà vẫn còn ở URL save-device -> navigate thẳng vào trang chủ
            try:
                cookies = driver.get_cookies()
                has_c_user = any(c.get("name") == "c_user" for c in cookies)
                if has_c_user and ("save-device" in (driver.current_url or "").lower()):
                    print(f"[Thread-{flow_type}] [{uid}] 👉 Đã có cookie c_user, điều hướng vào trang chủ https://m.facebook.com/...")
                    driver.get("https://m.facebook.com/")
                    time.sleep(2)
            except Exception:
                pass

            return True

        if dismiss_btn:
            return True

    except Exception as e:
        print(f"[Thread-{flow_type}] [{uid}] Lỗi xử lý save-device/automated behavior modal: {e}")

    return False


def check_is_logged_in(driver, uid):
    """
    Kiểm tra tài khoản đã thực sự vào được trang chủ / feed của Facebook hay chưa.
    Không chỉ dựa vào cookie trong trình duyệt mà kiểm tra URL và phần tử UI thực tế.
    """
    try:
        curr_url = (driver.current_url or "").lower()

        # 1. Nếu URL còn ở login, checkpoint, recover... -> Chắc chắn chưa vào trang chủ
        blocked_keywords = ["/login", "checkpoint", "recover", "login_attempt", "two_step_verification", "auth_error"]
        if any(b in curr_url for b in blocked_keywords):
            return False

        # 2. Nếu có form login trên trang -> Chưa đăng nhập
        login_els = (
            driver.find_elements(By.ID, "m_login_email") 
            or driver.find_elements(By.NAME, "email")
            or driver.find_elements(By.ID, "m_login_password")
            or driver.find_elements(By.XPATH, "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập']")
        )
        if login_els:
            return False

        # 3. Kiểm tra các phần tử đặc trưng khi đã đăng nhập
        logged_in_selectors = [
            "//a[contains(@href, '/me') or contains(@href, 'profile.php')]",
            "//*[@aria-label='Menu' or @aria-label='Trang chủ' or @aria-label='Home' or @aria-label='Thông báo']",
            "//*[@data-sigil='m-feed-root' or @data-sigil='m-timeline-feed']",
            "//input[@placeholder='Tìm kiếm' or contains(@placeholder, 'Search')]",
        ]
        for sel in logged_in_selectors:
            if driver.find_elements(By.XPATH, sel):
                return True

        # 4. Kiểm tra cookie c_user trong trình duyệt
        cookies = driver.get_cookies()
        for c in cookies:
            if c.get("name") == "c_user":
                val = str(c.get("value", "")).strip()
                if val and (str(uid) in val or val.isdigit()):
                    return True

        # 5. Kiểm tra page_source
        ps = driver.page_source
        if f'"userID":"{uid}"' in ps or f'"ACCOUNT_ID":"{uid}"' in ps or (uid and f'c_user={uid}' in ps):
            return True

        if "facebook.com" in curr_url and any(k in ps for k in ["logout", "Đăng xuất", "Log Out", "feed", "stories"]):
            return True

    except Exception:
        pass
    return False


def ensure_m_facebook_logged_in(driver, uid, password="", cookie_str="", fa2_secret="", email="", email_password="", account_line="", flow_type="0"):
    """
    Tích hợp quy trình đăng nhập toàn diện trên m.facebook.com:
    1. Kiểm tra trạng thái đã đăng nhập sẵn có.
    2. Nếu chưa, thử nạp Cookie (nếu có).
    3. Nếu Cookie không thành công, đăng nhập bằng UID / Mật khẩu.
    4. Xử lý tự động toàn bộ Checkpoint phát sinh:
       - Arkose FunCaptcha (tự động giải qua OMOCaptcha Extension).
       - 'Check your other device' (phê duyệt thiết bị khác -> chuyển sang Email).
       - Email OTP (đăng nhập Hotmail lấy mã và điền tự động).
       - 2FA TOTP (nếu có secret).
       - Báo lỗi sai thông tin đăng nhập đa ngôn ngữ.
    5. Sau khi đăng nhập thành công, đồng bộ cookie và chuyển ngôn ngữ sang Tiếng Việt.
    Trả về True nếu đăng nhập thành công, False nếu thất bại.
    """
    # Trích xuất Email / Password từ account_line nếu chưa được truyền riêng
    if account_line and (not email or not email_password):
        parts = account_line.split("|")
        for idx, part in enumerate(parts):
            part = part.strip()
            if "@" in part and "." in part and not email:
                email = part
                if idx + 1 < len(parts):
                    email_password = parts[idx + 1].strip()
                break

    driver.get("https://m.facebook.com/")
    
    # Tách cookie thành danh sách dict nếu có
    actual_cookies = []
    if cookie_str:
        for c in cookie_str.split(";"):
            c = c.strip()
            if not c or "=" not in c:
                continue
            k, v = c.split("=", 1)
            k = k.strip()
            v = v.strip()
            if k.lower() != "useragent":
                actual_cookies.append({
                    "name": k,
                    "value": v,
                    "domain": ".facebook.com",
                    "path": "/"
                })

    # Đợi trang nạp và kiểm tra xem profile trình duyệt đã đăng nhập sẵn chưa
    logged_in = False
    start_check = time.time()
    while time.time() - start_check < 6:
        time.sleep(1.5)
        if handle_save_device_flow(driver, uid=uid, flow_type=flow_type):
            time.sleep(1)
        if check_is_logged_in(driver, uid):
            logged_in = True
            break
        if driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email"):
            break

    # Nếu đã có sẵn trạng thái login thì BỎ QUA toàn bộ bước login
    if not logged_in:
        print(f"[Thread-{flow_type}] [{uid}] ⚠️ Chưa có phiên đăng nhập. Bắt đầu quy trình login m.facebook...")
        
        # Bước 1: Thử nạp cookie
        if actual_cookies:
            expiry_time = int(time.time()) + (365 * 24 * 3600)
            for c in actual_cookies:
                try:
                    c["expiry"] = expiry_time
                    driver.add_cookie(c)
                except Exception:
                    pass
            driver.refresh()
            time.sleep(4)
            logged_in = check_is_logged_in(driver, uid)

        if logged_in:
            print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập bằng Cookie thành công!")
        else:
            if actual_cookies:
                print(f"[Thread-{flow_type}] [{uid}] ⚠️ Cookie không dùng được hoặc hết hạn. Tiến hành đăng nhập bằng UID / Mật khẩu...")

            # Đảm bảo có ô nhập email/uid
            email_inputs = driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")
            if not email_inputs:
                driver.get("https://m.facebook.com/login/")
                time.sleep(3)
                email_inputs = driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")

            if not email_inputs:
                print(f"[Thread-{flow_type}] [{uid}] ❌ Không tìm thấy form đăng nhập m.facebook!")
            else:
                # Nhập UID
                email_el = email_inputs[0]
                try:
                    email_el.clear()
                except Exception:
                    pass
                time.sleep(0.3)
                type_human_like(driver, uid, element=email_el)
                time.sleep(0.8)

                # Nhập Password
                pass_inputs = driver.find_elements(By.ID, "m_login_password") or driver.find_elements(By.NAME, "pass")
                pass_el = None
                if pass_inputs:
                    pass_el = pass_inputs[0]
                    try:
                        pass_el.clear()
                    except Exception:
                        pass
                    time.sleep(0.3)
                    type_human_like(driver, password, element=pass_el)
                    time.sleep(0.8)

                # Click nút Log in bằng click_bloks_button
                login_buttons = (
                    driver.find_elements(By.XPATH, "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập']")
                    or driver.find_elements(By.XPATH, "//*[@role='button'][.//*[text()='Log in' or text()='Đăng nhập']]")
                    or driver.find_elements(By.NAME, "login")
                    or driver.find_elements(By.XPATH, "//button[@type='submit']")
                )

                if login_buttons:
                    click_bloks_button(driver, login_buttons[0], name="Log In")
                elif pass_el:
                    pass_el.send_keys(Keys.ENTER)

                print(f"[Thread-{flow_type}] [{uid}] 👉 Đã nhấn đăng nhập. Đang kiểm tra phản hồi...")

                # VÒNG LẶP KIỂM TRA PHẢN HỒI (Checkpoint Arkose Captcha, Email OTP, Other Device, 2FA, Sai thông tin)
                for _ in range(15):
                    time.sleep(1)

                    if check_is_logged_in(driver, uid):
                        logged_in = True
                        break

                    modal_err = check_is_wrong_credentials_modal(driver)
                    if modal_err:
                        print(f"[Thread-{flow_type}] [{uid}] ❌ Lỗi đăng nhập: {modal_err}")
                        return False

                    # 0. Kiểm tra /login/save-device/ và cảnh báo hành vi tự động (Automated behavior modal)
                    if handle_save_device_flow(driver, uid=uid, flow_type=flow_type):
                        time.sleep(1.5)
                        if check_is_logged_in(driver, uid):
                            logged_in = True
                            break

                    # 1. Arkose FunCaptcha Checkpoint
                    if is_facebook_security_checkpoint(driver):
                        print(f"[Thread-{flow_type}] [{uid}] 🛡️ Phát hiện màn hình bảo mật Arkose FunCaptcha!")
                        solved = solve_facebook_funcaptcha(driver, log_prefix=f"[Thread-{flow_type}]")
                        if solved:
                            print(f"[Thread-{flow_type}] [{uid}] ✅ Đã xử lý xong FunCaptcha! Đang kiểm tra bước kế tiếp...")
                            time.sleep(3)
                            # Kiểm tra xem có chuyển tiếp sang Email OTP hay Check other device không
                            for _ in range(8):
                                time.sleep(1)
                                if handle_save_device_flow(driver, uid=uid, flow_type=flow_type):
                                    time.sleep(1)
                                if check_is_logged_in(driver, uid):
                                    logged_in = True
                                    break
                                if find_email_otp_modal_elements(driver):
                                    if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                                        time.sleep(3)
                                        logged_in = check_is_logged_in(driver, uid)
                                    break
                                if find_check_other_device_modal(driver):
                                    if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                                        time.sleep(3)
                                        logged_in = check_is_logged_in(driver, uid)
                                    break
                        break

                    # 2. Check your other device
                    if find_check_other_device_modal(driver):
                        if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                            time.sleep(3)
                            logged_in = check_is_logged_in(driver, uid)
                        break

                    # 3. Email OTP Screen
                    if find_email_otp_modal_elements(driver):
                        if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                            time.sleep(3)
                            logged_in = check_is_logged_in(driver, uid)
                        break

                    # 4. 2FA Authenticator Screen (TOTP)
                    otp_inputs = driver.find_elements(
                        By.XPATH,
                        "//input[@name='approvals_code'] | //input[@id='approvals_code'] | "
                        "//input[@type='number' and contains(@placeholder, 'code')] | "
                        "//input[contains(@placeholder, 'mã') or contains(@placeholder, 'code')]"
                    )
                    if otp_inputs and fa2_secret:
                        try:
                            import pyotp
                            clean_secret = fa2_secret.replace(' ', '').replace('-', '').upper()
                            totp = pyotp.TOTP(clean_secret)
                            otp_code = totp.now()
                            print(f"[Thread-{flow_type}] [{uid}] 🔐 Phát hiện 2FA, nhập mã: {otp_code}")
                            otp_el = otp_inputs[0]
                            try:
                                otp_el.clear()
                            except Exception:
                                pass
                            otp_el.send_keys(otp_code)
                            time.sleep(1)

                            submit_otp = (
                                driver.find_elements(By.XPATH, "//*[@role='button'][contains(., 'Gửi') or contains(., 'Submit') or contains(., 'Tiếp tục') or contains(., 'Continue')]")
                                or driver.find_elements(By.XPATH, "//button[@type='submit']")
                            )
                            if submit_otp:
                                click_bloks_button(driver, submit_otp[0], name="Submit 2FA")
                            else:
                                otp_el.send_keys(Keys.ENTER)
                            time.sleep(3)
                        except Exception as e_2fa:
                            print(f"[Thread-{flow_type}] [{uid}] Lỗi xử lý 2FA: {e_2fa}")
                        break

                # Chờ xác nhận đăng nhập hoàn tất (tối đa 20s)
                start_login_wait = time.time()
                while time.time() - start_login_wait < 20:
                    time.sleep(1.5)
                    if handle_save_device_flow(driver, uid=uid, flow_type=flow_type):
                        time.sleep(1)
                    if check_is_logged_in(driver, uid):
                        logged_in = True
                        break

                if logged_in:
                    print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập thành công!")
                else:
                    print(f"[Thread-{flow_type}] [{uid}] ⚠️ Không thể hoàn tất đăng nhập (hoặc vẫn đang ở bước xác minh).")

    # KHI ĐÃ ĐĂNG NHẬP THÀNH CÔNG (cả 3 trường hợp: có sẵn, cookie, hoặc nhập pass)
    if logged_in:
        # 1. Cập nhật cookie nếu có bật setting
        try:
            get_cookie = False
            candidate_paths = [
                "settings.json",
                os.path.join(os.getcwd(), "settings.json"),
                os.path.join(os.path.dirname(os.getcwd()), "settings.json"),
                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings.json"),
                os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "settings.json"),
            ]
            for p in candidate_paths:
                if os.path.exists(p):
                    try:
                        with open(p, "r", encoding="utf-8") as f:
                            settings_data = json.load(f)
                            get_cookie = settings_data.get("getCookieOnLogin", settings_data.get("GetCookieOnLogin", False))
                        break
                    except Exception:
                        pass

            if get_cookie:
                cookies = driver.get_cookies()
                cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                if 'c_user' in cookie_dict:
                    cookie_str_new = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
                    from utils.file_utils import update_account_cookie
                    update_account_cookie(uid, cookie_str_new)
                    print(f"[Thread-{flow_type}] [{uid}] Đã cập nhật cookie thành công!")
        except Exception as e:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi lưu cookie: {e}")

        # 2. Đổi ngôn ngữ sang Tiếng Việt
        try:
            change_language_to_vietnamese(driver, flow_type=flow_type)
        except Exception as e_lang:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi đổi ngôn ngữ: {e_lang}")

        return True

    return False
