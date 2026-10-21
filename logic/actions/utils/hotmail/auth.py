import time
import os
import sys
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
LOGIC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "../../.."))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "../../../.."))

for p in (LOGIC_DIR, PROJECT_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from utils.helpers import type_human_like

try:
    from .session import is_in_mailbox
except ImportError:
    from session import is_in_mailbox


def login_hotmail_account(driver, email, password, flow_type, email_input=None):
    """
    Xử lý toàn bộ quy trình đăng nhập Hotmail/Outlook:
    1. Nhập email & bấm Next
    2. Chờ ô mật khẩu, xử lý 'Use your password' nếu có, nhập mật khẩu & bấm Next
    3. Xử lý các màn hình phụ sau đăng nhập:
       - 'Almost there' (xác minh) -> Bấm quay lại 2 lần
       - 'Stay signed in?' -> Bấm Yes
       - 'We're updating our terms' -> Bấm Next
    """
    try:
        # Nếu chưa có ô email_input từ trước, chờ xuất hiện
        if not email_input:
            print(f"[Thread-{flow_type}] Đang chờ ô nhập email (id='i0116')...")
            email_input = WebDriverWait(driver, 15).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "input#i0116, input[name='loginfmt'], input[type='email']"))
            )

        email_input.click()
        time.sleep(0.5)
        email_input.clear()
        time.sleep(0.3)
        type_human_like(driver, email, element=email_input)
        time.sleep(0.3)

        # Kích hoạt sự kiện input & change để Knockout / React nhận diện giá trị
        driver.execute_script(
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
            "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
            email_input
        )
        print(f"[Thread-{flow_type}] ✅ Đã nhập email '{email}' vào ô input i0116 thành công.")

        # Chờ và nhấn nút Next (id='idSIButton9')
        time.sleep(0.5)
        print(f"[Thread-{flow_type}] Đang chờ và nhấn nút Next (id='idSIButton9')...")
        try:
            next_btn = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "input#idSIButton9, button#idSIButton9, input[type='submit']"))
            )
            time.sleep(0.5)
            try:
                next_btn.click()
            except Exception:
                driver.execute_script("arguments[0].click();", next_btn)
            print(f"[Thread-{flow_type}] ✅ Đã nhấn nút Next (idSIButton9).")
        except Exception as e_next:
            print(f"[Thread-{flow_type}] ⚠️ Thử nhấn Enter trên ô email thay thế: {e_next}")
            email_input.send_keys(Keys.ENTER)

        # --- Bước 2: Chờ tối đa 60s để nhập mật khẩu hoặc vào thẳng hòm thư ---
        print(f"[Thread-{flow_type}] Đang chờ bước nhập mật khẩu (tối đa 60s) hoặc vào thẳng mail...")
        start_pass_wait = time.time()
        pass_input = None
        already_in_mailbox = False

        while time.time() - start_pass_wait < 60:
            # Kiểm tra nếu sau khi nhấn Next đã chuyển hướng vào thẳng hòm thư
            if is_in_mailbox(driver):
                print(f"[Thread-{flow_type}] 🚀 Đã chuyển hướng vào thẳng hòm thư Outlook (bỏ qua mật khẩu)! URL: {driver.current_url}")
                already_in_mailbox = True
                break

            # 1. Kiểm tra nếu có tùy chọn 'Use your password' thì click
            use_pass_btns = driver.find_elements(
                By.XPATH,
                "//*[(self::span or self::div or self::button or self::a) and "
                "(@role='button' or @tabindex='0' or self::button or self::a) and "
                "(contains(text(), 'Use your password') or contains(text(), 'use your password') or "
                "contains(text(), 'Usar contraseña') or contains(text(), 'Sử dụng mật khẩu'))]"
            )
            if use_pass_btns:
                for btn in use_pass_btns:
                    try:
                        if btn.is_displayed():
                            print(f"[Thread-{flow_type}] 👆 Phát hiện 'Use your password', đang bấm chọn...")
                            time.sleep(random.uniform(1.0, 2.0))
                            try:
                                btn.click()
                            except Exception:
                                driver.execute_script("arguments[0].click();", btn)
                            time.sleep(random.uniform(1.5, 2.5))
                            break
                    except Exception:
                        pass

            # 2. Tìm kiếm ô nhập mật khẩu
            pass_elements = driver.find_elements(
                By.CSS_SELECTOR,
                "input#passwordEntry, input#i0118, input[name='passwd'], input[type='password']"
            )
            visible_pass = [el for el in pass_elements if el.is_displayed()]
            if visible_pass:
                pass_input = visible_pass[0]
                break

            time.sleep(1)

        if already_in_mailbox:
            print(f"[Thread-{flow_type}] ✅ Đã trong hòm thư Outlook, bỏ qua bước nhập mật khẩu.")
            return True
        elif pass_input:
            print(f"[Thread-{flow_type}] ✅ Đã thấy ô nhập mật khẩu.")
            # Delay ngẫu nhiên giữa các thao tác như người thật
            time.sleep(random.uniform(1.2, 2.5))
            try:
                pass_input.click()
            except Exception:
                driver.execute_script("arguments[0].focus();", pass_input)

            time.sleep(random.uniform(0.5, 1.0))
            pass_input.clear()
            time.sleep(random.uniform(0.3, 0.7))

            print(f"[Thread-{flow_type}] Đang gõ mật khẩu từ từ...")
            type_human_like(driver, password, element=pass_input)
            time.sleep(random.uniform(0.5, 1.0))

            # Kích hoạt sự kiện input & change
            driver.execute_script(
                "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
                "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
                pass_input
            )

            # Delay trước khi bấm Next
            time.sleep(random.uniform(1.5, 2.5))
            print(f"[Thread-{flow_type}] Đang tìm và nhấn nút Next sau khi nhập mật khẩu...")
            submit_btns = driver.find_elements(
                By.CSS_SELECTOR,
                "button[data-testid='primaryButton'], input#idSIButton9, button#idSIButton9, button[type='submit'], input[type='submit']"
            )
            visible_submit = [b for b in submit_btns if b.is_displayed()]
            if visible_submit:
                sub_btn = visible_submit[0]
                try:
                    sub_btn.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", sub_btn)
                print(f"[Thread-{flow_type}] ✅ Đã nhấn nút Next / Submit mật khẩu.")
            else:
                print(f"[Thread-{flow_type}] ⚠️ Gửi phím ENTER vào ô mật khẩu thay thế.")
                pass_input.send_keys(Keys.ENTER)

            time.sleep(random.uniform(2.0, 3.5))

            # --- Bước 3: Xử lý các màn hình sau khi đăng nhập (Next điều khoản, Almost there, Stay signed in) ---
            print(f"[Thread-{flow_type}] Đang theo dõi các màn hình tiếp theo (điều khoản, xác minh, Stay signed in)...")
            start_after_pass_wait = time.time()
            almost_there_handled = False

            while time.time() - start_after_pass_wait < 60:
                curr_url = (driver.current_url or "").lower()
                if "outlook.office.com/mail" in curr_url or "outlook.live.com/mail" in curr_url:
                    print(f"[Thread-{flow_type}] 🚀 Đã vào hòm thư Outlook!")
                    return True

                # 1. Kiểm tra màn hình xác minh 'Almost there' -> quay lại trình duyệt 2 lần
                almost_there_els = driver.find_elements(
                    By.XPATH,
                    "//*[(self::h1 or self::span or self::div) and "
                    "(contains(text(), 'Almost there') or contains(text(), 'Just one more step to verify') or contains(text(), 'Send a code to'))]"
                )
                visible_almost_there = [el for el in almost_there_els if el.is_displayed()]
                if not almost_there_handled and visible_almost_there:
                    print(f"[Thread-{flow_type}] ⚠️ Phát hiện màn hình 'Almost there' (xác minh). Đang bấm quay lại trình duyệt 2 lần...")
                    time.sleep(random.uniform(1.2, 2.0))
                    driver.back()
                    print(f"[Thread-{flow_type}] ⬅️ Đã bấm Back lần 1.")
                    time.sleep(random.uniform(2.0, 3.0))
                    driver.back()
                    print(f"[Thread-{flow_type}] ⬅️ Đã bấm Back lần 2.")
                    almost_there_handled = True
                    time.sleep(random.uniform(2.5, 3.5))
                    continue

                # 2. Kiểm tra màn hình 'Stay signed in?' -> nhấn Yes
                stay_signed_in_els = driver.find_elements(
                    By.XPATH,
                    "//*[(self::h1 or self::div or self::span) and "
                    "(contains(text(), 'Stay signed in?') or contains(text(), '¿Mantener la sesión iniciada?'))]"
                )
                visible_stay = [el for el in stay_signed_in_els if el.is_displayed()]
                if visible_stay:
                    print(f"[Thread-{flow_type}] 👆 Phát hiện màn hình 'Stay signed in?'. Đang tìm và nhấn nút Yes...")
                    time.sleep(random.uniform(1.0, 2.0))
                    yes_btns = driver.find_elements(
                        By.CSS_SELECTOR,
                        "button[data-testid='primaryButton'], input#idSIButton9, button#idSIButton9"
                    )
                    visible_yes = [b for b in yes_btns if b.is_displayed()]
                    if visible_yes:
                        yes_btn = visible_yes[0]
                        try:
                            yes_btn.click()
                        except Exception:
                            driver.execute_script("arguments[0].click();", yes_btn)
                        print(f"[Thread-{flow_type}] ✅ Đã nhấn nút Yes (Stay signed in).")
                        time.sleep(random.uniform(2.5, 4.0))
                        continue

                # 3. Kiểm tra nút Next (ví dụ: màn hình cập nhật điều khoản 'We're updating our terms')
                terms_btns = driver.find_elements(
                    By.CSS_SELECTOR,
                    "button[data-testid='primaryButton'], input#idSIButton9, button#idSIButton9, input#iNext, button#iNext, button[type='submit']"
                )
                visible_terms_btns = [b for b in terms_btns if b.is_displayed()]
                if visible_terms_btns:
                    btn = visible_terms_btns[0]
                    btn_text = btn.text.strip() or btn.get_attribute("value") or "Next"
                    if btn_text.lower() not in ["no", "cancel", "hủy"]:
                        print(f"[Thread-{flow_type}] 👆 Phát hiện nút Next ('{btn_text}'), đang bấm...")
                        time.sleep(random.uniform(1.0, 2.0))
                        try:
                            btn.click()
                        except Exception:
                            driver.execute_script("arguments[0].click();", btn)
                        print(f"[Thread-{flow_type}] ✅ Đã nhấn nút '{btn_text}'.")
                        time.sleep(random.uniform(2.0, 3.5))
                        continue

                time.sleep(1.5)
            else:
                print(f"[Thread-{flow_type}] ℹ️ Kết thúc theo dõi các màn hình phụ.")

            return True

        else:
            print(f"[Thread-{flow_type}] ❌ Hết 60s không tìm thấy ô nhập mật khẩu.")
            return False

    except Exception as e:
        print(f"[Thread-{flow_type}] ❌ Lỗi trong quá trình đăng nhập: {e}")
        return False
