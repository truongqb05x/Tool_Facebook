# -*- coding: utf-8 -*-
import time
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from utils.waiter import wait_for_element_with_retry
import json, os
from actions.utils.change_language_vie import check_and_change_language_to_vi, get_account_language


def check_is_wrong_credentials_modal(driver):
    """
    Kiểm tra modal báo sai thông tin đăng nhập / sai mật khẩu / bị chặn đăng nhập (Tiếng Anh, Tiếng Việt).
    """
    try:
        err_keywords = [
            "incorrect password", "wrong password", "wrong credentials",
            "invalid username or password", "incorrect username or password", "wrong username or password",
            "we can help you log in to your account if you've forgotten your password",
            "forgotten password", "forgot password",
            "sai mật khẩu", "mật khẩu không đúng", "mật khẩu không chính xác",
            "mật khẩu bạn nhập không chính xác", "thông tin đăng nhập không chính xác",
            "tên người dùng hoặc mật khẩu không đúng", "sai tên đăng nhập hoặc mật khẩu"
        ]
        exclude_keywords = [
            "unexpected error", "connection error", "network error",
            "try again later", "please try again", "something went wrong",
            "lỗi kết nối", "lỗi không mong đợi", "thử lại sau", "đã xảy ra lỗi"
        ]

        containers = driver.find_elements(
            By.XPATH,
            "//*[@role='dialog'][.//*[@role='heading']] | "
            "//*[@role='dialog'][@aria-label] | "
            "//*[@aria-label='Incorrect password' or @aria-label='Sai mật khẩu' or @aria-label='Wrong credentials']"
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
                    return (c.text or aria).replace("\n", " | ")
            except Exception:
                pass

        headings = driver.find_elements(
            By.XPATH,
            "//*[@role='heading'][translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz') = 'incorrect password' or contains(text(), 'Sai mật khẩu')] | "
            "//*[@aria-label='Incorrect password' or @aria-label='Sai mật khẩu' or @aria-label='Wrong credentials']"
        )
        for h in headings:
            try:
                if h.is_displayed():
                    return h.text.strip() or h.get_attribute("aria-label") or "Incorrect password"
            except Exception:
                pass

        ps = (driver.page_source or "").lower()
        for phrase in ["incorrect password", "wrong credentials", "sai mật khẩu", "mật khẩu không chính xác", "mật khẩu không đúng"]:
            if phrase in ps:
                return phrase.title()
    except Exception:
        pass
    return None
from utils.funcapcha import (
    solve_facebook_funcaptcha,
    is_facebook_security_checkpoint,
)
try:
    from actions.utils.hotmail.login_hotmail import get_facebook_otp_from_hotmail
except Exception:
    get_facebook_otp_from_hotmail = None


def is_get_cookie_on_login_enabled(cfg=None):
    """
    Kiểm tra xem tùy chọn 'Lấy Cookie khi login' (getCookieOnLogin) có được bật hay không.
    Ưu tiên lấy từ task config (cfg), nếu không có sẽ đọc từ settings.json.
    """
    if cfg:
        val = cfg.get("getCookieOnLogin", cfg.get("GetCookieOnLogin", None))
        if val is not None:
            return bool(val)

    try:
        curr = os.getcwd()
        for _ in range(5):
            candidate = os.path.join(curr, "settings.json")
            if os.path.exists(candidate):
                with open(candidate, "r", encoding="utf-8") as f:
                    settings_data = json.load(f)
                    return bool(settings_data.get("getCookieOnLogin", settings_data.get("GetCookieOnLogin", False)))
            curr = os.path.dirname(curr)
    except Exception:
        pass

    candidate_paths = [
        "settings.json",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "settings.json"),
    ]
    for p in candidate_paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    settings_data = json.load(f)
                    return bool(settings_data.get("getCookieOnLogin", settings_data.get("GetCookieOnLogin", False)))
            except Exception:
                pass
    return False


def desktop_find_email_otp_input(driver):
    """
    Tìm ô nhập mã OTP Email trên giao diện Facebook Desktop theo đúng DOM thực tế:
    <input id="_r_1a_" type="text" name="email" ...>
    <label for="_r_1a_">Code</label>
    """
    try:
        driver.switch_to.default_content()

        # 1. Tìm input liên kết với label 'Code' hoặc 'Mã'
        labels = driver.find_elements(By.XPATH, "//label[contains(translate(., 'CODE', 'code'), 'code') or contains(., 'Mã') or contains(., 'mã')]")
        for lbl in labels:
            try:
                for_id = lbl.get_attribute("for")
                if for_id:
                    inp = driver.find_element(By.ID, for_id)
                    if inp and inp.is_displayed():
                        return inp
            except Exception:
                pass
            try:
                parent = lbl.find_element(By.XPATH, "./..")
                inps = parent.find_elements(By.XPATH, ".//input")
                for inp in inps:
                    if inp.is_displayed():
                        return inp
            except Exception:
                pass

        # 2. Nếu trang có tiêu đề 'Check your email' / 'Enter the code' -> tìm input trong form
        page_source_lower = (driver.page_source or "").lower()
        if "check your email" in page_source_lower or "enter the code" in page_source_lower or "kiểm tra email" in page_source_lower or "nhập mã" in page_source_lower:
            form_inputs = driver.find_elements(By.XPATH, "//form//input[@type='text' or not(@type) or @type='number']")
            for inp in form_inputs:
                if inp.is_displayed():
                    return inp

        # 3. Các selector khác
        selectors = [
            "//input[@name='approvals_code']",
            "//input[@id='approvals_code']",
            "//input[@id='recovery_code_entry']",
            "//input[@inputmode='numeric']",
            "//input[@type='text' or @type='number' or not(@type)][contains(translate(@aria-label, 'CODE', 'code'), 'code') or contains(@aria-label, 'mã') or contains(@placeholder, 'code') or contains(@placeholder, 'mã')]"
        ]
        for sel in selectors:
            els = driver.find_elements(By.XPATH, sel)
            for el in els:
                if el.is_displayed():
                    return el
    except Exception:
        pass
    return None


def is_on_email_otp_screen(driver):
    """Kiểm tra xem trang hiện tại có đang là màn hình nhập OTP Email hay không."""
    try:
        driver.switch_to.default_content()
        # 1. Có ô nhập OTP
        if desktop_find_email_otp_input(driver):
            return True
        # 2. Hoặc chứa các dấu hiệu của màn hình Check your email
        page_text = (driver.page_source or "").lower()
        if ("check your email" in page_text or "kiểm tra email" in page_text or "enter the code" in page_text or "nhập mã" in page_text) and ("@hotmail" in page_text or "@gmail" in page_text or "@" in page_text or "code" in page_text or "mã" in page_text):
            return True
    except Exception:
        pass
    return False


