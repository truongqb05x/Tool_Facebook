import sys
import time
import os
import logging
import threading
import re

# Đảm bảo UTF-8 cho console Windows
try:
    if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# Ẩn các log lỗi ồn ào của seleniumwire (mitmproxy)
logging.getLogger('seleniumwire').setLevel(logging.CRITICAL)

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

from utils.driver_utils import create_driver
from utils.helpers import type_human_like
from config import config
from utils.account_registry import parse_proxy_str
from utils.funcapcha import (
    is_facebook_security_checkpoint,
    solve_facebook_funcaptcha
)

try:
    from actions.utils.hotmail.login_hotmail import get_facebook_otp_from_hotmail
except ImportError:
    try:
        from Logic.actions.utils.hotmail.login_hotmail import get_facebook_otp_from_hotmail
    except ImportError:
        get_facebook_otp_from_hotmail = None

# Cấu hình cửa sổ
WIN_WIDTH = 500
WIN_HEIGHT = 700

# Cấu hình User-Agent Chrome Mobile (Android)
CHROME_MOBILE_UA = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"

def get_window_pos(index):
    return (index * WIN_WIDTH, 0, WIN_WIDTH, WIN_HEIGHT)

def get_profile_path(uid):
    profile_dir = getattr(config, "PROFILE_DIR", "profiles")
    if not os.path.isabs(profile_dir):
        profile_dir = os.path.join(os.getcwd(), profile_dir)
    return os.path.join(profile_dir, uid)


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

    Cấu trúc đặc trưng Facebook Mobile (Bloks UI):
    <div class="wbloks_74" tabindex="-1" aria-label="...">
      <div class="wbloks_75">
        <div class="wbloks_77" role="heading" aria-level="2">Tiêu đề lỗi</div>
        <div class="wbloks_76">Nội dung chi tiết lỗi</div>
      </div>
      <div class="wbloks_73"><div role="button" tabindex="0">Nút xác nhận (OK, ОК...)</div></div>
    </div>
    
    Trả về: chuỗi mô tả lỗi nếu phát hiện modal, ngược lại trả về None.
    """
    try:
        # Các cụm từ ĐẶC THÙ cho sai mật khẩu / sai tài khoản
        err_keywords = [
            # Tiếng Nga
            "неверные данные",
            "неверное имя пользователя",
            "неверный пароль",
            # Tiếng Anh
            "wrong credentials",
            "invalid username or password",
            "incorrect username or password",
            "wrong username or password",
            # Tiếng Việt
            "thông tin đăng nhập không chính xác",
            "tên người dùng hoặc mật khẩu không đúng",
            "sai tên đăng nhập hoặc mật khẩu",
            # Tiếng Tây Ban Nha
            "credenciales incorrectas",
            "nombre de usuario o contraseña incorrectos",
            # Tiếng Bồ Đào Nha
            "credenciais incorretas",
            "nome de usuário ou senha incorretos",
            # Tiếng Pháp — ĐẶC THÙ, không phải "connexion impossible"
            "identifiants non valides",
            "nom d'utilisateur ou mot de passe incorrect",
            "identifiant ou mot de passe incorrect",
            # Tiếng Đức
            "falsche anmeldedaten",
            "ungültiger benutzername oder passwort",
            # Tiếng Ý
            "credenziali errate",
            "nome utente o password errati",
            # Tiếng Indonesia / Malay
            "kredensial salah",
            "nama pengguna atau kata sandi salah",
            # Tiếng Thái
            "ข้อมูลประจำตัวไม่ถูกต้อง",
            # Tiếng Trung
            "凭据错误", "帳號或密碼錯誤", "用户名或密码不正确",
            # Tiếng Ả Rập
            "بيانات اعتماد خاطئة",
        ]

        # Từ khóa LOẠI TRỪ — lỗi mạng/server/kết nối, không phải sai mật khẩu
        exclude_keywords = [
            "connexion impossible",
            "une erreur inattendue",
            "unexpected error",
            "connection error",
            "lỗi kết nối",
            "lỗi không mong đợi",
            "error inesperado",
            "fehler beim verbinden",
            "errore di connessione",
            "ошибка соединения",
            "network error",
            "try again later",
            "thử lại sau",
            "réessayez",
            "reconnecter",
            "s'est produite",
            "please try again",
            "something went wrong",
            "đã xảy ra lỗi",
        ]

        # 1. Quét theo container modal đặc trưng Bloks UI
        containers = driver.find_elements(
            By.XPATH,
            "//*[contains(@class, 'wbloks_74')]"
            " | //*[@role='dialog'][.//*[@role='heading']]"
        )
        for c in containers:
            try:
                if not c.is_displayed():
                    continue
                text = c.text.strip()
                aria = c.get_attribute("aria-label") or ""
                combined = f"{aria} {text}".strip()
                combined_lower = combined.lower()

                # Loại trừ ngay nếu là lỗi mạng/server
                if any(excl in combined_lower for excl in exclude_keywords):
                    continue

                # Chỉ báo lỗi nếu khớp từ khóa sai mật khẩu / sai tài khoản
                if any(k in combined_lower for k in err_keywords):
                    return combined.replace("\n", " | ")
            except Exception:
                pass

        # 2. Quét nhanh nội dung page_source với các cụm từ ĐẶC THÙ
        ps = driver.page_source
        if "Неверные данные" in ps:
            return "Неверные данные: Неверное имя пользователя или пароль"
        if "Wrong credentials" in ps:
            return "Wrong credentials: Invalid username or password"
        if "Identifiants non valides" in ps:
            return "Identifiants non valides"
        if "Credenciales incorrectas" in ps:
            return "Credenciales incorrectas"
        if "Falsche Anmeldedaten" in ps:
            return "Falsche Anmeldedaten"

    except Exception:
        pass
    return None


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

        # 3. Nếu có modal Wrong credentials / Неверные данные -> Đang bị lỗi/chặn
        if check_is_wrong_credentials_modal(driver):
            return False

        # 4. Kiểm tra các phần tử UI đặc trưng BẮT BUỘC có ở trang chủ / feed
        home_selectors = [
            "//*[@data-sigil='m-feed-root' or @data-sigil='m-timeline-feed' or @data-sigil='feed-ufi-container']",
            "//*[@aria-label='Trang chủ' or @aria-label='Home' or @aria-label='Menu' or @aria-label='Thông báo']",
            "//a[contains(@href, '/me') or contains(@href, 'profile.php')]",
            "//input[@placeholder='Tìm kiếm' or contains(@placeholder, 'Search') or @aria-label='Tìm kiếm']",
            "//*[@role='feed']",
            "//*[contains(text(), 'Bạn đang nghĩ gì') or contains(text(), \"What's on your mind\") or @aria-label='Tạo tin' or @aria-label='Create Story']",
        ]
        for sel in home_selectors:
            if driver.find_elements(By.XPATH, sel):
                return True

        # 5. Kiểm tra page_source cho các dấu hiệu feed/trang chủ
        ps = driver.page_source
        has_user_id = bool(uid and (f'"userID":"{uid}"' in ps or f'"ACCOUNT_ID":"{uid}"' in ps or f'c_user={uid}' in ps))
        has_home_signs = any(k in ps for k in ["logout", "Đăng xuất", "Log Out", "feed", "stories", "m-feed-root", "m-timeline-feed"])
        if has_user_id and has_home_signs:
            return True

        # 6. Kiểm tra nếu URL là facebook hợp lệ và có nội dung feed/stories
        if "facebook.com" in curr_url and "login" not in curr_url:
            if any(k in ps for k in ["m-feed-root", "m-timeline-feed", "stories_tray", "composer"]):
                return True

    except Exception:
        pass
    return False


def find_saved_avatar(driver):
    """
    Tìm Avatar / Ảnh đại diện của tài khoản đã lưu trên màn hình One-Tap login.
    Hoạt động đa ngôn ngữ:
    - data-anchor-id='replay'
    - img fbcdn trong container profile
    - aria-label chứa photo, profil, avatar, фото
    """
    selectors = [
        "//*[@data-anchor-id='replay']",
        "//*[@data-anchor-id='replay']//*[contains(@style, 'cursor: pointer') or contains(@style, 'pointer-events: auto')]",
        "//*[@data-anchor-id='replay']//img",
        "//img[contains(@src, 'fbcdn.net') and not(ancestor::*[@role='feed'])]",
        "//div[contains(@style, 'cursor: pointer')][.//img[contains(@src, 'fbcdn') or @alt='']]",
        "//*[@role='button']//img[contains(@src, 'fbcdn')]",
        "//*[@role='button'][contains(@aria-label, 'photo') or contains(@aria-label, 'фото') or contains(@aria-label, 'ảnh') or contains(@aria-label, 'avatar') or contains(@aria-label, 'profile') or contains(@aria-label, 'profil')]",
    ]
    for sel in selectors:
        for el in driver.find_elements(By.XPATH, sel):
            try:
                if el.is_displayed():
                    return el
            except Exception:
                pass
    return None


def find_continue_button(driver):
    """Tìm nút Tiếp tục / Continue / Màu xanh Meta trên màn hình tài khoản đã lưu"""
    selectors = [
        "//div[contains(@style, 'cursor: pointer')][.//*[contains(@style, 'rgb(0, 100, 224)')]]",
        "//*[@role='button'][.//*[contains(@style, 'rgb(0, 100, 224)') or contains(@style, 'background: rgb(0, 100, 224)')]]",
        "//*[contains(@style, 'rgb(0, 100, 224)') and (@role='button' or ancestor::*[@role='button'])]",
        "//*[@role='button'][@aria-label='Tiếp tục' or @aria-label='Continue' or @aria-label='Продолжить' or @aria-label='Continuer']",
        "//*[@role='button'][.//*[contains(text(), 'Tiếp tục') or contains(text(), 'Continue') or contains(text(), 'Продолжить') or contains(text(), 'Continuer')]]"
    ]
    for sel in selectors:
        for el in driver.find_elements(By.XPATH, sel):
            try:
                if el.is_displayed():
                    return el
            except Exception:
                pass
    return None


def find_password_input(driver):
    """Tìm ô nhập mật khẩu độc lập với ngôn ngữ hiển thị"""
    selectors = [
        "//input[@type='password']",
        "//input[@id='m_login_password']",
        "//input[@name='pass']",
        "//input[@name='password']",
        "//input[@autocomplete='current-password']",
        "//input[contains(@data-sigil, 'password')]",
    ]
    for sel in selectors:
        for el in driver.find_elements(By.XPATH, sel):
            try:
                if el.is_displayed():
                    return el
            except Exception:
                pass
    for sel in selectors:
        els = driver.find_elements(By.XPATH, sel)
        if els:
            return els[0]
    return None


def find_email_input(driver):
    """Tìm ô nhập tài khoản / UID / Email độc lập với ngôn ngữ hiển thị"""
    # Selector cụ thể có độ ưu tiên cao
    specific_selectors = [
        "//input[@id='m_login_email']",
        "//input[@name='email']",
        "//input[@type='email']",
        "//input[@autocomplete='username']",
        "//input[contains(@name, 'login')]",
        "//input[@name='username']",
    ]
    for sel in specific_selectors:
        for el in driver.find_elements(By.XPATH, sel):
            try:
                if el.is_displayed():
                    return el
            except Exception:
                pass

    # Fallback: tìm bất kỳ input text visible có placeholder liên quan email/phone
    placeholder_sel = (
        "//input[@type='text' and not(@type='password')]["
        "contains(translate(@placeholder,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'email')"
        " or contains(translate(@placeholder,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'phone')"
        " or contains(translate(@placeholder,'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'mobile')"
        " or contains(@placeholder,'@')"
        " or contains(@placeholder,'numéro')"
        " or contains(@placeholder,'Số')"
        " or contains(@placeholder,'телефон')"
        " or contains(@placeholder,'telefon')"
        " or contains(@placeholder,'correo')"
        " or contains(@placeholder,'e-mail')"
        "]"
    )
    for el in driver.find_elements(By.XPATH, placeholder_sel):
        try:
            if el.is_displayed():
                return el
        except Exception:
            pass

    # Fallback cuối: nếu đang ở trang /login/ thì lấy bất kỳ visible input[type=text] đầu tiên
    try:
        curr_url = (driver.current_url or "").lower()
        if "login" in curr_url or "m.facebook.com" in curr_url:
            for el in driver.find_elements(By.XPATH, "//input[@type='text' and not(@type='password')]"):
                try:
                    if el.is_displayed():
                        return el
                except Exception:
                    pass
    except Exception:
        pass

    # Thử không dựa vào displayed (ví dụ ẩn trong DOM)
    for sel in specific_selectors:
        els = driver.find_elements(By.XPATH, sel)
        if els:
            return els[0]
    return None


def find_login_button(driver):
    """Tìm nút Đăng nhập / Submit độc lập với ngôn ngữ hiển thị"""
    selectors = [
        # 1. Nút màu xanh rgb(0, 100, 224) xuất hiện ngay sau trường password (đặc trưng 100% của nút Submit mọi ngôn ngữ)
        "//input[@type='password']/following::div[contains(@style, 'cursor: pointer')][.//*[contains(@style, 'rgb(0, 100, 224)')]]",
        "//input[@type='password']/following::*[@role='button'][.//*[contains(@style, 'rgb(0, 100, 224)')]]",
        "//input[@type='password']/following::*[contains(@style, 'rgb(0, 100, 224)')]",
        "//input[@type='password']/ancestor::div[contains(@class, 'wbloks')]/following::*[contains(@style, 'rgb(0, 100, 224)')]",
        # 2. Các nút màu xanh đặc trưng Meta
        "//div[contains(@style, 'cursor: pointer')][.//*[contains(@style, 'rgb(0, 100, 224)')]]",
        "//*[@role='button'][.//*[contains(@style, 'rgb(0, 100, 224)') or contains(@style, 'background: rgb(0, 100, 224)')]]",
        "//*[contains(@style, 'rgb(0, 100, 224)') and (@role='button' or ancestor::*[@role='button'])]",
        # 3. Form submit chuẩn
        "//button[@type='submit']",
        "//input[@type='submit']",
        "//button[@name='login']",
        "//*[@role='button'][@data-sigil='m_login_button']",
        "//*[@role='button'][@name='login']",
        # 4. Đa ngôn ngữ các từ khóa nút đăng nhập
        "//*[@role='button'][@aria-label='Log in' or @aria-label='Log In' or @aria-label='Đăng nhập' or @aria-label='Войти' or @aria-label='Iniciar sesión']",
        "//*[@role='button'][.//*[contains(text(), 'Log in') or contains(text(), 'Log In') or contains(text(), 'Đăng nhập') or contains(text(), 'Войти') or contains(text(), 'Login')]]",
    ]
    for sel in selectors:
        for el in driver.find_elements(By.XPATH, sel):
            try:
                if el.is_displayed():
                    return el
            except Exception:
                pass
    for sel in selectors:
        els = driver.find_elements(By.XPATH, sel)
        if els:
            return els[0]
    return None


def dismiss_blocking_modal(driver):
    """
    Nhấn nút OK / Đóng trên bất kỳ modal/dialog đang chặn giao diện
    (ví dụ: 'Email address or mobile number required', 'Connexion impossible'...).
    Không nhấn nếu không có modal nào đang hiển thị.
    Trả về: True nếu đã nhấn OK thành công, ngược lại False.
    """
    try:
        # Tìm nút OK trong các modal Bloks UI (wbloks_74, dialog, alert...)
        ok_selectors = [
            "//*[contains(@class, 'wbloks_74')]//*[@role='button']",
            "//*[@role='dialog']//*[@role='button']",
            "//*[@role='alertdialog']//*[@role='button']",
            "//*[@tabindex='-1'][.//*[@role='heading']][.//*[@role='button']]//*[@role='button']",
        ]
        for sel in ok_selectors:
            for btn in driver.find_elements(By.XPATH, sel):
                try:
                    if btn.is_displayed():
                        btn_text = (btn.text or "").strip().upper()
                        # Chỉ nhấn OK / Đồng ý / Close chứ không nhấn Cancel / Huỷ
                        if btn_text in ("", "OK", "ОК", "ĐỒNG Ý", "CLOSE", "FERMER", "ACEPTAR", "OK", "确定") \
                           or len(btn_text) <= 4:
                            print(f"[dismiss_modal] Nhấn nút '{btn.text}' để đóng modal chặn...")
                            try:
                                driver.execute_script("arguments[0].click();", btn)
                            except Exception:
                                pass
                            try:
                                btn.click()
                            except Exception:
                                pass
                            time.sleep(0.8)
                            return True
                except Exception:
                    pass
    except Exception:
        pass
    return False


def robust_click(driver, element):
    """
    Click chuẩn xác vượt qua wrapper 'pointer-events: none' và cơ chế sự kiện Bloks/React Native Web:
    1. Scroll phần tử vào trung tâm màn hình.
    2. Gửi W3C Touch Pointer Actions (chạm thực tế mô phỏng ngón tay trên Mobile).
    3. Dispatch toàn bộ chuỗi sự kiện Touch, PointerEvent (pointerType: touch), MouseEvent.
    4. Thử ActionChains và element.click() trực tiếp.
    """
    if not element:
        return False

    target = element
    try:
        parent_pointer = element.find_elements(
            By.XPATH,
            "./ancestor-or-self::*[contains(@style, 'cursor: pointer') or contains(@style, 'pointer-events: auto')][1]"
        )
        if parent_pointer:
            target = parent_pointer[0]
        else:
            inner_targets = element.find_elements(
                By.XPATH,
                ".//*[contains(@style, 'pointer-events: auto') or contains(@style, 'cursor: pointer') or self::span or self::img]"
            )
            if inner_targets:
                target = inner_targets[0]
    except Exception:
        pass

    try:
        driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center'});", target)
        time.sleep(0.3)
    except Exception:
        pass

    # 1. Thao tác Chạm cảm ứng W3C Touch Action cho Chrome Mobile
    try:
        from selenium.webdriver.common.actions.action_builder import ActionBuilder
        from selenium.webdriver.common.actions.pointer_input import PointerInput
        from selenium.webdriver.common.actions import interaction

        rect = target.rect
        x = int(rect['x'] + rect['width'] / 2)
        y = int(rect['y'] + rect['height'] / 2)

        touch_input = PointerInput(interaction.POINTER_TOUCH, "touch_finger")
        actions = ActionBuilder(driver, mouse=touch_input)
        actions.pointer_action.move_to_location(x, y)
        actions.pointer_action.pointer_down(interaction.POINTER_BUTTON_LEFT)
        actions.pointer_action.pause(0.1)
        actions.pointer_action.pointer_up(interaction.POINTER_BUTTON_LEFT)
        actions.perform()
    except Exception:
        pass

    # 2. Dispatch đầy đủ các sự kiện Touch, Pointer, Mouse trực tiếp trong JavaScript
    try:
        driver.execute_script("""
            var el = arguments[0];
            var targets = [el];
            if (el.parentElement) targets.push(el.parentElement);
            if (el.parentElement && el.parentElement.parentElement) targets.push(el.parentElement.parentElement);
            var children = el.querySelectorAll('*');
            for (var i = 0; i < children.length; i++) targets.push(children[i]);

            targets.forEach(function(t) {
                var rect = t.getBoundingClientRect();
                var cx = rect.left + rect.width / 2;
                var cy = rect.top + rect.height / 2;
                var opts = {
                    bubbles: true, cancelable: true, view: window,
                    clientX: cx, clientY: cy, screenX: cx, screenY: cy,
                    pointerId: 1, pointerType: 'touch', isPrimary: true,
                    button: 0, buttons: 1
                };

                try {
                    var touch = new Touch({
                        identifier: Date.now(), target: t,
                        clientX: cx, clientY: cy, screenX: cx, screenY: cy,
                        radiusX: 2.5, radiusY: 2.5, rotationAngle: 10, force: 0.5
                    });
                    t.dispatchEvent(new TouchEvent('touchstart', {bubbles: true, cancelable: true, touches: [touch], targetTouches: [touch], changedTouches: [touch]}));
                    t.dispatchEvent(new TouchEvent('touchend', {bubbles: true, cancelable: true, touches: [], targetTouches: [], changedTouches: [touch]}));
                } catch(e) {}

                try {
                    if (window.PointerEvent) {
                        t.dispatchEvent(new PointerEvent('pointerdown', opts));
                        t.dispatchEvent(new PointerEvent('pointerup', opts));
                    }
                } catch(e) {}

                try {
                    t.dispatchEvent(new MouseEvent('mousedown', opts));
                    t.dispatchEvent(new MouseEvent('mouseup', opts));
                    t.dispatchEvent(new MouseEvent('click', opts));
                } catch(e) {}

                try { t.click(); } catch(e) {}
            });
        """, target)
    except Exception:
        pass

    # 3. Thử ActionChains mouse
    try:
        from selenium.webdriver.common.action_chains import ActionChains
        ActionChains(driver).move_to_element(target).pause(0.1).click().perform()
    except Exception:
        pass

    try:
        target.click()
    except Exception:
        pass

    return True


def run_account_flow(account_line, window_index):
    flow_type = str(window_index)
    parts = account_line.split("|")
    uid = parts[0].strip()
    password = parts[1].strip() if len(parts) > 1 else ""

    cookie_str = ""
    for p in parts[2:]:
        p = p.strip()
        if "c_user=" in p or "xs=" in p or "sb=" in p or "datr=" in p or ";" in p:
            cookie_str = p
            break

    # Trích xuất Email và Password Hotmail/Outlook nếu có trong account_line
    email = ""
    email_password = ""
    for idx, p in enumerate(parts[2:], start=2):
        p_clean = p.strip()
        if "@" in p_clean and ("." in p_clean) and not ("=" in p_clean):
            email = p_clean
            if idx + 1 < len(parts):
                email_password = parts[idx + 1].strip()
            break

    if email:
        pass

    # Tách cookie thành danh sách dict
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

    proxy_str = ""
    proxy_config = parse_proxy_str(proxy_str)
    print(f"[Thread-{flow_type}] Sử dụng Proxy chỉ định: {proxy_str}")

    profile_path = get_profile_path(uid)
    win_pos = get_window_pos(window_index)

    try:
        driver, wait, _ = create_driver(
            user_data_dir=profile_path,
            proxy_config=proxy_config,
            window_pos=win_pos,
            user_agent=CHROME_MOBILE_UA,
            is_mobile=True
        )

        driver.get("https://m.facebook.com/")
        
        # Đợi trang nạp và kiểm tra xem profile trình duyệt đã đăng nhập sẵn chưa
        logged_in = False
        start_check = time.time()
        while time.time() - start_check < 5:
            time.sleep(1.5)
            if check_is_logged_in(driver, uid):
                logged_in = True
                break
            if driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email"):
                break

        # Nếu đã có sẵn trạng thái login thì BỎ QUA bước login
        if logged_in:
            print(f"[Thread-{flow_type}] ✅ Trình duyệt đã có sẵn phiên đăng nhập (bỏ qua bước login)!")
        else:
            # =========================================================================
            # SCAN NHANH: Xác định loại màn hình sau khi trang load
            # =========================================================================
            avatar_el = None
            continue_btn = None
            pass_el = None
            email_el = None
            screen_type = None  # "standard_form" | "one_tap" | "unknown"

            # Đợi trang ổn định và scan tất cả phần tử (tối đa 4s)
            for _ in range(4):
                email_el = find_email_input(driver)
                pass_el = find_password_input(driver)
                avatar_el = find_saved_avatar(driver)
                continue_btn = find_continue_button(driver)

                if email_el or pass_el or avatar_el or continue_btn:
                    break
                time.sleep(1)

            # Xác định loại màn hình
            if email_el:
                # Có ô nhập UID/email → Form đăng nhập chuẩn (2 trường)
                screen_type = "standard_form"
                print(f"[Thread-{flow_type}] 📋 Phát hiện form đăng nhập chuẩn (ô nhập UID/Email có sẵn). Bỏ qua One-Tap và Cookie → nhập UID/Mật khẩu trực tiếp...")
            elif avatar_el or continue_btn:
                # Có avatar/nút Tiếp tục nhưng không có ô email → One-Tap saved account
                screen_type = "one_tap"
                print(f"[Thread-{flow_type}] 🔍 Phát hiện màn hình tài khoản đã lưu (One-Tap Login). Xử lý trước khi dùng cookie...")
            else:
                screen_type = "unknown"
                print(f"[Thread-{flow_type}] ❓ Không nhận diện được màn hình. Thử Cookie hoặc điều hướng đến /login/...")

            # =========================================================================
            # BƯỚC 1: Xử LÝ ONE-TAP (chỉ khi phát hiện avatar/tiếp tục)
            # Bỏ QUA nếu đã biết là standard_form
            # =========================================================================
            if screen_type == "one_tap" and (avatar_el or continue_btn):
                
                if not pass_el:
                    # ƯU TIÊN 1: Nhấn trực tiếp vào Avatar (ảnh đại diện)
                    clicked_avatar = False
                    if avatar_el:
                        print(f"[Thread-{flow_type}] Nhấn trực tiếp vào ảnh đại diện (Avatar)...")
                        robust_click(driver, avatar_el)
                        time.sleep(2)
                        clicked_avatar = True

                    # Nếu chưa hiện ô pass và chưa vào trang chủ, thử nút Tiếp tục (nếu có)
                    if not find_password_input(driver) and not check_is_logged_in(driver, uid):
                        if continue_btn:
                            print(f"[Thread-{flow_type}] Nhấn vào nút Tiếp tục...")
                            robust_click(driver, continue_btn)
                            time.sleep(2)
                        elif not clicked_avatar:
                            av = find_saved_avatar(driver)
                            if av:
                                print(f"[Thread-{flow_type}] Nhấn vào ảnh đại diện (Avatar)...")
                                robust_click(driver, av)
                                time.sleep(2)

                if check_is_logged_in(driver, uid):
                    print(f"[Thread-{flow_type}] ✅ Đã đăng nhập vào trang chủ thành công qua tài khoản đã lưu!")
                    logged_in = True
                else:
                    pass_el = find_password_input(driver)
                    if pass_el:
                        print(f"[Thread-{flow_type}] Nhập Mật khẩu cho tài khoản đã lưu...")
                        try:
                            pass_el.clear()
                        except Exception:
                            pass
                        time.sleep(0.5)
                        type_human_like(driver, password, element=pass_el)
                        time.sleep(1)

                        login_btn = find_login_button(driver)
                        if login_btn:
                            print(f"[Thread-{flow_type}] Nhấn nút Đăng nhập...")
                            robust_click(driver, login_btn)
                            print(f"[Thread-{flow_type}] Đã nhấn nút Đăng nhập.")

                        # Kiểm tra phản hồi: sai thông tin, checkpoint captcha, checkpoint email OTP, other device, hoặc thành công
                        print(f"[Thread-{flow_type}] Đang kiểm tra phản hồi sau khi nhấn đăng nhập...")
                        modal_err = None
                        checkpoint_detected = False
                        email_otp_detected = False
                        other_device_detected = False
                        for _ in range(12):
                            time.sleep(1)
                            if check_is_logged_in(driver, uid):
                                break
                            modal_err = check_is_wrong_credentials_modal(driver)
                            if modal_err:
                                break
                            if is_facebook_security_checkpoint(driver):
                                checkpoint_detected = True
                                break
                            if find_email_otp_modal_elements(driver):
                                email_otp_detected = True
                                break
                            if find_check_other_device_modal(driver):
                                other_device_detected = True
                                break

                        if checkpoint_detected:
                            print(f"[Thread-{flow_type}] 🛡️ Phát hiện màn hình kiểm tra bảo mật (Arkose FunCaptcha)!")
                            solved = solve_facebook_funcaptcha(driver, log_prefix=f"[Thread-{flow_type}]")
                            if solved:
                                print(f"[Thread-{flow_type}] ✅ Đã xử lý xong FunCaptcha! Đang kiểm tra trạng thái tiếp theo...")
                                for _ in range(10):
                                    time.sleep(1)
                                    if check_is_logged_in(driver, uid):
                                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi giải Captcha!")
                                        logged_in = True
                                        break
                                    if find_email_otp_modal_elements(driver):
                                        print(f"[Thread-{flow_type}] 🛡️ Sau FunCaptcha xuất hiện màn hình xác minh Email OTP!")
                                        if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                                            for _ in range(10):
                                                time.sleep(1)
                                                if check_is_logged_in(driver, uid):
                                                    print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh Email OTP!")
                                                    logged_in = True
                                                    break
                                        break
                                    if find_check_other_device_modal(driver):
                                        print(f"[Thread-{flow_type}] 🛡️ Sau FunCaptcha xuất hiện màn hình yêu cầu xác minh thiết bị khác ('Check your other device')!")
                                        if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                                            for _ in range(10):
                                                time.sleep(1)
                                                if check_is_logged_in(driver, uid):
                                                    print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh!")
                                                    logged_in = True
                                                    break
                                        break
                        elif email_otp_detected:
                            if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                                for _ in range(10):
                                    time.sleep(1)
                                    if check_is_logged_in(driver, uid):
                                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh Email OTP!")
                                        logged_in = True
                                        break
                        elif other_device_detected:
                            if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                                for _ in range(10):
                                    time.sleep(1)
                                    if check_is_logged_in(driver, uid):
                                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh!")
                                        logged_in = True
                                        break
                        elif modal_err:
                            print(f"[Thread-{flow_type}] ❌ ĐĂNG NHẬP THẤT BẠI! (Xuất hiện modal: {modal_err})")
                            # Nhấn OK để đóng modal trước khi chuyển sang bước tiếp theo
                            dismiss_blocking_modal(driver)
                            time.sleep(1)
                        elif check_is_logged_in(driver, uid):
                            print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công bằng mật khẩu trên tài khoản đã lưu!")
                            logged_in = True

            # =========================================================================
            # BƯỚC 2: THỪ COOKIE (chỉ khi không phải standard_form)
            # Nếu là standard_form thì bỏ qua — đã biết cần điền UID/pass trực tiếp
            # =========================================================================
            if not logged_in and actual_cookies and screen_type != "standard_form":
                print(f"[Thread-{flow_type}] Thử đăng nhập bằng Cookie...")
                expiry_time = int(time.time()) + (365 * 24 * 3600)
                for c in actual_cookies:
                    try:
                        c["expiry"] = expiry_time
                        driver.add_cookie(c)
                    except Exception:
                        pass
                
                print(f"[Thread-{flow_type}] Đang tải lại https://m.facebook.com/ để kiểm tra cookie...")
                driver.get("https://m.facebook.com/")
                time.sleep(3)

                start_cookie_check = time.time()
                while time.time() - start_cookie_check < 8:
                    if check_is_logged_in(driver, uid):
                        logged_in = True
                        break
                    if driver.find_elements(By.ID, "m_login_email") or check_is_wrong_credentials_modal(driver):
                        break
                    time.sleep(1.5)

                if logged_in:
                    print(f"[Thread-{flow_type}] ✅ Đăng nhập bằng Cookie thành công (đã vào trang chủ)!")
                else:
                    print(f"[Thread-{flow_type}] ⚠️ Cookie không vào được trang chủ. Chuyển sang đăng nhập UID / Mật khẩu form chuẩn...")

            # =========================================================================
            # BƯỚC 3: ĐĂNG NHẬP BẰNG FORM UID / MẬT KHẨU
            # =========================================================================
            if not logged_in:
                # Đóng modal chặn (nếu có) và xóa sạch các ô input còn sót
                if dismiss_blocking_modal(driver):
                    time.sleep(1)
                    try:
                        for inp in driver.find_elements(By.XPATH, "//input[@type='text' or @type='password' or @type='email']"):
                            try:
                                if inp.is_displayed():
                                    inp.clear()
                                    from selenium.webdriver.common.keys import Keys
                                    inp.send_keys(Keys.CONTROL + "a")
                                    inp.send_keys(Keys.DELETE)
                            except Exception:
                                pass
                    except Exception:
                        pass
                    time.sleep(0.5)

                # Nếu biết là standard_form thì dùng lại email_el đã tìm từ scan ban đầu
                if screen_type == "standard_form" and email_el:
                    try:
                        email_el.is_displayed()
                    except Exception:
                        email_el = None  # Element stale, tìm lại

                pass_el = find_password_input(driver)
                email_el = find_email_input(driver)

                # Nếu chưa thấy form, kiểm tra xem có Avatar thì nhấn vào Avatar để mở form nhập mật khẩu
                if not pass_el and not email_el:
                    av = find_saved_avatar(driver)
                    if av:
                        print(f"[Thread-{flow_type}] Nhấn vào Avatar để mở form...")
                        robust_click(driver, av)
                        time.sleep(2)
                        pass_el = find_password_input(driver)
                        email_el = find_email_input(driver)

                # Nếu vẫn chưa thấy form, thử nhấn nút "Dùng tài khoản khác" hoặc vào /login/
                if not pass_el and not email_el:
                    other_acc_selectors = [
                        "//*[@role='button'][.//*[contains(text(), 'профиль') or contains(text(), 'khoản khác') or contains(text(), 'another') or contains(text(), 'account') or contains(text(), 'autre') or contains(text(), 'cuenta')]]",
                        "//*[@role='button'][contains(@aria-label, 'профиль') or contains(@aria-label, 'khác') or contains(@aria-label, 'another') or contains(@aria-label, 'autre') or contains(@aria-label, 'cuenta')]",
                        "//a[contains(@href, '/login') or contains(@href, 'account_switcher')]"
                    ]
                    for o_sel in other_acc_selectors:
                        o_found = driver.find_elements(By.XPATH, o_sel)
                        if o_found:
                            try:
                                driver.execute_script("arguments[0].click();", o_found[0])
                                time.sleep(3)
                                pass_el = find_password_input(driver)
                                email_el = find_email_input(driver)
                                break
                            except Exception:
                                pass

                if not pass_el and not email_el:
                    driver.get("https://m.facebook.com/login/")
                    time.sleep(3)
                    pass_el = find_password_input(driver)
                    email_el = find_email_input(driver)

                if not pass_el and not email_el:
                    print(f"[Thread-{flow_type}] ❌ Không tìm thấy form đăng nhập hoặc ô nhập mật khẩu!")
                else:
                    if email_el:
                        try:
                            if email_el.is_displayed():
                                print(f"[Thread-{flow_type}] Nhập UID...")
                                email_el.clear()
                                time.sleep(0.5)
                                type_human_like(driver, uid, element=email_el)
                                time.sleep(1)
                        except Exception:
                            pass

                    if not pass_el:
                        pass_el = find_password_input(driver)

                    if pass_el:
                        print(f"[Thread-{flow_type}] Nhập Mật khẩu...")
                        try:
                            pass_el.clear()
                        except Exception:
                            pass
                        time.sleep(0.5)
                        type_human_like(driver, password, element=pass_el)
                        time.sleep(1)

                        login_btn = find_login_button(driver)
                        if login_btn:
                            robust_click(driver, login_btn)
                            print(f"[Thread-{flow_type}] Đã nhấn nút Đăng nhập.")
                        else:
                            print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy nút Đăng nhập!")

                        # Kiểm tra phản hồi: sai thông tin, checkpoint captcha, checkpoint email OTP, other device, hoặc thành công
                        print(f"[Thread-{flow_type}] Đang kiểm tra phản hồi sau khi nhấn đăng nhập...")
                        modal_err = None
                        checkpoint_detected = False
                        email_otp_detected = False
                        other_device_detected = False
                        for _ in range(12):
                            time.sleep(1)
                            if check_is_logged_in(driver, uid):
                                break
                            modal_err = check_is_wrong_credentials_modal(driver)
                            if modal_err:
                                break
                            if is_facebook_security_checkpoint(driver):
                                checkpoint_detected = True
                                break
                            if find_email_otp_modal_elements(driver):
                                email_otp_detected = True
                                break
                            if find_check_other_device_modal(driver):
                                other_device_detected = True
                                break

                        if checkpoint_detected:
                            print(f"[Thread-{flow_type}] 🛡️ Phát hiện màn hình kiểm tra bảo mật (Arkose FunCaptcha)!")
                            solved = solve_facebook_funcaptcha(driver, log_prefix=f"[Thread-{flow_type}]")
                            if solved:
                                print(f"[Thread-{flow_type}] ✅ Đã xử lý xong FunCaptcha! Đang kiểm tra phản hồi tiếp theo...")
                                for _ in range(10):
                                    time.sleep(1)
                                    if check_is_logged_in(driver, uid):
                                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi giải Captcha!")
                                        logged_in = True
                                        break
                                    if find_email_otp_modal_elements(driver):
                                        print(f"[Thread-{flow_type}] 🛡️ Sau FunCaptcha xuất hiện màn hình xác minh Email OTP!")
                                        if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                                            for _ in range(10):
                                                time.sleep(1)
                                                if check_is_logged_in(driver, uid):
                                                    print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh Email OTP!")
                                                    logged_in = True
                                                    break
                                        break
                                    if find_check_other_device_modal(driver):
                                        print(f"[Thread-{flow_type}] 🛡️ Sau FunCaptcha xuất hiện màn hình yêu cầu xác minh thiết bị khác ('Check your other device')!")
                                        if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                                            for _ in range(10):
                                                time.sleep(1)
                                                if check_is_logged_in(driver, uid):
                                                    print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh!")
                                                    logged_in = True
                                                    break
                                        break
                        elif email_otp_detected:
                            if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                                for _ in range(10):
                                    time.sleep(1)
                                    if check_is_logged_in(driver, uid):
                                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh Email OTP!")
                                        logged_in = True
                                        break
                        elif other_device_detected:
                            if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                                for _ in range(10):
                                    time.sleep(1)
                                    if check_is_logged_in(driver, uid):
                                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh!")
                                        logged_in = True
                                        break
                        elif modal_err:
                            print(f"[Thread-{flow_type}] ❌ ĐĂNG NHẬP THẤT BẠI! (Xuất hiện modal: {modal_err})")
                        elif check_is_logged_in(driver, uid):
                            print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công bằng UID / Mật khẩu!")
                            logged_in = True
                    else:
                        print(f"[Thread-{flow_type}] ❌ Không tìm thấy ô nhập mật khẩu!")

        # Kiểm tra bổ sung trước khi giữ browser nếu trang bị treo ở FunCaptcha, Other Device, hoặc Email OTP
        if not logged_in and is_facebook_security_checkpoint(driver):
            print(f"[Thread-{flow_type}] 🛡️ Phát hiện màn hình kiểm tra bảo mật (Arkose FunCaptcha)!")
            solved = solve_facebook_funcaptcha(driver, log_prefix=f"[Thread-{flow_type}]")
            if solved:
                for _ in range(10):
                    time.sleep(1)
                    if check_is_logged_in(driver, uid):
                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi giải Captcha!")
                        logged_in = True
                        break
                    if find_email_otp_modal_elements(driver):
                        if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                            for _ in range(10):
                                time.sleep(1)
                                if check_is_logged_in(driver, uid):
                                    print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh Email OTP!")
                                    logged_in = True
                                    break
                        break
                    if find_check_other_device_modal(driver):
                        if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                            for _ in range(10):
                                time.sleep(1)
                                if check_is_logged_in(driver, uid):
                                    print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh!")
                                    logged_in = True
                                    break
                        break

        if not logged_in and find_check_other_device_modal(driver):
            if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                for _ in range(10):
                    time.sleep(1)
                    if check_is_logged_in(driver, uid):
                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh!")
                        logged_in = True
                        break

        if not logged_in and find_email_otp_modal_elements(driver):
            if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                for _ in range(10):
                    time.sleep(1)
                    if check_is_logged_in(driver, uid):
                        print(f"[Thread-{flow_type}] ✅ Đăng nhập thành công sau khi xác minh Email OTP!")
                        logged_in = True
                        break

        print(f"[Thread-{flow_type}] Giữ trình duyệt mở...")
        while True:
            _ = driver.window_handles
            time.sleep(5)

    except Exception as e:
        print(f"[Thread-{flow_type}] Lỗi hoặc trình duyệt đóng: {e}")


def main():
    # --- Dùng cứng Account được chỉ định ---
    lines = [
        r"100071023131705|TuHL618/1230@kUhwqx0cHUq|datr=GF1CaWViajJzC5lMUEM5irlr;m_pixel_ratio=3;wd=360x740;ps_l=1;ps_n=1;sb=IF1CaQzw5ZD_xlAZllwAjJxO;fr=1tcAqmeEsLprWVNlL.AWdrZUqsIJrqQM0GBk7ifof6-txLqp54wHCPdH-9rtDr19pbiws.BpRHcJ..AAA.0.0.BpRdsD.AWd65kbzl7K_D5t0EB7GkS9d73A;locale=en_US;pas=100071023131705:JX0OBCKQr4;c_user=100071023131705;xs=5%3Ah9QFTmxwrkmUAA%3A2%3A1766185723%3A-1%3A-1;|parkerlynn3887@outlook.com|HOTMAIL1@"
    ]

    threads = []
    for i, acc in enumerate(lines):
        t = threading.Thread(target=run_account_flow, args=(acc, i))
        threads.append(t)
        t.start()
        time.sleep(5)

    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("\n[*] Dừng chương trình từ bàn phím.")

if __name__ == "__main__":
    main()
