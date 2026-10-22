import time
import re
from selenium.webdriver.common.by import By

from actions.m_facebook.login.clicker import click_bloks_button
from actions.m_facebook.login.email_otp import (
    find_email_otp_modal_elements,
    handle_email_otp_flow,
)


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