def desktop_handle_email_otp(driver, email="", email_password="", flow_type="0"):
    """
    Tự động xử lý form nhập mã OTP Email trên Facebook Desktop:
    1. Kiểm tra xem có đang ở form nhập mã OTP không.
    2. Gọi get_facebook_otp_from_hotmail để lấy mã.
    3. Điền mã vào ô và click Continue / Enter.
    """
    try:
        driver.switch_to.default_content()
        if not is_on_email_otp_screen(driver):
            return False
        if not email or not email_password:
            return False
        if not get_facebook_otp_from_hotmail:
            return False

        # Thử tìm và click nút gửi mã / gửi lại mã nếu có trên Desktop
        # Khớp chính xác phần tử nút (role='button', role='link', button, a) như:
        # <div role="button" tabindex="0">Get a new code</div>
        # Tránh bắt nhầm các thẻ cha <div>, <span> bọc bên ngoài văn bản
        resend_xpath = (
            "//*[(@role='button' or @role='link' or self::button or self::a or (@tabindex='0' and not(self::input or self::textarea))) and ("
            "contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'get a new code') or "
            "contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'send code again') or "
            "contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'resend code') or "
            "contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'resend') or "
            "contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'didn') or "
            "contains(translate(., 'LẤY MÃ MỚI', 'lấy mã mới'), 'lấy mã mới') or "
            "contains(., 'mã mới') or contains(., 'Mã mới') or "
            "contains(., 'gửi lại mã') or contains(., 'Gửi lại mã') or "
            "contains(., 'nhận mã mới') or contains(., 'Nhận mã mới') or "
            "contains(., 'chưa nhận được mã') or contains(., 'Chưa nhận được mã')"
            ")]"
        )
        def _try_click_resend_button():
            try:
                driver.switch_to.default_content()
                btns = driver.find_elements(By.XPATH, resend_xpath)
                for btn in btns:
                    if btn.is_displayed() and btn.text.strip():
                        print(f"[Thread-{flow_type}] 👉 Tìm thấy và nhấn nút gửi lại mã ({btn.text.strip()[:30]})...")
                        try:
                            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                        except Exception:
                            pass
                        try:
                            btn.click()
                        except Exception:
                            try:
                                driver.execute_script("arguments[0].click();", btn)
                            except Exception:
                                driver.execute_script("arguments[0].dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, view: window}));", btn)
                        return True
            except Exception:
                pass
            return False

        # Chờ tối đa 30s để tìm và ấn nút 'Get a new code' trước khi mở Hotmail login
        # Nếu quá 30s không ấn được thì vẫn tiếp tục mở Hotmail lấy mã bình thường
        clicked_resend = False
        start_wait_resend = time.time()
        print(f"[Thread-{flow_type}] ⏳ Đang chờ nút 'Get a new code' (tối đa 30s)...")
        while time.time() - start_wait_resend < 30:
            if _try_click_resend_button():
                clicked_resend = True
                time.sleep(3)  # Chờ 3s để hệ thống Facebook ghi nhận và gửi mã mới
                break
            time.sleep(1)

        if not clicked_resend:
            print(f"[Thread-{flow_type}] ⚠️ Quá 30s không ấn được nút gửi lại mã, tiếp tục mở Hotmail lấy mã...")

        otp = get_facebook_otp_from_hotmail(driver, email=email, password=email_password, flow_type=flow_type, max_attempts=10, retry_delay=5)
        if not otp:
            if _try_click_resend_button():
                print(f"[Thread-{flow_type}] 👉 Đã nhấn gửi lại mã lần 2, thử lấy lại mã từ Hotmail...")
                time.sleep(3)
            otp = get_facebook_otp_from_hotmail(driver, email=email, password=email_password, flow_type=flow_type, max_attempts=10, retry_delay=5)

        if not otp:
            return False

        otp_inp = desktop_find_email_otp_input(driver)
        if not otp_inp:
            time.sleep(2)
            otp_inp = desktop_find_email_otp_input(driver)

        if otp_inp:
            try:
                otp_inp.clear()
            except Exception:
                pass
            time.sleep(0.3)

            # 1. Kích hoạt sự kiện input qua Javascript để React cập nhật trạng thái bật nút Continue
            try:
                driver.execute_script("""
                    var el = arguments[0];
                    var val = arguments[1];
                    el.focus();
                    el.value = val;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                """, otp_inp, str(otp).strip())
            except Exception:
                pass

            # 2. Gửi phím trực tiếp
            try:
                otp_inp.send_keys(Keys.CONTROL + "a")
                for ch in str(otp).strip():
                    otp_inp.send_keys(ch)
                    time.sleep(0.08)
            except Exception:
                pass

            time.sleep(1.5)

            continue_selectors = [
                "//div[@role='button'][.//*[normalize-space()='Continue' or normalize-space()='Tiếp tục']][not(@aria-disabled='true')]",
                "//div[@role='button'][.//*[normalize-space()='Continue' or normalize-space()='Tiếp tục']]",
                "//span[normalize-space()='Continue' or normalize-space()='Tiếp tục']/ancestor::div[@role='button'][1]",
                "//button[.//*[normalize-space()='Continue' or normalize-space()='Tiếp tục']]",
                "//div[@role='button'][@aria-label='Continue' or @aria-label='Tiếp tục']",
                "//button[@type='submit' or contains(translate(., 'CONTINUE', 'continue'), 'continue') or contains(., 'Tiếp tục')]"
            ]
            cont_btn = None
            for sel in continue_selectors:
                found = driver.find_elements(By.XPATH, sel)
                for b in found:
                    if b.is_displayed():
                        cont_btn = b
                        break
                if cont_btn:
                    break

            if cont_btn:
                try:
                    cont_btn.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", cont_btn)
            else:
                otp_inp.send_keys(Keys.ENTER)

            time.sleep(5)
            return True

    except Exception as e:
        print(f"[Thread-{flow_type}] Lỗi desktop_handle_email_otp: {e}")
    return False


