import time
from selenium.webdriver.common.by import By


def find_saved_avatar(driver):
    """
    Tìm Avatar / Ảnh đại diện của tài khoản đã lưu trên màn hình One-Tap login của m.facebook.
    Hoạt động đa ngôn ngữ:
    - data-anchor-id='replay'
    - img fbcdn trong container profile
    - div/span cursor pointer chứa img avatar
    - aria-label chứa photo, ảnh, profil, avatar, фото
    """
    try:
        selectors = [
            "//*[@data-anchor-id='replay']",
            "//*[@data-anchor-id='replay']//*[contains(@style, 'cursor: pointer') or contains(@style, 'pointer-events: auto')]",
            "//*[@data-anchor-id='replay']//img",
            "//img[contains(@src, 'fbcdn.net') and not(ancestor::*[@role='feed'])]",
            "//div[contains(@style, 'cursor: pointer')][.//img[contains(@src, 'fbcdn') or @alt='']]",
            "//*[@role='button']//img[contains(@src, 'fbcdn')]",
            "//*[@role='button'][contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'photo') or contains(@aria-label, 'ảnh') or contains(@aria-label, 'avatar') or contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'profile') or contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'profil')]",
            "//div[@role='button'][.//img]",
            "//a[@role='button'][.//img]"
        ]
        for sel in selectors:
            for el in driver.find_elements(By.XPATH, sel):
                try:
                    if el.is_displayed():
                        src = el.get_attribute("src") or ""
                        alt = el.get_attribute("alt") or ""
                        if "logo" in src.lower() or "logo" in alt.lower():
                            continue
                        return el
                except Exception:
                    pass
    except Exception:
        pass
    return None


def find_continue_button(driver):
    """Tìm nút Tiếp tục / Continue / Màu xanh Meta trên màn hình tài khoản đã lưu"""
    try:
        selectors = [
            "//div[contains(@style, 'cursor: pointer')][.//*[contains(@style, 'rgb(0, 100, 224)')]]",
            "//*[@role='button'][.//*[contains(@style, 'rgb(0, 100, 224)') or contains(@style, 'background: rgb(0, 100, 224)')]]",
            "//*[contains(@style, 'rgb(0, 100, 224)') and (@role='button' or ancestor::*[@role='button'])]",
            "//*[@role='button'][@aria-label='Tiếp tục' or @aria-label='Continue' or @aria-label='Продолжить' or @aria-label='Continuer']",
            "//*[@role='button'][.//*[contains(text(), 'Tiếp tục') or contains(text(), 'Continue') or contains(text(), 'Продолжить') or contains(text(), 'Continuer')]]",
            "//button[@type='button' or @type='submit'][contains(., 'Tiếp tục') or contains(., 'Continue')]"
        ]
        for sel in selectors:
            for el in driver.find_elements(By.XPATH, sel):
                try:
                    if el.is_displayed():
                        return el
                except Exception:
                    pass
    except Exception:
        pass
    return None


