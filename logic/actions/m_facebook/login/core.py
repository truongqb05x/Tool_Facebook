import os
import json
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from utils.helpers import type_human_like
from actions.m_facebook.doingonnguviet import change_language_to_vietnamese
from utils.funcapcha import (
    solve_facebook_funcaptcha,
    is_facebook_security_checkpoint,
)
from actions.m_facebook.login.clicker import click_bloks_button
from actions.m_facebook.login.email_otp import (
    find_email_otp_modal_elements,
    handle_email_otp_flow,
)
from actions.m_facebook.login.other_device import (
    find_check_other_device_modal,
    handle_check_other_device_flow,
)
from actions.m_facebook.login.automated_modal import (
    handle_save_device_flow,
    is_automated_or_checkpoint_url,
    is_save_device_url,
)
from actions.m_facebook.login.detector import (
    check_is_wrong_credentials_modal,
    check_is_logged_in,
    check_has_login_form,
    find_saved_avatar,
    find_continue_button,
    find_password_input,
)


def load_app_settings():
    """Đọc cấu hình từ settings.json."""
    candidate_paths = [
        "settings.json",
        os.path.join(os.getcwd(), "settings.json"),
        os.path.join(os.path.dirname(os.getcwd()), "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "settings.json"),
    ]
    for p in candidate_paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
def get_account_credentials_by_uid(uid):
    """Tìm password, fa2, email, email_password từ accounts.json nếu thiếu."""
    password, fa2_secret, email, email_password = "", "", "", ""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        "accounts.json",
        os.path.join(os.getcwd(), "accounts.json"),
        os.path.join(os.path.dirname(os.getcwd()), "accounts.json"),
        os.path.join(base_dir, "accounts.json"),
        os.path.join(os.path.dirname(base_dir), "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(base_dir)), "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(base_dir))), "accounts.json"),
        os.path.join(os.getcwd(), "bin", "Debug", "net9.0-windows", "accounts.json"),
        os.path.join(os.getcwd(), "bin", "Release", "net9.0-windows", "accounts.json"),
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    acc_data = json.load(f)
                    accounts = acc_data.get("Accounts", []) if isinstance(acc_data, dict) else (acc_data if isinstance(acc_data, list) else [])
                    for acc in accounts:
                        acc_uid = str(acc.get("Uid") or acc.get("uid") or acc.get("UserName") or "").strip()
                        if acc_uid == str(uid).strip():
                            password = str(acc.get("Password") or acc.get("password") or acc.get("Pass") or "").strip()
                            fa2_secret = str(acc.get("TwoFA") or acc.get("twoFA") or "").strip()
                            email = str(acc.get("Email") or acc.get("email") or "").strip()
                            email_password = str(acc.get("PassEmail") or acc.get("passEmail") or acc.get("EmailPassword") or "").strip()
                            return password, fa2_secret, email, email_password
            except Exception:
                pass
    return password, fa2_secret, email, email_password