def desktop_handle_choose_confirm_way(driver, email="", email_password="", flow_type="0"):
    """
    Xử lý màn hình 'Choose a way to confirm it’s you' theo đúng HTML Facebook Desktop:
    <div aria-label="Choose a way to confirm it’s you" role="radiogroup">
       <label ...>
          <input type="radio" value="EMAIL" name="challenge">
          ...Email...
          ...We’ll send a code to w************5@hotmail.com...
       </label>
       <div role="button" tabindex="0">...<span>Continue</span>...</div>
    </div>
    """
    try:
        driver.switch_to.default_content()

        email_input = None
        email_label = None

        inputs = driver.find_elements(By.XPATH, "//input[@type='radio'][@value='EMAIL' or contains(translate(@value, 'EMAIL', 'email'), 'email')]")
        for inp in inputs:
            email_input = inp
            try:
                email_label = inp.find_element(By.XPATH, "./ancestor::label[1]")
            except Exception:
                pass
            break

        if not email_input:
            labels = driver.find_elements(
                By.XPATH,
                "//label[contains(., 'Email') or contains(., 'email') or contains(., '@')]"
            )
            for lbl in labels:
                if lbl.is_displayed():
                    email_label = lbl
                    try:
                        email_input = lbl.find_element(By.XPATH, ".//input[@type='radio']")
                    except Exception:
                        pass
                    break

        if not email_input and not email_label:
            return False

        target_click = email_label or email_input
        try:
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", target_click)
            time.sleep(0.3)
        except Exception:
            pass

        try:
            target_click.click()
        except Exception:
            pass

        if email_input:
            try:
                driver.execute_script("""
                    var inp = arguments[0];
                    inp.checked = true;
                    inp.setAttribute('aria-checked', 'true');
                    ['click', 'change', 'input'].forEach(function(evt) {
                        inp.dispatchEvent(new Event(evt, {bubbles: true}));
                    });
                """, email_input)
            except Exception:
                pass

        time.sleep(1.2)

        # 2. Tìm và click nút Continue
        continue_selectors = [
            "//div[@role='button'][.//*[normalize-space()='Continue' or normalize-space()='Tiếp tục']]",
            "//span[normalize-space()='Continue' or normalize-space()='Tiếp tục']/ancestor::div[@role='button'][1]",
            "//button[.//*[normalize-space()='Continue' or normalize-space()='Tiếp tục']]",
            "//div[@role='button'][@aria-label='Continue' or @aria-label='Tiếp tục' or contains(translate(@aria-label, 'CONTINUE', 'continue'), 'continue') or contains(., 'Continue') or contains(., 'Tiếp tục')]",
            "//button[@type='submit' or contains(translate(., 'CONTINUE', 'continue'), 'continue') or contains(., 'Tiếp tục')]"
        ]
        cont_btn = None
        for sel in continue_selectors:
            found = driver.find_elements(By.XPATH, sel)
            for b in found:
                if b.is_displayed():
                    cont_btn = b
                    break
            if cont_btn:
                break

        if cont_btn:
            print(f"[Thread-{flow_type}] 👉 Đang nhấn nút 'Continue' (Tiếp tục)...")
            try:
                cont_btn.click()
            except Exception:
                driver.execute_script("""
                    var b = arguments[0];
                    ['mousedown', 'mouseup', 'click'].forEach(function(t) {
                        b.dispatchEvent(new MouseEvent(t, {view: window, bubbles: true, cancelable: true}));
                    });
                """, cont_btn)
        else:
            print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy nút Continue, thử Enter...")
            try:
                target_click.send_keys(Keys.ENTER)
            except Exception:
                pass

        time.sleep(3)

        # 3. Chờ form nhập mã OTP Email và chuyển ngay sang luồng lấy mã
        for _ in range(15):
            if is_on_email_otp_screen(driver):
                print(f"[Thread-{flow_type}] ✅ Đã chuyển tiếp thành công sang form nhập OTP Email!")
                return desktop_handle_email_otp(driver, email=email, email_password=email_password, flow_type=flow_type)
            time.sleep(1)

        return True
    except Exception as e:
        print(f"[Thread-{flow_type}] Lỗi desktop_handle_choose_confirm_way: {e}")
    return False


def desktop_handle_try_another_way(driver, email="", email_password="", flow_type="0"):
    """
    Phát hiện và click nút 'Try another way' (Thử cách khác), sau đó chuyển sang chọn Email và lấy OTP.
    LƯU Ý QUAN TRỌNG: Nếu trang đã ở form nhập OTP Email thì KHÔNG bấm nút này nữa!
    """
    try:
        driver.switch_to.default_content()

        # 1. Nếu ĐÃ ở màn hình nhập mã OTP Email -> xử lý ngay, KHÔNG bấm 'Try another way' ở chân trang!
        if is_on_email_otp_screen(driver):
            print(f"[Thread-{flow_type}] 📧 Đang ở màn hình nhập mã OTP Email, không bấm Try another way mà xử lý OTP ngay!")
            return desktop_handle_email_otp(driver, email=email, email_password=email_password, flow_type=flow_type)

        # 2. Nếu đã ở sẵn màn hình Choose a way to confirm thì gọi luôn
        if driver.find_elements(By.XPATH, "//input[@type='radio'][@value='EMAIL']") or driver.find_elements(By.XPATH, "//*[@role='radiogroup']//label[contains(., 'Email')]"):
            return desktop_handle_choose_confirm_way(driver, email=email, email_password=email_password, flow_type=flow_type)

        try_selectors = [
            "//div[@role='button'][@aria-label='Try another way' or @aria-label='Thử cách khác' or contains(translate(@aria-label, 'TRY ANOTHER WAY', 'try another way'), 'try another') or contains(., 'Try another way') or contains(., 'Thử cách khác')]",
            "//button[contains(translate(., 'TRY ANOTHER WAY', 'try another way'), 'try another') or contains(., 'Thử cách khác') or contains(., 'try another')]",
            "//a[contains(translate(., 'TRY ANOTHER WAY', 'try another way'), 'try another') or contains(., 'Thử cách khác') or contains(translate(., 'NEED ANOTHER WAY', 'need another way'), 'need another way') or contains(., 'phương thức khác')]",
            "//span[contains(text(), 'Try another way') or contains(text(), 'Thử cách khác') or contains(text(), 'Need another way') or contains(text(), 'phương thức khác') or contains(text(), 'phương thức xác thực khác')]"
        ]

        btn_try = None
        for sel in try_selectors:
            found = driver.find_elements(By.XPATH, sel)
            for b in found:
                if b.is_displayed():
                    btn_try = b
                    break
            if btn_try:
                break

        if not btn_try:
            return False
        try:
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", btn_try)
            time.sleep(0.3)
        except Exception:
            pass

        try:
            btn_try.click()
        except Exception:
            driver.execute_script("""
                var b = arguments[0];
                ['mousedown', 'mouseup', 'click'].forEach(function(t) {
                    b.dispatchEvent(new MouseEvent(t, {view: window, bubbles: true, cancelable: true}));
                });
            """, btn_try)

        time.sleep(3)

        # Chờ màn hình Choose a way to confirm hoặc form OTP
        for _ in range(12):
            if is_on_email_otp_screen(driver):
                return desktop_handle_email_otp(driver, email=email, email_password=email_password, flow_type=flow_type)
            if driver.find_elements(By.XPATH, "//input[@type='radio'][@value='EMAIL']") or driver.find_elements(By.XPATH, "//*[@role='radiogroup']//label[contains(., 'Email')]"):
                return desktop_handle_choose_confirm_way(driver, email=email, email_password=email_password, flow_type=flow_type)
            time.sleep(1)

        return True
    except Exception as e:
        print(f"[Thread-{flow_type}] Lỗi desktop_handle_try_another_way: {e}")
    return False


