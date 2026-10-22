import time
import re
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from utils.helpers import type_human_like
from actions.m_facebook.login.clicker import click_bloks_button

try:
    from actions.utils.hotmail.login_hotmail import get_facebook_otp_from_hotmail
except Exception:
    get_facebook_otp_from_hotmail = None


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
            "//span[contains(translate(., 'GET A NEW CODE', 'get a new code'), 'get a new code') or contains(., 'mã mới') or contains(., 'gửi lại mã') or contains(., 'Nhận mã')]",
            "//div[@role='button' or @role='link'][contains(translate(., 'GET A NEW CODE', 'get a new code'), 'get a new code') or contains(., 'mã mới') or contains(., 'gửi lại')]",
            "//span[@role='link' or @label][contains(translate(@label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'code') or contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'code') or contains(., 'mã mới') or contains(., 'gửi lại')]",
            "//div[@role='link' or @role='button'][contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'new code') or contains(., 'mã mới')]",
            "//a[contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'new code') or contains(., 'mã mới') or contains(., 'gửi lại')]"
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
    2. Chủ động nhấn 'Get a new code' đầu tiên để chắc chắn kích hoạt gửi mã mới nhất về email.
    3. Gọi get_facebook_otp_from_hotmail để mở tab mới đăng nhập Hotmail lấy mã.
    4. Nếu quá 10 lần kiểm tra vẫn không có mã:
       - Bấm nút 'Get a new code' (Lấy mã mới) trên Facebook lại một lần nữa.
       - Chờ gửi mã mới và quét Hotmail lần 2 (tối đa 10 lần tiếp theo).
    5. Nếu vẫn không có mã: Trả về False (báo lỗi).
    6. Nếu có mã: Nhập mã vào ô và bấm 'Continue'.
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

    # BƯỚC 0: Chủ động nhấn 'Get a new code' ngay từ đầu để chắc chắn Facebook gửi mã mới về hòm thư
    resend_btn = email_modal.get("resend_el")
    if resend_btn:
        print(f"[Thread-{flow_type}] 👉 Chủ động nhấn 'Get a new code' đầu tiên để chắc chắn kích hoạt gửi mã mới nhất về hòm thư...")
        click_bloks_button(driver, resend_btn, name="Get a new code (initial)")
        time.sleep(3)
    else:
        print(f"[Thread-{flow_type}] ℹ️ Không phát hiện nút 'Get a new code' ban đầu (mã đã tự động gửi), tiến hành kiểm tra Hotmail...")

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