def relogin_via_desktop_www(driver, uid, password="", fa2_secret="", email="", email_password="", account_line="", flow_type="0", task_config=None, return_url="https://m.facebook.com/") -> bool:
    """
    Quy trình đăng nhập lại qua Facebook Desktop (WWW) và khôi phục về Mobile:
    1. Lưu lại User-Agent Mobile ban đầu.
    2. Đổi User-Agent sang Chrome Desktop (WWW).
    3. Điều hướng tới https://www.facebook.com/ và gọi login_with_credentials từ actions.utils.login.
    4. Nếu login www thành công:
       - Cập nhật cookie mới vào accounts.json nếu bật getCookieOnLogin.
       - Khôi phục lại User-Agent Mobile.
       - Điều hướng về return_url (m.facebook.com hoặc trang nhóm m.facebook).
       - Trả về True.
    5. Nếu thất bại -> Trả về False.
    """
    # Nếu thiếu password hoặc fa2_secret, tra cứu tự động từ accounts.json
    if not password or not fa2_secret:
        f_pass, f_fa2, f_email, f_email_pass = get_account_credentials_by_uid(uid)
        if not password and f_pass:
            password = f_pass
        if not fa2_secret and f_fa2:
            fa2_secret = f_fa2
        if not email and f_email:
            email = f_email
        if not email_password and f_email_pass:
            email_password = f_email_pass

    # 1. Lưu lại User-Agent Mobile ban đầu
    original_ua = None
    try:
        original_ua = driver.execute_script("return navigator.userAgent;")
    except Exception:
        pass

    try:
        from utils.driver_utils import DEFAULT_DESKTOP_UA, load_user_agents
        from actions.utils.login import login_with_credentials, is_get_cookie_on_login_enabled

        desktop_uas = load_user_agents(is_mobile=False)
        desktop_ua = desktop_uas[0] if desktop_uas else DEFAULT_DESKTOP_UA
        try:
            driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": desktop_ua})
            print(f"[Thread-{flow_type}] [{uid}] 🌐 Đã đặt User-Agent Chrome WWW: {desktop_ua[:50]}...")
        except Exception as e_ua:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi đặt User-Agent Desktop: {e_ua}")

        driver.get("https://www.facebook.com/")
        time.sleep(3)

        login_res = login_with_credentials(
            driver=driver,
            username=uid,
            password=password,
            fa2_secret=fa2_secret,
            email=email,
            email_password=email_password,
            account_line=account_line,
            flow_type=flow_type
        )

        if login_res and login_res not in ["BLOCKED_LOGIN", "INVALID_REQUEST"]:
            print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập www.facebook.com thành công!")
            try:
                if is_get_cookie_on_login_enabled(task_config):
                    cookies = driver.get_cookies()
                    cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                    if 'c_user' in cookie_dict:
                        from utils.file_utils import update_account_cookie
                        new_c_str = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
                        update_account_cookie(uid, new_c_str)
                        print(f"[Thread-{flow_type}] [{uid}] Đã cập nhật cookie mới sau khi login www!")
            except Exception:
                pass

            # Khôi phục lại User-Agent Mobile
            try:
                target_mobile_ua = original_ua
                if not target_mobile_ua or "Mobile" not in target_mobile_ua:
                    m_uas = load_user_agents(is_mobile=True)
                    target_mobile_ua = m_uas[0] if m_uas else "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"

                driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": target_mobile_ua})
                print(f"[Thread-{flow_type}] [{uid}] 📱 Đã khôi phục lại User-Agent Mobile...")
            except Exception as e_mua:
                print(f"[Thread-{flow_type}] [{uid}] Lỗi khôi phục Mobile UA: {e_mua}")

            target_url = return_url or "https://m.facebook.com/"
            print(f"[Thread-{flow_type}] [{uid}] 🌐 Đang quay lại URL m.facebook: {target_url}")
            driver.get(target_url)
            time.sleep(3)

            return True
        else:
            print(f"[Thread-{flow_type}] [{uid}] ❌ Đăng nhập www.facebook.com thất bại (Kết quả: {login_res})!")
            return False
    except Exception as e_desktop_login:
        print(f"[Thread-{flow_type}] [{uid}] ❌ Lỗi khi chuyển sang login www: {e_desktop_login}")
        return False