def get_account_email_info(uid):
    """Tìm thông tin email, mật khẩu email và 2FA từ accounts.json nếu có."""
    email, email_password, fa2_secret = "", "", ""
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
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(base_dir))), "bin", "Debug", "net9.0-windows", "accounts.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(base_dir))), "bin", "Release", "net9.0-windows", "accounts.json"),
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
                            email = str(acc.get("Email") or acc.get("email") or "").strip()
                            email_password = str(acc.get("PassEmail") or acc.get("passEmail") or acc.get("EmailPassword") or "").strip()
                            fa2_secret = str(acc.get("TwoFA") or acc.get("twoFA") or "").strip()
                            if email or email_password:
                                return email, email_password, fa2_secret
            except Exception:
                pass
    return email, email_password, fa2_secret


def login_with_credentials(driver, username, password, fa2_secret=None, email="", email_password="", account_line="", flow_type="0", allow_new_tab_trick=True):

    def _js_click(el):
        driver.execute_script("""
            var el = arguments[0];
            ['mousedown', 'mouseup', 'click'].forEach(function(t) {
                el.dispatchEvent(new MouseEvent(t, {view: window, bubbles: true, cancelable: true}));
            });
        """, el)

    try:
        # Kiểm tra nhanh nếu trình duyệt đã nhận diện phiên đăng nhập (c_user)
        try:
            cookies = driver.get_cookies()
            if any(c.get('name') == 'c_user' for c in cookies):
                curr_u = (driver.current_url or "").lower()
                if "login" not in curr_u and "checkpoint" not in curr_u:
                    print(f"[Thread-{flow_type}] [{username}] ✅ Đã nhận diện phiên đăng nhập hợp lệ (c_user)!")
                    return True
        except Exception:
            pass

        # 0. Trích xuất email, mật khẩu email, 2FA secret từ account_line nếu có
        if account_line:
            parts = account_line.split("|")
            if not password and len(parts) > 1:
                password = parts[1].strip()
            for idx, part in enumerate(parts):
                p = part.strip()
                if not fa2_secret and idx >= 2 and p.isalnum() and len(p) >= 10 and "@" not in p and "c_user=" not in p and "datr=" not in p:
                    fa2_secret = p
                elif not email and "@" in p and "." in p:
                    email = p
                    if not email_password and idx + 1 < len(parts):
                        email_password = parts[idx + 1].strip()

        # Nếu vẫn thiếu email, mật khẩu email hoặc fa2_secret -> tra cứu tự động từ accounts.json
        if not email or not email_password or not fa2_secret:
            file_email, file_pass_email, file_fa2 = get_account_email_info(username)
            if not email and file_email:
                email = file_email
            if not email_password and file_pass_email:
                email_password = file_pass_email
            if not fa2_secret and file_fa2:
                fa2_secret = file_fa2

        if email:
            pass
        else:
            print(f"[Thread-{flow_type}] [{username}] ⚠️ Không tìm thấy Email trong dữ liệu tài khoản!")

        # Hàm hỗ trợ tìm nút chuyển/dùng tài khoản khác
        def try_find_switch_btn():
            switch_selectors = [
                (By.XPATH, "//div[@aria-label='Dùng trang cá nhân khác' or @aria-label='Use another profile' or @aria-label='Đăng nhập bằng tài khoản khác' or @aria-label='Log Into Another Account']"),
                (By.XPATH, "//*[contains(text(), 'Dùng trang cá nhân khác') or contains(text(), 'Use another account') or contains(text(), 'Đăng nhập bằng tài khoản khác') or contains(text(), 'Log Into Another Account') or contains(text(), 'Tiếp tục với tài khoản khác') or contains(text(), 'Dùng tài khoản khác')]"),
                (By.XPATH, "//a[contains(@href, '/login') and (contains(text(), 'tài khoản khác') or contains(text(), 'another account'))]")
            ]
            for by, val in switch_selectors:
                try:
                    btns = driver.find_elements(by, val)
                    for b in btns:
                        if b.is_displayed():
                            return b
                except Exception:
                    continue
            return None

        # Hàm hỗ trợ cuộn chân trang đổi sang Tiếng Việt (hoặc English)
        def try_change_footer_language():
            try:
                print(f"[{username}] Không thấy ô nhập email/nút đổi tài khoản. Cuộn chân trang để chọn Tiếng Việt / English...")
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(1.5)

                target_lang_btn = None
                # 1. Ưu tiên tìm nút Tiếng Việt
                vi_links = driver.find_elements(By.XPATH, "//a[normalize-space()='Tiếng Việt' or contains(text(), 'Tiếng Việt')]")
                for a in vi_links:
                    if a.is_displayed():
                        target_lang_btn = a
                        print(f"[{username}] Tìm thấy nút 'Tiếng Việt' ở chân trang, đang click...")
                        break

                # 2. Nếu không có Tiếng Việt -> tìm English
                if not target_lang_btn:
                    en_links = driver.find_elements(By.XPATH, "//a[contains(text(), 'English') or normalize-space()='English (UK)' or normalize-space()='English (US)']")
                    for a in en_links:
                        if a.is_displayed():
                            target_lang_btn = a
                            print(f"[{username}] Tìm thấy nút 'English' ở chân trang, đang click...")
                            break

                if target_lang_btn:
                    driver.execute_script("arguments[0].scrollIntoView({behavior:'smooth', block:'center'});", target_lang_btn)
                    time.sleep(1)
                    _js_click(target_lang_btn)
                    time.sleep(4)
                    driver.execute_script("window.scrollTo(0, 0);")
                    time.sleep(1)
                    return True
            except Exception as e_footer:
                print(f"[{username}] Lỗi khi đổi ngôn ngữ chân trang: {e_footer}")
            return False

        # 1. Kiểm tra nếu có nút "Dùng trang cá nhân khác" / "Đăng nhập bằng tài khoản khác"
        switch_btn = try_find_switch_btn()
        if switch_btn:
            _js_click(switch_btn)
            time.sleep(3)

        # Kiểm tra nhanh xem ô nhập email đã hiển thị hay chưa
        email_ready = False
        try:
            els = driver.find_elements(By.NAME, "email")
            email_ready = any(e.is_displayed() for e in els)
        except Exception:
            pass

        # Nếu không có nút đổi tài khoản và ô nhập email chưa xuất hiện -> cuộn chân trang bấm Tiếng Việt / English rồi thử lại
        if not switch_btn and not email_ready:
            if try_change_footer_language():
                # Sau khi đổi ngôn ngữ, thử tìm lại nút chuyển tài khoản
                switch_btn_retry = try_find_switch_btn()
                if switch_btn_retry:
                    _js_click(switch_btn_retry)
                    time.sleep(3)

        # 2. Chờ input email
        email_input = wait_for_element_with_retry(driver, By.NAME, "email", timeout=15, description="Email input")
        if not email_input:
            return False

        email_input.clear()
        for char in username:
            email_input.send_keys(char)
            time.sleep(random.uniform(0.05, 0.2))

        # 3. Chờ input password
        pass_input = wait_for_element_with_retry(driver, By.NAME, "pass", timeout=15, description="Password input")
        if not pass_input:
            print(f"[{username}] ❌ Login thất bại.")
            return False

        pass_input.clear()
        for char in password:
            pass_input.send_keys(char)
            time.sleep(random.uniform(0.05, 0.2))

        # 4. Click nút Đăng nhập
        login_btn_selectors = [
            (By.XPATH, "//*[(@aria-label='Log in' or @aria-label='Đăng nhập' or @aria-label='Log In') and @role='button']"),
            (By.NAME, "login"),
            (By.XPATH, "//button[@name='login' or @type='submit']"),
            (By.XPATH, "//div[@role='button']//*[contains(text(), 'Đăng nhập') or contains(text(), 'Log in')]")
        ]
        login_btn_clicked = False
        for by, val in login_btn_selectors:
            try:
                btns = driver.find_elements(by, val)
                if btns:
                    for btn in btns:
                        if btn.is_displayed():
                            try:
                                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                                time.sleep(0.5)
                                driver.execute_script("arguments[0].click();", btn)
                                login_btn_clicked = True
                                break
                            except Exception:
                                pass
                if login_btn_clicked:
                    break
            except Exception:
                continue

        if not login_btn_clicked:
            try:
                pass_input.send_keys(Keys.ENTER)
            except:
                pass

        # 5. Polling URL và UI phản hồi — xử lý Arkose Captcha, Check other device, Email OTP, 2FA, remember_browser, checkpoint
        max_wait = 90
        poll_interval = 2.0
        elapsed = 0
        success = False
        two_fa_no_secret_count = 0  # Đếm số lần gặp 2FA mà không có fa2_secret

        from utils.helpers import is_checkpoint as check_checkpoint
        print(f"[Thread-{flow_type}] [{username}] 👉 Đã nhấn đăng nhập. Đang kiểm tra phản hồi...")

        while elapsed < max_wait:
            time.sleep(poll_interval)
            elapsed += poll_interval
            url = (driver.current_url or "").lower()

            is_login    = "login"     in url
            is_two_step = "two_step"  in url or "two_factor" in url

            # 0. Kiểm tra thông báo sai thông tin / bị chặn đăng nhập
            modal_err = check_is_wrong_credentials_modal(driver)
            if modal_err:
                print(f"[Thread-{flow_type}] [{username}] ❌ Lỗi đăng nhập: {modal_err}")
                return "BLOCKED_LOGIN"

            if is_login:
                try:
                    error_msg_xpaths = [
                        "//span[contains(., 'The login information you entered is incorrect')]",
                        "//span[contains(., 'Thông tin đăng nhập bạn nhập không chính xác')]",
                        "//span[contains(., 'Thông tin đăng nhập bạn đã nhập không chính xác')]",
                        "//a[contains(., 'Find your account and log in.')]",
                        "//a[contains(., 'Tìm tài khoản của bạn và đăng nhập')]"
                    ]
                    for xp in error_msg_xpaths:
                        error_elements = driver.find_elements(By.XPATH, xp)
                        if error_elements and any(el.is_displayed() for el in error_elements):
                            print(f"[Thread-{flow_type}] [{username}] ❌ Bị chặn đăng nhập (Sai thông tin đăng nhập).")
                            return "BLOCKED_LOGIN"
                except Exception:
                    pass

            # 1. Arkose FunCaptcha Checkpoint (Ưu tiên giải quyết ngay khi xuất hiện)
            if is_facebook_security_checkpoint(driver):
                print(f"[Thread-{flow_type}] [{username}] 🛡️ Phát hiện màn hình bảo mật Arkose FunCaptcha!")
                solved = solve_facebook_funcaptcha(driver, log_prefix=f"[Thread-{flow_type}]")
                if solved:
                    print(f"[Thread-{flow_type}] [{username}] ✅ Đã xử lý xong FunCaptcha! Đang kiểm tra bước kế tiếp...")
                    time.sleep(3)
                    for _ in range(10):
                        time.sleep(1)
                        if desktop_find_email_otp_input(driver):
                            if desktop_handle_email_otp(driver, email=email, email_password=email_password, flow_type=flow_type):
                                time.sleep(3)
                            break
                        if desktop_handle_choose_confirm_way(driver, email=email, email_password=email_password, flow_type=flow_type):
                            time.sleep(3)
                            break
                        if desktop_handle_try_another_way(driver, email=email, email_password=email_password, flow_type=flow_type):
                            time.sleep(3)
                            break
                        cookies = driver.get_cookies()
                        if any(c.get('name') == 'c_user' for c in cookies):
                            success = True
                            break

            # 2. Check your other device hoặc màn hình 'Choose a way to confirm it’s you' (đã bấm nút Try..)
            is_confirm_way_screen = False
            try:
                if driver.find_elements(By.XPATH, "//input[@type='radio'][@value='EMAIL']") or driver.find_elements(By.XPATH, "//*[@role='radiogroup']//label[contains(., 'Email')]"):
                    is_confirm_way_screen = True
            except Exception:
                pass

            # 3. ƯU TIÊN SỐ 1: Nếu đang ở màn hình nhập mã OTP Email -> xử lý ngay lập tức!
            if is_on_email_otp_screen(driver):
                if desktop_handle_email_otp(driver, email=email, email_password=email_password, flow_type=flow_type):
                    time.sleep(3)
                    cookies = driver.get_cookies()
                    if any(c.get('name') == 'c_user' for c in cookies):
                        success = True
                        print(f"[Thread-{flow_type}] [{username}] ✅ Đăng nhập thành công sau khi nhập mã OTP Email!")
                        break

            # 4. Nếu ở màn hình 'Choose a way to confirm it’s you' -> chọn Email và bấm Continue
            elif is_confirm_way_screen:
                print(f"[Thread-{flow_type}] [{username}] 📋 Phát hiện màn hình 'Choose a way to confirm it’s you'!")
                if desktop_handle_choose_confirm_way(driver, email=email, email_password=email_password, flow_type=flow_type):
                    time.sleep(3)
                    cookies = driver.get_cookies()
                    if any(c.get('name') == 'c_user' for c in cookies):
                        success = True
                        print(f"[Thread-{flow_type}] [{username}] ✅ Đăng nhập thành công sau khi xác minh Email OTP!")
                        break

            # 5. Thử tìm nút 'Try another way' (Thử cách khác) khi KHÔNG phải màn hình OTP
            elif desktop_handle_try_another_way(driver, email=email, email_password=email_password, flow_type=flow_type):
                time.sleep(3)
                cookies = driver.get_cookies()
                if any(c.get('name') == 'c_user' for c in cookies):
                    success = True
                    print(f"[Thread-{flow_type}] [{username}] ✅ Đăng nhập thành công sau khi thử cách khác & xử lý OTP!")
                    break

            # 4. checkpoint_src=any → thành công sau 2FA trust device
            if "checkpoint_src" in url:
                success = True
                print(f"[Thread-{flow_type}] [{username}] ✅ Login thành công (sau 2FA trust device).")
                break

            # 5. Trang remember_browser → click "Tin cậy thiết bị này"
            if "remember_browser" in url or "two_factor/remember" in url:
                print(f"[Thread-{flow_type}] [{username}] Trang 'Tin cậy thiết bị' xuất hiện, đang click...")
                time.sleep(random.uniform(1.0, 2.0))
                tin_cay_btn = None
                for xp in [
                    "//div[@role='button'][.//span[contains(normalize-space(), 'Tin cậy thiết bị')]]",
                    "//div[@role='button'][.//span[contains(normalize-space(), 'Trust')]]",
                    "//div[@role='button'][.//span[contains(normalize-space(), 'Remember')]]",
                ]:
                    els = driver.find_elements(By.XPATH, xp)
                    for el in els:
                        if el.is_displayed():
                            tin_cay_btn = el
                            break
                    if tin_cay_btn: break

                if tin_cay_btn:
                    driver.execute_script("arguments[0].scrollIntoView({behavior:'smooth', block:'center'});", tin_cay_btn)
                    time.sleep(random.uniform(0.5, 1.0))
                    ActionChains(driver).move_to_element(tin_cay_btn).perform()
                    time.sleep(0.3)
                    _js_click(tin_cay_btn)
                    print(f"[Thread-{flow_type}] [{username}] Đã click 'Tin cậy thiết bị này'!")
                else:
                    print(f"[Thread-{flow_type}] [{username}] Không tìm thấy nút Tin cậy thiết bị, bỏ qua.")
                continue

            # 6. Trang 2FA → nhập mã TOTP (Chỉ xử lý nếu KHÔNG phải màn hình Email OTP)
            if (is_two_step or "two_factor" in url) and not desktop_find_email_otp_input(driver):
                # Kiểm tra lỗi modal "Invalid request"
                try:
                    invalid_request = driver.find_elements(By.XPATH, "//div[contains(text(), 'We could not validate your request') or contains(text(), 'Invalid request')]")
                    if invalid_request and any(el.is_displayed() for el in invalid_request):
                        print(f"[Thread-{flow_type}] [{username}] ❌ Phát hiện lỗi 'Invalid request' ở trang 2FA!")
                        ok_btn = driver.find_elements(By.XPATH, "//div[@role='button'][.//span[normalize-space()='OK']]")
                        if ok_btn and any(el.is_displayed() for el in ok_btn):
                            try:
                                _js_click(ok_btn[0])
                            except: pass

                        if allow_new_tab_trick:
                            print(f"[Thread-{flow_type}] [{username}] 💡 [MẸO 2FA] Giữ nguyên tab hiện tại, mở thêm tab mới truy cập facebook.com để đăng nhập lại...")
                            try:
                                driver.switch_to.new_window('tab')
                            except Exception:
                                driver.execute_script("window.open('about:blank', '_blank');")
                                driver.switch_to.window(driver.window_handles[-1])

                            time.sleep(1)

                            # Bắt buộc đặt lại Desktop UA cho tab mới vì CDP setUserAgentOverride chỉ có hiệu lực trên từng tab riêng biệt
                            try:
                                from utils.driver_utils import DEFAULT_DESKTOP_UA, load_user_agents
                                desktop_uas = load_user_agents()
                                desktop_ua = desktop_uas[0] if desktop_uas else DEFAULT_DESKTOP_UA
                                driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": desktop_ua})
                                print(f"[Thread-{flow_type}] [{username}] 🌐 Đã đặt User-Agent Chrome WWW cho tab mới: {desktop_ua[:50]}...")
                            except Exception as e_ua_new:
                                print(f"[Thread-{flow_type}] [{username}] Lỗi đặt UA Desktop cho tab mới: {e_ua_new}")

                            driver.get("https://www.facebook.com/")
                            time.sleep(3)

                            res_new_tab = login_with_credentials(
                                driver=driver,
                                username=username,
                                password=password,
                                fa2_secret=fa2_secret,
                                email=email,
                                email_password=email_password,
                                account_line=account_line,
                                flow_type=flow_type,
                                allow_new_tab_trick=False
                            )
                            return res_new_tab

                        return "INVALID_REQUEST"
                except Exception:
                    pass

                # Tìm ô nhập 2FA trước khi xác nhận đây là trang cần xử lý mã
                otp_input = None
                for xp in [
                    "//input[@id='approvals_code']",
                    "//input[@name='approvals_code']",
                    "//input[@id='recovery_code_entry']",
                    "//input[@type='text' and @autocomplete='one-time-code']",
                    "//input[@type='text'][@autocomplete='off']",
                    "//input[@type='number' and contains(@placeholder, 'code')]",
                ]:
                    try:
                        els = driver.find_elements(By.XPATH, xp)
                        for el in els:
                            if el.is_displayed():
                                otp_input = el
                                break
                        if otp_input: break
                    except: pass

                if otp_input:
                    print(f"[Thread-{flow_type}] [{username}] Phát hiện form nhập mã 2FA TOTP!")
                    if fa2_secret:
                        try:
                            import pyotp
                            clean_secret = fa2_secret.replace(' ', '').replace('-', '').upper()
                            totp = pyotp.TOTP(clean_secret)
                            code = totp.now()
                            print(f"[Thread-{flow_type}] [{username}] Mã 2FA: {code}")

                            driver.execute_script("arguments[0].scrollIntoView({behavior:'smooth', block:'center'});", otp_input)
                            time.sleep(random.uniform(0.5, 1.2))
                            ActionChains(driver).move_to_element(otp_input).click().perform()
                            time.sleep(random.uniform(0.5, 1.0))
                            for ch in code:
                                otp_input.send_keys(ch)
                                time.sleep(random.uniform(0.08, 0.18))
                            print(f"[Thread-{flow_type}] [{username}] Đã nhập mã 2FA.")

                            time.sleep(random.uniform(1.0, 2.5))
                            tiep_tuc_btn = None
                            for xp in [
                                "//div[@role='button'][.//span[normalize-space()='Tiếp tục' or normalize-space()='Continue']][@aria-disabled='false']",
                                "//div[@role='button'][.//span[normalize-space()='Tiếp tục' or normalize-space()='Continue']]",
                                "//*[@role='button'][contains(., 'Gửi') or contains(., 'Submit') or contains(., 'Tiếp tục') or contains(., 'Continue')]",
                                "//button[@type='submit']"
                            ]:
                                els = driver.find_elements(By.XPATH, xp)
                                for el in els:
                                    if el.is_displayed() and el.get_attribute('aria-disabled') != 'true':
                                        tiep_tuc_btn = el
                                        break
                                if tiep_tuc_btn: break

                            if tiep_tuc_btn:
                                driver.execute_script("arguments[0].scrollIntoView({behavior:'smooth', block:'center'});", tiep_tuc_btn)
                                time.sleep(random.uniform(0.5, 1.0))
                                ActionChains(driver).move_to_element(tiep_tuc_btn).perform()
                                time.sleep(random.uniform(0.3, 0.8))
                                _js_click(tiep_tuc_btn)
                                print(f"[Thread-{flow_type}] [{username}] Đã click 'Tiếp tục' sau 2FA!")
                            else:
                                driver.execute_script("document.querySelector('form').submit();")
                                print(f"[Thread-{flow_type}] [{username}] Fallback: submit form 2FA.")
                        except ImportError:
                            print(f"[Thread-{flow_type}] [{username}] Thiếu thư viện pyotp! Chạy: pip install pyotp")
                        except Exception as e2fa:
                            print(f"[Thread-{flow_type}] [{username}] Lỗi xử lý 2FA (có thể sai định dạng secret): {e2fa}. Vẫn chờ bạn tự xác nhận...")
                    else:
                        two_fa_no_secret_count += 1
                        if two_fa_no_secret_count == 1 or two_fa_no_secret_count % 10 == 0:
                            print(f"[Thread-{flow_type}] [{username}] Trang 2FA yêu cầu mã nhưng không có fa2_secret. Đang kiểm tra tùy chọn 'Try another way'...")
                        
                        # Tự động thử bấm 'Try another way' để chuyển sang luồng gửi OTP về Email
                        if email and email_password:
                            print(f"[Thread-{flow_type}] [{username}] 👉 Kiểm tra nút 'Try another way' trên trang 2FA để chuyển sang phương thức Email...")
                            if desktop_handle_try_another_way(driver, email=email, email_password=email_password, flow_type=flow_type):
                                time.sleep(3)
                                cookies = driver.get_cookies()
                                if any(c.get('name') == 'c_user' for c in cookies):
                                    success = True
                                    print(f"[Thread-{flow_type}] [{username}] ✅ Đăng nhập thành công sau khi chuyển sang Email OTP từ trang 2FA!")
                                    break
                continue

            # 7. Kiểm tra URL dạng auth_platform
            is_auth_platform = "auth_platform" in url
            if is_auth_platform:
                if desktop_find_email_otp_input(driver) or is_facebook_security_checkpoint(driver):
                    continue
                time.sleep(2)
                url = (driver.current_url or "").lower()
                if "auth_platform" in url and not desktop_find_email_otp_input(driver):
                    time.sleep(2)
                    if not desktop_find_email_otp_input(driver):
                        break

            # 8. Kiểm tra checkpoint cứng
            if check_checkpoint(driver):
                if not desktop_find_email_otp_input(driver) and not is_facebook_security_checkpoint(driver):
                    break

            # 9. Kiểm tra phiên đăng nhập thành công (Cookie c_user hoặc chuyển khỏi login)
            cookies = driver.get_cookies()
            if any(c.get('name') == 'c_user' for c in cookies) and not desktop_find_email_otp_input(driver):
                success = True
                print(f"[Thread-{flow_type}] [{username}] ✅ Login thành công (phát hiện cookie c_user).")
                break

            if not is_login and not is_two_step and not check_checkpoint(driver) and not is_auth_platform:
                time.sleep(2)
                elapsed += 2
                url = (driver.current_url or "").lower()
                cookies = driver.get_cookies()
                if any(c.get('name') == 'c_user' for c in cookies):
                    success = True
                    print(f"[Thread-{flow_type}] [{username}] ✅ Login thành công.")
                    break

        # 6. Kiểm tra lại URL dạng auth_platform sau quá trình chờ
        final_check_url = (driver.current_url or "").lower()
        if "auth_platform" in final_check_url and not success:
            if desktop_handle_choose_confirm_way(driver, email=email, email_password=email_password, flow_type=flow_type):
                time.sleep(3)
                cookies = driver.get_cookies()
                if any(c.get('name') == 'c_user' for c in cookies):
                    success = True
            elif desktop_handle_try_another_way(driver, email=email, email_password=email_password, flow_type=flow_type):
                time.sleep(3)
                cookies = driver.get_cookies()
                if any(c.get('name') == 'c_user' for c in cookies):
                    success = True
            elif desktop_find_email_otp_input(driver):
                if desktop_handle_email_otp(driver, email=email, email_password=email_password, flow_type=flow_type):
                    time.sleep(3)
                    cookies = driver.get_cookies()
                    if any(c.get('name') == 'c_user' for c in cookies):
                        success = True
            if not success:
                print(f"[Thread-{flow_type}] [{username}] ⚠️ URL chuyển đến auth_platform ({driver.current_url}) nhưng không thể xác minh.")
                return False

        # 7. Sau khi success → check modal "Nhớ mật khẩu" + về trang chủ + đổi ngôn ngữ
        if success:
            # Cập nhật cookie mới vào accounts.json nếu có bật tùy chọn GetCookieOnLogin
            try:
                if is_get_cookie_on_login_enabled():
                    cookies = driver.get_cookies()
                    cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                    if 'c_user' in cookie_dict:
                        new_cookie_str = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
                        from utils.file_utils import update_account_cookie
                        update_account_cookie(username, new_cookie_str)
                        print(f"[{username}] Đã cập nhật cookie mới vào accounts.json thành công!")
            except Exception:
                pass

            time.sleep(random.uniform(2.0, 4.0))

            # Kiểm tra modal "Nhớ mật khẩu" và click OK nếu có
            try:
                nho_mk = driver.find_elements(By.XPATH,
                    "//h3[.//span[contains(normalize-space(), 'Nhớ mật khẩu') "
                    "or contains(normalize-space(), 'Save password') "
                    "or contains(normalize-space(), 'Remember password')]]"
                )
                if nho_mk and any(el.is_displayed() for el in nho_mk):
                    print(f"[{username}] Phát hiện modal 'Nhớ mật khẩu', đang click OK...")
                    ok_btn = None
                    for xp in [
                        "//div[@aria-label='OK'][@role='button']",
                        "//div[@role='button'][.//span[normalize-space()='OK']]",
                    ]:
                        els = driver.find_elements(By.XPATH, xp)
                        for el in els:
                            if el.is_displayed() and el.get_attribute('aria-disabled') != 'true':
                                ok_btn = el
                                break
                        if ok_btn: break

                    if ok_btn:
                        driver.execute_script("arguments[0].scrollIntoView({behavior:'smooth', block:'center'});", ok_btn)
                        time.sleep(random.uniform(0.5, 1.2))
                        ActionChains(driver).move_to_element(ok_btn).perform()
                        time.sleep(random.uniform(0.3, 0.8))
                        _js_click(ok_btn)
                        print(f"[{username}] Đã click OK 'Nhớ mật khẩu'!")
                    time.sleep(random.uniform(1.0, 2.0))
            except Exception as e_mk:
                pass  # modal không bắt buộc, bỏ qua lỗi

            existing_lang = get_account_language(username, driver=driver)
            if existing_lang:
                print(f"[{username}] Cột ngôn ngữ đã có '{existing_lang}', bỏ qua đổi/cập nhật ngôn ngữ.")
            else:
                print(f"[{username}] Chuyển về trang chủ để kiểm tra ngôn ngữ...")
                driver.get("https://www.facebook.com/")
                time.sleep(random.uniform(8.0, 12.0))

                check_and_change_language_to_vi(driver, username)
                time.sleep(random.uniform(2.0, 4.0))

            return True

        # Hết max_wait hoặc gặp checkpoint → thử soft checkpoint
        if check_checkpoint(driver):
            from utils.helpers import is_soft_checkpoint
            if is_soft_checkpoint(driver):
                driver.get("https://www.facebook.com/")
                time.sleep(5)
                if not check_checkpoint(driver):
                    print(f"[{username}] ✅ Login thành công.")
                    existing_lang = get_account_language(username, driver=driver)
                    if existing_lang:
                        print(f"[{username}] Cột ngôn ngữ đã có '{existing_lang}', bỏ qua đổi/cập nhật ngôn ngữ.")
                    else:
                        time.sleep(random.uniform(10.0, 15.0))
                        check_and_change_language_to_vi(driver, username)
                        time.sleep(10)
                    return True

        print(f"[{username}] ❌ Login thất bại.")
        return False

    except Exception as e:
        print(f"[{username}] ❌ Login thất bại: {e}")
        return False

