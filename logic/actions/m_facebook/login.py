import time
import os
import random
import json
import importlib.util
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from .doingonnguviet import change_language_to_vietnamese

def check_is_logged_in(driver, uid):
    """
    Kiểm tra tài khoản đã đăng nhập hay chưa trên m.facebook.com:
    - Kiểm tra cookie c_user
    - Kiểm tra các phần tử UI của người dùng đã đăng nhập (/me, menu, feed, search)
    - Kiểm tra sự xuất hiện của form login
    - Kiểm tra page_source
    """
    try:
        # 1. Kiểm tra cookie c_user trong trình duyệt
        cookies = driver.get_cookies()
        for c in cookies:
            if c.get("name") == "c_user":
                val = str(c.get("value", "")).strip()
                if val and (str(uid) in val or val.isdigit()):
                    return True

        # 2. Kiểm tra các phần tử đặc trưng khi đã đăng nhập
        logged_in_selectors = [
            "//a[contains(@href, '/me') or contains(@href, 'profile.php')]",
            "//*[@aria-label='Menu' or @aria-label='Trang chủ' or @aria-label='Home' or @aria-label='Thông báo']",
            "//*[@data-sigil='m-feed-root' or @data-sigil='m-timeline-feed']",
            "//input[@placeholder='Tìm kiếm' or contains(@placeholder, 'Search')]",
        ]
        for sel in logged_in_selectors:
            if driver.find_elements(By.XPATH, sel):
                return True

        # 3. Kiểm tra nếu có form login đang hiện rõ
        login_els = (
            driver.find_elements(By.ID, "m_login_email") 
            or driver.find_elements(By.NAME, "email")
            or driver.find_elements(By.XPATH, "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập']")
        )
        if login_els:
            return False

        # 4. Kiểm tra page_source
        ps = driver.page_source
        if f'"userID":"{uid}"' in ps or f'"ACCOUNT_ID":"{uid}"' in ps or (uid and f'c_user={uid}' in ps):
            return True

        # 5. Nếu URL là trang feed/home và không chứa 'login'
        curr_url = (driver.current_url or "").lower()
        if "login" not in curr_url and "facebook.com" in curr_url:
            if any(k in ps for k in ["logout", "Đăng xuất", "Log Out", "feed", "stories"]):
                return True

    except Exception:
        pass
    return False


def ensure_m_facebook_logged_in(driver, uid, password="", cookie_str="", fa2_secret="", flow_type="0"):
    """
    Tích hợp quy trình đăng nhập trên m.facebook.com:
    1. Mở https://m.facebook.com/
    2. Kiểm tra xem profile đã có sẵn phiên đăng nhập hay chưa.
    3. Nếu chưa, thử nạp Cookie (nếu có).
    4. Nếu Cookie thất bại, chuyển sang đăng nhập bằng UID / Mật khẩu (kèm 2FA nếu có).
    5. Sau khi đăng nhập thành công, gọi module đổi ngôn ngữ tiếng Việt (doingonnguviet).
    Trả về True nếu đăng nhập thành công, False nếu thất bại.
    """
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
    while time.time() - start_check < 8:
        time.sleep(2)
        if check_is_logged_in(driver, uid):
            logged_in = True
            break
        if driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email"):
            break

    # Nếu đã có sẵn trạng thái login thì BỎ QUA toàn bộ bước login
    if logged_in:
        print(f"[Thread-{flow_type}] [{uid}] ✅ Trình duyệt đã có sẵn phiên đăng nhập (bỏ qua bước login)!")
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
                    print(f"[Thread-{flow_type}] [{uid}] Trình duyệt đã login từ trước. Đang lấy và cập nhật cookie mới vào accounts.json...")
                    update_account_cookie(uid, cookie_str_new)
                    print(f"[Thread-{flow_type}] [{uid}] Đã cập nhật cookie thành công!")
        except Exception as e:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi lấy hoặc lưu cookie: {e}")
    else:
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
            time.sleep(5)
            logged_in = check_is_logged_in(driver, uid)

        if logged_in:
            print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập bằng Cookie thành công!")
        else:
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
                # Nhập UID / Email
                email_el = email_inputs[0]
                email_el.clear()
                email_el.send_keys(uid)
                time.sleep(1)

                # Nhập Password
                pass_inputs = driver.find_elements(By.ID, "m_login_password") or driver.find_elements(By.NAME, "pass")
                pass_el = None
                if pass_inputs:
                    pass_el = pass_inputs[0]
                    pass_el.clear()
                    pass_el.send_keys(password)
                    time.sleep(1)

                # Click nút Log in
                login_buttons = (
                    driver.find_elements(By.XPATH, "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập']")
                    or driver.find_elements(By.XPATH, "//*[@role='button'][.//*[text()='Log in' or text()='Đăng nhập']]")
                    or driver.find_elements(By.NAME, "login")
                    or driver.find_elements(By.XPATH, "//button[@type='submit']")
                )

                if login_buttons:
                    login_btn = login_buttons[0]
                    try:
                        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", login_btn)
                        time.sleep(1)
                        login_btn.click()
                    except Exception:
                        driver.execute_script("arguments[0].click();", login_btn)
                elif pass_el:
                    pass_el.send_keys(Keys.ENTER)

                # Kiểm tra xem có yêu cầu 2FA không
                time.sleep(3)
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
                        print(f"[Thread-{flow_type}] [{uid}] Phát hiện 2FA, lấy mã OTP: {otp_code}")
                        otp_el = otp_inputs[0]
                        otp_el.clear()
                        otp_el.send_keys(otp_code)
                        time.sleep(1)
                        
                        submit_otp = (
                            driver.find_elements(By.XPATH, "//*[@role='button'][contains(., 'Gửi') or contains(., 'Submit') or contains(., 'Tiếp tục') or contains(., 'Continue')]")
                            or driver.find_elements(By.XPATH, "//button[@type='submit']")
                        )
                        if submit_otp:
                            submit_otp[0].click()
                        else:
                            otp_el.send_keys(Keys.ENTER)
                    except Exception as e_2fa:
                        print(f"[Thread-{flow_type}] [{uid}] Lỗi xử lý 2FA: {e_2fa}")

                # Chờ xem đăng nhập thành công hay không (tối đa 30s)
                start_login_wait = time.time()
                while time.time() - start_login_wait < 30:
                    time.sleep(2)
                    if check_is_logged_in(driver, uid):
                        logged_in = True
                        break
                if logged_in:
                    print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập bằng UID và Mật khẩu thành công!")
                else:
                    print(f"[Thread-{flow_type}] [{uid}] ⚠️ Đang ở bước xác minh (2FA/Checkpoint) hoặc chưa thể hoàn tất login.")

    # Khi vào trang chủ thành công (ở cả 3 trường hợp: sẵn có, cookie, hoặc uid/pass)
    if logged_in:
        try:
            change_language_to_vietnamese(driver, flow_type=flow_type)
        except Exception as e_lang:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi đổi ngôn ngữ: {e_lang}")
        return True
    else:
        return False