def ensure_m_facebook_logged_in(driver, uid, password="", cookie_str="", fa2_secret="", email="", email_password="", account_line="", flow_type="0", login_method=None, task_config=None):
    """
    Tích hợp quy trình đăng nhập toàn diện trên m.facebook.com tuân thủ thiết lập (SettingsWindow.xaml):
      - 0: Username/Password
      - 1: Cookie
      - 2: Tự động (Cookie -> Pass)
    """
    settings = load_app_settings()
    if login_method is None and task_config:
        login_method = task_config.get("loginMethod", task_config.get("LoginMethod", None))
    if login_method is None:
        login_method = settings.get("loginMethod", settings.get("LoginMethod", 2))
    try:
        login_method = int(login_method)
    except Exception:
        login_method = 2

    method_names = {
        0: "Username/Password",
        1: "Cookie",
        2: "Tự động (Cookie -> Pass)"
    }

    # Trích xuất dữ liệu từ account_line nếu các tham số chưa được truyền riêng
    if account_line:
        parts = account_line.split("|")
        if not password and len(parts) > 1:
            password = parts[1].strip()
        for idx, part in enumerate(parts):
            p = part.strip()
            if not cookie_str and ("c_user=" in p or "sb=" in p or "datr=" in p or ";" in p):
                cookie_str = p
            elif not fa2_secret and idx >= 2 and p.isalnum() and len(p) >= 10 and "@" not in p:
                fa2_secret = p
            elif not email and "@" in p and "." in p:
                email = p
                if not email_password and idx + 1 < len(parts):
                    email_password = parts[idx + 1].strip()

    # BẮT BUỘC: Nếu chọn phương thức 0 (Username/Password), tuyệt đối không dùng cookie
    if login_method == 0:
        cookie_str = ""

    # Tách cookie thành danh sách dict nếu có
    actual_cookies = []
    if cookie_str and login_method != 0:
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

    # 1. Lưu lại User-Agent Mobile ban đầu
    original_ua = None
    try:
        original_ua = driver.execute_script("return navigator.userAgent;")
    except Exception:
        pass

    # 2. Đổi User-Agent sang Chrome Desktop WWW để thực hiện toàn bộ quy trình login
    from utils.driver_utils import DEFAULT_DESKTOP_UA, load_user_agents
    from actions.utils.login import is_get_cookie_on_login_enabled, login_with_credentials

    desktop_uas = load_user_agents(is_mobile=False)
    desktop_ua = desktop_uas[0] if desktop_uas else DEFAULT_DESKTOP_UA
    try:
        driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": desktop_ua})
        print(f"[Thread-{flow_type}] [{uid}] 🌐 Đã đặt User-Agent Chrome WWW để đăng nhập/kiểm tra phiên...")
    except Exception as e_ua:
        print(f"[Thread-{flow_type}] [{uid}] Lỗi đặt User-Agent Desktop: {e_ua}")

    # 3. Điều hướng tới Facebook Desktop (www.facebook.com)
    driver.get("https://www.facebook.com/")
    time.sleep(3)

    # Kiểm tra xem profile trình duyệt đã đăng nhập sẵn trên www chưa
    logged_in = False
    curr_u = (driver.current_url or "").lower()
    cookies = driver.get_cookies()
    cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
    if 'c_user' in cookie_dict and "login" not in curr_u and "checkpoint" not in curr_u:
        print(f"[Thread-{flow_type}] [{uid}] ℹ️ Đã có sẵn phiên đăng nhập trên Facebook Desktop (c_user={cookie_dict['c_user']}).")
        logged_in = True

    # 4. Nếu chưa có sẵn phiên đăng nhập -> Thực hiện đăng nhập trên WWW
    if not logged_in:
        # 4.1. Thử đăng nhập bằng Cookie nếu chọn Cookie (1) hoặc Tự động (2)
        if login_method in (1, 2):
            if actual_cookies:
                print(f"[Thread-{flow_type}] [{uid}] 🍪 Đang nạp Cookie vào www.facebook.com...")
                expiry_time = int(time.time()) + (365 * 24 * 3600)
                for c in actual_cookies:
                    try:
                        c["expiry"] = expiry_time
                        driver.add_cookie(c)
                    except Exception:
                        pass
                driver.refresh()
                time.sleep(3)
                curr_u = (driver.current_url or "").lower()
                cookies = driver.get_cookies()
                cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                if 'c_user' in cookie_dict and "login" not in curr_u and "checkpoint" not in curr_u:
                    logged_in = True
                    print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập bằng Cookie trên www.facebook.com thành công!")
                else:
                    print(f"[Thread-{flow_type}] [{uid}] ⚠️ Đăng nhập bằng Cookie trên www thất bại.")
                    if login_method == 1:
                        print(f"[Thread-{flow_type}] [{uid}] ❌ Đã chọn phương thức 'Cookie' nhưng Cookie không hợp lệ hoặc hết hạn.")
                        return False
                    else:
                        print(f"[Thread-{flow_type}] [{uid}] Chuyển sang Username/Password trên www (Chế độ Tự động)...")
            else:
                if login_method == 1:
                    print(f"[Thread-{flow_type}] [{uid}] ❌ Đã chọn phương thức 'Cookie' nhưng không tìm thấy cookie cho tài khoản này.")
                    return False
                else:
                    print(f"[Thread-{flow_type}] [{uid}] ⚠️ Không tìm thấy cookie, chuyển sang Username/Password trên www...")

        # 4.2. Đăng nhập bằng Username/Password qua actions/utils/login.py trên WWW
        if not logged_in:
            print(f"[Thread-{flow_type}] [{uid}] 🌐 Đang đăng nhập Username/Password trên www.facebook.com...")
            if not password or not fa2_secret:
                f_pass, f_fa2, f_email, f_email_pass = get_account_credentials_by_uid(uid)
                if not password and f_pass:
                    password = f_pass
                if not fa2_secret and f_fa2:
                    fa2_secret = f_fa2
                if not email and f_email:
                    email = f_email
                if not email_password and f_email_pass:
                    email_password = f_email_pass

            login_res = login_with_credentials(
                driver=driver,
                username=uid,
                password=password,
                fa2_secret=fa2_secret,
                email=email,
                email_password=email_password,
                account_line=account_line,
                flow_type=flow_type
            )
            if login_res and login_res not in ["BLOCKED_LOGIN", "INVALID_REQUEST"]:
                print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập Username/Password trên www.facebook.com thành công!")
                logged_in = True
            else:
                print(f"[Thread-{flow_type}] [{uid}] ❌ Đăng nhập Username/Password qua www thất bại (Kết quả: {login_res})!")
                return False

    # 5. KHI ĐÃ ĐĂNG NHẬP THÀNH CÔNG TRÊN WWW
    if logged_in:
        # Cập nhật cookie nếu có bật setting
        try:
            if is_get_cookie_on_login_enabled(task_config):
                cookies = driver.get_cookies()
                cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                if 'c_user' in cookie_dict:
                    cookie_str_new = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
                    from utils.file_utils import update_account_cookie
                    update_account_cookie(uid, cookie_str_new)
                    print(f"[Thread-{flow_type}] [{uid}] Đã cập nhật cookie thành công!")
        except Exception as e:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi lưu cookie: {e}")

        # Khôi phục lại User-Agent Mobile
        try:
            target_mobile_ua = original_ua
            if not target_mobile_ua or "Mobile" not in target_mobile_ua:
                m_uas = load_user_agents(is_mobile=True)
                target_mobile_ua = m_uas[0] if m_uas else "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"

            driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": target_mobile_ua})
            print(f"[Thread-{flow_type}] [{uid}] 📱 Đã khôi phục lại User-Agent Mobile...")
        except Exception as e_mua:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khôi phục Mobile UA: {e_mua}")

        # Điều hướng sang m.facebook.com
        print(f"[Thread-{flow_type}] [{uid}] 🌐 Đang chuyển sang m.facebook.com...")
        driver.get("https://m.facebook.com/")
        time.sleep(3)

        # Ưu tiên kiểm tra và xử lý modal cảnh báo / checkpoint Dismiss trước khi đổi ngôn ngữ (nếu URL thỏa mãn)
        try:
            curr_u = (driver.current_url or "").lower()
            if is_automated_or_checkpoint_url(curr_u) or is_save_device_url(curr_u):
                print(f"[Thread-{flow_type}] [{uid}] 🛡️ [ƯU TIÊN] Phát hiện URL cảnh báo ({curr_u}) trước khi đổi ngôn ngữ. Đang xử lý Dismiss / checkpoint...")
                handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
                time.sleep(1)
        except Exception as e_dis:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi kiểm tra modal dismiss: {e_dis}")

        # Đổi ngôn ngữ sang Tiếng Việt
        try:
            change_language_to_vietnamese(driver, flow_type=flow_type, uid=uid)
        except Exception as e_lang:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi đổi ngôn ngữ: {e_lang}")

        # Kiểm tra sau bước đổi ngôn ngữ: nếu phát hiện form nhập UID/Password hoặc mất phiên -> Chuyển sang actions/utils/login.py (Desktop UA Chrome WWW)
        if check_has_login_form(driver) or not check_is_logged_in(driver, uid):
            if check_has_login_form(driver):
                print(f"[Thread-{flow_type}] [{uid}] ⚠️ Phát hiện form nhập UID/Password ở bước đổi ngôn ngữ. Đang chuyển sang login Facebook Desktop (www)...")
            else:
                print(f"[Thread-{flow_type}] [{uid}] ⚠️ Phiên đăng nhập không còn tồn tại sau bước đổi ngôn ngữ. Đang chuyển sang login Facebook Desktop (www)...")

            relogin_ok = relogin_via_desktop_www(
                driver=driver,
                uid=uid,
                password=password,
                fa2_secret=fa2_secret,
                email=email,
                email_password=email_password,
                account_line=account_line,
                flow_type=flow_type,
                task_config=task_config,
                return_url="https://m.facebook.com/"
            )
            if relogin_ok:
                try:
                    change_language_to_vietnamese(driver, flow_type=flow_type, uid=uid)
                except Exception as e_lang_retry:
                    print(f"[Thread-{flow_type}] [{uid}] Lỗi đổi ngôn ngữ sau khi quay lại m.facebook: {e_lang_retry}")
                return True
            return False

        return True

    return False