def verify_and_relogin(driver, uid, cfg):
    curr_url = driver.current_url or ""
    cookies = driver.get_cookies()
    is_logged_in = False
    if any(c['name'] == 'c_user' for c in cookies):
        if "login" not in curr_url and "checkpoint" not in curr_url:
            is_logged_in = True
            
    if is_logged_in:
        # Trường hợp ĐÃ LOGIN TỪ TRƯỚC: lấy và cập nhật cookie nếu có bật tùy chọn GetCookieOnLogin
        try:
            if is_get_cookie_on_login_enabled(cfg):
                cookie_dict = {c['name']: c['value'] for c in cookies if 'name' in c and 'value' in c}
                if 'c_user' in cookie_dict:
                    cookie_str = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
                    from utils.file_utils import update_account_cookie
                    print(f"[{uid}] Trình duyệt đã login từ trước. Đang lấy và cập nhật cookie mới vào accounts.json...")
                    update_account_cookie(uid, cookie_str)
                    print(f"[{uid}] Đã cập nhật cookie thành công!")
        except Exception as e:
            print(f"[{uid}] Lỗi khi lấy hoặc lưu cookie: {e}")

        # Kiểm tra ngôn ngữ và cập nhật / đổi sang tiếng Việt nếu cần (chỉ khi cột ngôn ngữ còn trống)
        try:
            existing_lang = get_account_language(uid, driver=driver, task_config=cfg)
            if existing_lang:
                print(f"[{uid}] Cột ngôn ngữ đã có '{existing_lang}', bỏ qua đổi/cập nhật ngôn ngữ.")
            else:
                check_and_change_language_to_vi(driver, uid, task_config=cfg)
        except Exception as e:
            print(f"[{uid}] Lỗi khi kiểm tra/đổi ngôn ngữ: {e}")

        return True

    print(f"[{uid}] Phát hiện mất phiên đăng nhập, tiến hành login lại...")
    acc_infos = cfg.get("SelectedAccountsInfo", []) or cfg.get("Accounts", [])
    password = ""
    fa2 = ""
    cookie_str = ""
    email = ""
    email_password = ""
    account_line = ""
    for line in acc_infos:
        parts = line.split("|")
        if len(parts) > 0 and parts[0] == uid:
            account_line = line
            if len(parts) > 1: password = parts[1].strip()
            if len(parts) > 2:
                for idx, p in enumerate(parts[2:], start=2):
                    p = p.strip()
                    if "c_user=" in p or "sb=" in p or "datr=" in p or ";" in p:
                        cookie_str = p
                    elif not fa2 and p.isalnum() and len(p) >= 10 and "@" not in p:
                        fa2 = p
                    elif not email and "@" in p and "." in p:
                        email = p
                        if not email_password and idx + 1 < len(parts):
                            email_password = parts[idx + 1].strip()
            break
    
    login_method = 0
    try:
        curr = os.getcwd()
        for _ in range(4):
            candidate = os.path.join(curr, "settings.json")
            if os.path.exists(candidate):
                with open(candidate, "r", encoding="utf-8") as f:
                    settings_data = json.load(f)
                    login_method = settings_data.get("loginMethod", 0)
                break
            curr = os.path.dirname(curr)
    except Exception:
        pass

    res = False
    if login_method == 1 or login_method == 2:
        if cookie_str:
            print(f"[{uid}] Đăng nhập lại bằng Cookie...")
            driver.delete_all_cookies()
            expiry_time = int(time.time()) + (365 * 24 * 3600)
            for c in cookie_str.split(";"):
                c = c.strip()
                if not c: continue
                if "=" in c:
                    k, v = c.split("=", 1)
                    k = k.strip()
                    v = v.strip()
                    if k.lower() != "useragent":
                        try:
                            driver.add_cookie({
                                "name": k,
                                "value": v,
                                "domain": ".facebook.com",
                                "path": "/",
                                "expiry": expiry_time
                            })
                        except Exception: pass
            driver.refresh()
            time.sleep(5)
            curr_url_after = driver.current_url or ""
            cookies_after = driver.get_cookies()
            if any(c['name'] == 'c_user' for c in cookies_after) and "login" not in curr_url_after and "checkpoint" not in curr_url_after:
                res = True
                try:
                    existing_lang = get_account_language(uid, driver=driver, task_config=cfg)
                    if existing_lang:
                        print(f"[{uid}] Cột ngôn ngữ đã có '{existing_lang}', bỏ qua đổi/cập nhật ngôn ngữ.")
                    else:
                        check_and_change_language_to_vi(driver, uid, task_config=cfg)
                except Exception as e:
                    print(f"[{uid}] Lỗi khi kiểm tra/đổi ngôn ngữ: {e}")
            
            if not res:
                if login_method == 2:
                    print(f"[{uid}] Chuyển sang Username/Password (Chế độ Tự động)...")
                    res = login_with_credentials(driver, uid, password, fa2_secret=fa2, email=email, email_password=email_password, account_line=account_line)
        else:
            if login_method == 1:
                print(f"[{uid}] Đã chọn Login Cookie nhưng không tìm thấy cookie cho tài khoản này.")
            elif login_method == 2:
                print(f"[{uid}] Không có cookie, chuyển sang Username/Password (Chế độ Tự động)...")
                res = login_with_credentials(driver, uid, password, fa2_secret=fa2, email=email, email_password=email_password, account_line=account_line)
    else:
        print(f"[{uid}] Đăng nhập lại bằng Username/Password...")
        res = login_with_credentials(driver, uid, password, fa2_secret=fa2, email=email, email_password=email_password, account_line=account_line)

    if not res or res in ["BLOCKED_LOGIN", "INVALID_REQUEST"]:
        print(f"[{uid}] Đăng nhập lại thất bại, bỏ qua task này.")
        return False
    print(f"[{uid}] Đăng nhập lại thành công!")
    return True
