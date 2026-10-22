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
from actions.m_facebook.login.automated_modal import handle_save_device_flow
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
    return {}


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

    driver.get("https://m.facebook.com/")
    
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

    # Đợi trang nạp và kiểm tra xem profile trình duyệt đã đăng nhập sẵn chưa
    logged_in = False
    start_check = time.time()
    while time.time() - start_check < 12:
        time.sleep(1.5)
        # 1. Luôn xử lý modal cảnh báo hoặc save-device trước
        if handle_save_device_flow(driver, uid=uid, flow_type=flow_type):
            time.sleep(1.5)
        # 2. Kiểm tra xem đã thực sự vào được trang feed chưa (nếu còn modal cảnh báo thì check_is_logged_in sẽ trả False)
        if check_is_logged_in(driver, uid):
            logged_in = True
            break
        # 3. Chỉ break nếu không còn modal cảnh báo và form login thực sự hiển thị
        from actions.m_facebook.login.automated_modal import find_suspect_automated_behavior_modal
        has_modal = find_suspect_automated_behavior_modal(driver) or ("suspect automated behavior" in (driver.page_source or "").lower())
        if not has_modal:
            try:
                login_candidates = driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")
                if any(el.is_displayed() for el in login_candidates):
                    break
            except Exception:
                pass

    # Nếu đã có sẵn phiên đăng nhập từ trước, quét xử lý dứt điểm modal cảnh báo nếu còn
    if logged_in:
        print(f"[Thread-{flow_type}] [{uid}] ℹ️ Đã có sẵn phiên đăng nhập từ trước. Đang kiểm tra dọn modal cảnh báo (nếu có)...")
        handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
        time.sleep(1)

    # Nếu chưa có sẵn trạng thái login thì tiến hành các bước login
    if not logged_in:
                
        # 1. Thử đăng nhập bằng Cookie nếu chọn Cookie (1) hoặc Tự động (2)
        if login_method in (1, 2):
            if actual_cookies:
                expiry_time = int(time.time()) + (365 * 24 * 3600)
                for c in actual_cookies:
                    try:
                        c["expiry"] = expiry_time
                        driver.add_cookie(c)
                    except Exception:
                        pass
                driver.refresh()
                time.sleep(3)
                handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
                logged_in = check_is_logged_in(driver, uid)

                if logged_in:
                    print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập bằng Cookie thành công!")
                else:
                    print(f"[Thread-{flow_type}] [{uid}] ⚠️ Đăng nhập bằng Cookie thất bại.")
                    if login_method == 1:
                        print(f"[Thread-{flow_type}] [{uid}] ❌ Đã chọn phương thức 'Cookie' nhưng Cookie không hợp lệ hoặc hết hạn.")
                        return False
                    else:
                        print(f"[Thread-{flow_type}] [{uid}] Chuyển sang Username/Password (Chế độ Tự động)...")
            else:
                if login_method == 1:
                    print(f"[Thread-{flow_type}] [{uid}] ❌ Đã chọn phương thức 'Cookie' nhưng không tìm thấy cookie cho tài khoản này.")
                    return False
                else:
                    print(f"[Thread-{flow_type}] [{uid}] ⚠️ Không tìm thấy cookie, chuyển sang Username/Password (Chế độ Tự động)...")

        # 2. Đăng nhập bằng Username/Password (cho login_method == 0 hoặc fallback của login_method == 2)
        if not logged_in:
            # Kiểm tra và đóng modal cảnh báo trước khi tìm form login
            handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
            if check_is_logged_in(driver, uid):
                logged_in = True

            # Đảm bảo có ô nhập email/uid hoặc Avatar One-Tap nếu chưa login
            if not logged_in:
                email_inputs = [inp for inp in (driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")) if inp.is_displayed()]
                pass_el = find_password_input(driver)
                avatar_el = find_saved_avatar(driver)
                continue_btn = find_continue_button(driver)

                # Nếu chưa thấy ô nhập email, ô pass hay avatar, thử điều hướng /login/ 1 lần
                if not email_inputs and not pass_el and not avatar_el and not continue_btn:
                    from actions.m_facebook.login.automated_modal import find_suspect_automated_behavior_modal
                    if not find_suspect_automated_behavior_modal(driver):
                        driver.get("https://m.facebook.com/login/")
                        time.sleep(3)
                    email_inputs = [inp for inp in (driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")) if inp.is_displayed()]
                    pass_el = find_password_input(driver)
                    avatar_el = find_saved_avatar(driver)
                    continue_btn = find_continue_button(driver)

                # TRƯỜNG HỢP 1: Màn hình One-Tap (có Avatar hoặc nút Tiếp tục nhưng không có ô UID)
                if not email_inputs and (avatar_el or continue_btn or pass_el):
                    print(f"[Thread-{flow_type}] [{uid}] 👤 Phát hiện màn hình tài khoản đã lưu (One-Tap Login)!")
                    if not pass_el:
                        click_target = avatar_el or continue_btn
                        print(f"[Thread-{flow_type}] [{uid}] 👉 Bấm vào ảnh đại diện (Avatar) / nút Tiếp tục để mở ô nhập mật khẩu...")
                        click_bloks_button(driver, click_target, name="Avatar / One-Tap")
                        time.sleep(2)

                        # Kiểm tra xem tài khoản có tự động đăng nhập vào luôn không
                        if check_is_logged_in(driver, uid):
                            print(f"[Thread-{flow_type}] [{uid}] ✅ Đăng nhập thành công ngay sau khi nhấn Avatar!")
                            logged_in = True

                        if not logged_in:
                            pass_el = find_password_input(driver)
                            if not pass_el and continue_btn and click_target != continue_btn:
                                print(f"[Thread-{flow_type}] [{uid}] 👉 Thử bấm tiếp nút 'Tiếp tục'...")
                                click_bloks_button(driver, continue_btn, name="Continue Button")
                                time.sleep(2)
                                pass_el = find_password_input(driver)

                # TRƯỜNG HỢP 2: Form chuẩn có ô nhập UID/Email
                elif email_inputs:
                    email_el = email_inputs[0]
                    try:
                        email_el.clear()
                    except Exception:
                        pass
                    time.sleep(0.3)
                    type_human_like(driver, uid, element=email_el)
                    time.sleep(0.8)
                    pass_el = find_password_input(driver)

                # Nếu vẫn không tìm thấy form hoặc avatar để login
                if not logged_in and not pass_el and not email_inputs and not avatar_el:
                    print(f"[Thread-{flow_type}] [{uid}] ❌ Không tìm thấy form đăng nhập hoặc Avatar trên m.facebook!")
                    return False

                # Tiến hành nhập mật khẩu nếu chưa đăng nhập
                if not logged_in:
                    if not pass_el:
                        pass_el = find_password_input(driver)

                    if not pass_el:
                        print(f"[Thread-{flow_type}] [{uid}] ❌ Không tìm thấy ô nhập mật khẩu!")
                        return False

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
                    else:
                        pass_el.send_keys(Keys.ENTER)

                    print(f"[Thread-{flow_type}] [{uid}] 👉 Đã nhấn đăng nhập. Đang kiểm tra phản hồi...")

                # VÒNG LẶP KIỂM TRA PHẢN HỒI (Checkpoint Arkose Captcha, Email OTP, Other Device, 2FA, Sai thông tin)
                for loop_idx in range(15):
                    time.sleep(1.5)

                    # 0. Kiểm tra sai thông tin đăng nhập
                    modal_err = check_is_wrong_credentials_modal(driver)
                    if modal_err:
                        print(f"[Thread-{flow_type}] [{uid}] ❌ Lỗi đăng nhập: {modal_err}")
                        return False

                    # 1. Arkose FunCaptcha Checkpoint (Ưu tiên giải quyết ngay khi xuất hiện)
                    if is_facebook_security_checkpoint(driver):
                        print(f"[Thread-{flow_type}] [{uid}] 🛡️ Phát hiện màn hình bảo mật Arkose FunCaptcha!")
                        solved = solve_facebook_funcaptcha(driver, log_prefix=f"[Thread-{flow_type}]")
                        if solved:
                            print(f"[Thread-{flow_type}] [{uid}] ✅ Đã xử lý xong FunCaptcha! Đang kiểm tra bước kế tiếp...")
                            time.sleep(3)
                            # Kiểm tra xem có chuyển tiếp sang Email OTP, Check other device, hay 2FA không (ƯU TIÊN TRƯỚC DISMISS)
                            for _ in range(10):
                                time.sleep(1)
                                if find_email_otp_modal_elements(driver):
                                    if handle_email_otp_flow(driver, email, email_password, flow_type=flow_type):
                                        time.sleep(2)
                                        handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
                                        logged_in = check_is_logged_in(driver, uid)
                                    break
                                if find_check_other_device_modal(driver):
                                    if handle_check_other_device_flow(driver, email=email, email_password=email_password, flow_type=flow_type):
                                        time.sleep(2)
                                        handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
                                        logged_in = check_is_logged_in(driver, uid)
                                    break
                                # Sau khi chắc chắn không có màn hình OTP / thiết bị khác, mới xử lý Dismiss / Save device
                                if handle_save_device_flow(driver, uid=uid, flow_type=flow_type):
                                    time.sleep(1)
                                if check_is_logged_in(driver, uid):
                                    logged_in = True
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

                    # 5. Màn hình save-device / Dismiss cảnh báo hành vi
                    if handle_save_device_flow(driver, uid=uid, flow_type=flow_type):
                        time.sleep(1.5)
                        if check_is_logged_in(driver, uid):
                            logged_in = True
                            break

                    # 6. Kiểm tra xem đã thực sự vào được Bảng tin / Trang chủ hay chưa
                    if check_is_logged_in(driver, uid):
                        logged_in = True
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
            if task_config:
                get_cookie = task_config.get("getCookieOnLogin", task_config.get("GetCookieOnLogin", False))
            if not get_cookie:
                get_cookie = settings.get("getCookieOnLogin", settings.get("GetCookieOnLogin", False))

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

        # 2. Ưu tiên kiểm tra và xử lý modal cảnh báo / checkpoint Dismiss trước khi đổi ngôn ngữ
        try:
            print(f"[Thread-{flow_type}] [{uid}] 🛡️ [ƯU TIÊN] Kiểm tra và xử lý nút Dismiss / checkpoint trước khi đổi ngôn ngữ...")
            handle_save_device_flow(driver, uid=uid, flow_type=flow_type)
            time.sleep(1)
        except Exception as e_dis:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi kiểm tra modal dismiss: {e_dis}")

        # 3. Đổi ngôn ngữ sang Tiếng Việt
        try:
            change_language_to_vietnamese(driver, flow_type=flow_type, uid=uid)
        except Exception as e_lang:
            print(f"[Thread-{flow_type}] [{uid}] Lỗi khi đổi ngôn ngữ: {e_lang}")

        # Kiểm tra sau bước đổi ngôn ngữ: nếu truy cập URL mà phát hiện form nhập UID/Password -> Trả về đăng nhập lỗi (False)
        if check_has_login_form(driver):
            print(f"[Thread-{flow_type}] [{uid}] ❌ Phát hiện form nhập UID/Password ở bước đổi ngôn ngữ -> Đăng nhập lỗi!")
            return False

        if not check_is_logged_in(driver, uid):
            print(f"[Thread-{flow_type}] [{uid}] ❌ Phiên đăng nhập không còn tồn tại sau bước đổi ngôn ngữ -> Đăng nhập lỗi!")
            return False

        return True

    return False