def find_password_input(driver):
    """Tìm ô nhập mật khẩu độc lập với ngôn ngữ hiển thị"""
    try:
        selectors = [
            "//input[@id='m_login_password']",
            "//input[@name='pass']",
            "//input[@name='password']",
            "//input[@type='password']",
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
    except Exception:
        pass
    return None


def check_is_wrong_credentials_modal(driver):
    """
    Kiểm tra modal báo sai thông tin đăng nhập / sai mật khẩu / bị chặn đăng nhập (Tiếng Anh, Tiếng Việt).
    Ví dụ:
    - Tiếng Anh: Incorrect password / Wrong credentials / Invalid username or password / Forgotten password
    - Tiếng Việt: Sai mật khẩu / Mật khẩu không chính xác / Thông tin đăng nhập không chính xác
    """
    try:
        err_keywords = [
            # Tiếng Anh
            "incorrect password", "wrong password", "wrong credentials", 
            "invalid username or password", "incorrect username or password", "wrong username or password",
            "we can help you log in to your account if you've forgotten your password",
            "forgotten password", "forgot password",
            # Tiếng Việt
            "sai mật khẩu", "mật khẩu không đúng", "mật khẩu không chính xác",
            "mật khẩu bạn nhập không chính xác", "thông tin đăng nhập không chính xác",
            "tên người dùng hoặc mật khẩu không đúng", "sai tên đăng nhập hoặc mật khẩu"
        ]

        exclude_keywords = [
            # Tiếng Anh
            "unexpected error", "connection error", "network error", 
            "try again later", "please try again", "something went wrong",
            # Tiếng Việt
            "lỗi kết nối", "lỗi không mong đợi", "thử lại sau", "đã xảy ra lỗi"
        ]

        containers = driver.find_elements(
            By.XPATH,
            "//*[contains(@class, 'wbloks_74')] | "
            "//*[@role='dialog'][.//*[@role='heading']] | "
            "//*[@role='dialog'][@aria-label] | "
            "//*[@role='heading'][contains(@class, 'wbloks_77') or @aria-level='2']/ancestor::div[contains(@class, 'wbloks_74') or @tabindex='-1'][1] | "
            "//div[@tabindex='-1'][@aria-label and contains(@class, 'wbloks')]"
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

        # Kiểm tra trực tiếp qua heading hoặc aria-label
        headings = driver.find_elements(
            By.XPATH,
            "//*[@role='heading'][translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz') = 'incorrect password' or contains(text(), 'Sai mật khẩu')] | "
            "//*[@aria-label='Incorrect password' or @aria-label='Sai mật khẩu' or @aria-label='Wrong credentials']"
        )
        for h in headings:
            try:
                if h.is_displayed():
                    h_text = h.text.strip() or h.get_attribute("aria-label") or "Incorrect password"
                    return h_text
            except Exception:
                pass

        ps = (driver.page_source or "").lower()
        phrases_to_check = [
            "incorrect password", "wrong credentials", "sai mật khẩu", "mật khẩu không chính xác", "mật khẩu không đúng"
        ]
        for phrase in phrases_to_check:
            if phrase in ps:
                return phrase.title()

    except Exception:
        pass
def check_has_login_form(driver):
    """
    Kiểm tra xem trang hiện tại có đang hiển thị form đăng nhập (nhập UID/Email và Mật khẩu) hay không.
    """
    try:
        curr_url = (driver.current_url or "").lower()
        if any(b in curr_url for b in ["/login", "login.php", "login_attempt"]):
            return True

        # Kiểm tra ô nhập email/UID
        email_els = driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")
        if any(el.is_displayed() for el in email_els):
            return True

        # Kiểm tra ô nhập mật khẩu
        pass_els = (
            driver.find_elements(By.ID, "m_login_password")
            or driver.find_elements(By.NAME, "pass")
            or driver.find_elements(By.XPATH, "//input[@type='password']")
        )
        if any(el.is_displayed() for el in pass_els):
            return True

        # Kiểm tra nút Đăng nhập / Log In
        login_btns = driver.find_elements(
            By.XPATH,
            "//button[@name='login'] | "
            "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập' or "
            "translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')='log in' or "
            "translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')='đăng nhập']"
        )
        if any(b.is_displayed() for b in login_btns):
            return True

        # Kiểm tra màn hình One-Tap login của tài khoản đã lưu
        if find_saved_avatar(driver) and find_continue_button(driver):
            return True

    except Exception:
        pass
    return False


def check_is_logged_in(driver, uid):
    """
    Kiểm tra tài khoản đã thực sự vào được trang chủ / feed của Facebook hay chưa.
    Không chỉ dựa vào cookie trong trình duyệt mà kiểm tra URL và phần tử UI thực tế.
    """
    try:
        curr_url = (driver.current_url or "").lower()

        # 0. Nếu đang có modal cảnh báo hành vi tự động thực sự hiển thị trên màn hình -> CHƯA ĐĂNG NHẬP (bị chặn)
        from actions.m_facebook.login.automated_modal import is_automated_or_checkpoint_url, find_suspect_automated_behavior_modal
        if is_automated_or_checkpoint_url(curr_url) and find_suspect_automated_behavior_modal(driver):
            return False

        # 0.1 Nếu đang ở màn hình nhập mã Email OTP, Phê duyệt thiết bị khác, hoặc 2FA TOTP -> CHƯA ĐĂNG NHẬP
        try:
            from actions.m_facebook.login.email_otp import find_email_otp_modal_elements
            if find_email_otp_modal_elements(driver):
                return False
        except Exception:
            pass

        try:
            from actions.m_facebook.login.other_device import find_check_other_device_modal
            if find_check_other_device_modal(driver):
                return False
        except Exception:
            pass

        if driver.find_elements(By.XPATH, "//input[@name='approvals_code' or @id='approvals_code']"):
            return False

        # 0.2 Nếu đang ở màn hình Arkose FunCaptcha -> CHƯA ĐĂNG NHẬP (phải giải captcha trước)
        try:
            from utils.funcapcha import is_facebook_security_checkpoint
            if is_facebook_security_checkpoint(driver):
                return False
        except Exception:
            pass

        # 1. Nếu URL còn ở login, checkpoint, recover, challenge... -> Chắc chắn chưa vào trang chủ
        blocked_keywords = ["/login", "checkpoint", "recover", "login_attempt", "two_step_verification", "auth_error", "challenge"]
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

        # 4. Kiểm tra cookie c_user trong trình duyệt (chỉ tin cậy khi URL không dính checkpoint/challenge)
        if not any(b in curr_url for b in ["checkpoint", "challenge", "login"]):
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
