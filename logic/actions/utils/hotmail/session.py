import time
import random
from selenium.webdriver.common.by import By


def is_in_mailbox(driver):
    """
    Kiểm tra xem đã thực sự vào giao diện hòm thư Outlook hay chưa
    (tránh false-positive khi đang redirect hoặc lag mạng).
    """
    curr_url = (driver.current_url or "").lower()
    if "login.live.com" in curr_url or "login.microsoftonline.com" in curr_url:
        return False

    if "outlook.live.com/mail" in curr_url or "outlook.office.com/mail" in curr_url:
        # Nếu vẫn còn ô nhập email hoặc mật khẩu thì chắc chắn chưa vào hòm thư
        login_inputs = driver.find_elements(
            By.CSS_SELECTOR,
            "input#i0116, input#i0118, input[type='email'], input[name='passwd'], input[type='password']"
        )
        if any(inp.is_displayed() for inp in login_inputs):
            return False

        # Kiểm tra xem có dấu hiệu của giao diện hòm thư hoặc popup của Outlook không
        mailbox_elements = driver.find_elements(
            By.CSS_SELECTOR,
            "#MailList, div[data-app-section='MessageList'], div[data-app-section='NavigationPane'], #MainModule, div[role='listbox'], #ReadingPaneContainerId, .fui-DialogContent"
        )
        if any(el.is_displayed() for el in mailbox_elements):
            return True

    return False


def wait_for_login_or_mailbox(driver, flow_type, timeout=20):
    """
    Chờ và kiểm tra trạng thái sau khi mở URL:
    - Nếu có ô nhập email (i0116) hoặc chuyển sang login.live.com -> Chưa đăng nhập (False, email_el).
    - Nếu đã tải xong hòm thư (có MailList, NavigationPane, v.v.) -> Đã đăng nhập (True, None).
    Có delay kiểm tra từng chu kỳ để tránh tình trạng mạng lag / trang chưa kịp redirect.
    """
    print(f"[Thread-{flow_type}] ⏳ Đang kiểm tra trạng thái phiên đăng nhập (chờ tối đa {timeout}s đề phòng mạng lag/redirect chậm)...")
    start_time = time.time()

    # Delay ban đầu 2.5s để trang bắt đầu tải và kích hoạt chuyển hướng nếu có
    time.sleep(random.uniform(2.5, 3.5))

    while time.time() - start_time < timeout:
        curr_url = (driver.current_url or "").lower()

        # 1. Kiểm tra xem đã có ô nhập email i0116 chưa
        email_inputs = driver.find_elements(By.CSS_SELECTOR, "input#i0116, input[name='loginfmt'], input[type='email']")
        visible_email = [el for el in email_inputs if el.is_displayed()]
        if visible_email:
            print(f"[Thread-{flow_type}] 🔑 Phát hiện trang đăng nhập Microsoft (thấy ô nhập email).")
            return False, visible_email[0]

        # 2. Kiểm tra nếu URL đã chuyển sang trang đăng nhập Microsoft
        if "login.live.com" in curr_url or "login.microsoftonline.com" in curr_url:
            print(f"[Thread-{flow_type}] 🔑 Đang ở trang đăng nhập Microsoft ({curr_url}).")
            return False, None

        # 3. Kiểm tra nếu đã thực sự xuất hiện các thành phần giao diện hòm thư
        mailbox_elements = driver.find_elements(
            By.CSS_SELECTOR,
            "#MailList, div[data-app-section='MessageList'], div[data-app-section='NavigationPane'], #MainModule, div[role='listbox'], .fui-DialogContent"
        )
        if any(el.is_displayed() for el in mailbox_elements):
            print(f"[Thread-{flow_type}] 🚀 Đã xác nhận vào hòm thư Outlook thành công! URL: {driver.current_url}")
            return True, None

        time.sleep(1.5)

    # Nếu hết timeout mà URL vẫn là outlook/mail và không thấy ô login nào
    if is_in_mailbox(driver):
        print(f"[Thread-{flow_type}] 🚀 Đã xác nhận trong hòm thư Outlook! URL: {driver.current_url}")
        return True, None

    print(f"[Thread-{flow_type}] ℹ️ Hết {timeout}s chờ, chuyển sang bước tìm ô đăng nhập.")
    return False, None


def handle_mailbox_popups(driver, flow_type, timeout=15):
    """
    Kiểm tra và xử lý các modal xuất hiện khi vừa vào trang chủ Outlook
    (ví dụ: modal chọn thiết kế Banner 'Elegir el diseño de Outlook').
    """
    print(f"[Thread-{flow_type}] Đang kiểm tra modal/popup trên trang chủ Outlook (tối đa {timeout}s)...")
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            # Kiểm tra modal 'Elegir el diseño de Outlook' có nút 'Banner'
            banner_btns = driver.find_elements(
                By.XPATH,
                "//div[contains(@class, 'fui-DialogContent') or contains(@class, 'fui-Dialog')]//button[normalize-space(text())='Banner' or contains(., 'Banner')]"
                " | //button[(self::button or @role='button') and normalize-space(text())='Banner']"
            )
            visible_banners = [b for b in banner_btns if b.is_displayed()]
            if visible_banners:
                btn = visible_banners[0]
                print(f"[Thread-{flow_type}] 👆 Phát hiện modal chọn thiết kế Outlook ('Elegir el diseño de Outlook'), đang nhấn nút 'Banner'...")
                time.sleep(random.uniform(1.0, 1.8))
                try:
                    btn.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", btn)
                print(f"[Thread-{flow_type}] ✅ Đã nhấn nút 'Banner'.")
                time.sleep(random.uniform(1.5, 2.5))
                break
        except Exception:
            pass

        time.sleep(1.5)
