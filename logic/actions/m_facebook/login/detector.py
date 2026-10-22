import time
from selenium.webdriver.common.by import By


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
    """
    try:
        err_keywords = [
            "неверные данные", "неверное имя пользователя", "неверный пароль",
            "wrong credentials", "invalid username or password", "incorrect username or password", "wrong username or password",
            "thông tin đăng nhập không chính xác", "tên người dùng hoặc mật khẩu không đúng", "sai tên đăng nhập hoặc mật khẩu",
            "credenciales incorrectas", "nombre de usuario o contraseña incorrectos",
            "credenciais incorretas", "nome de usuário ou senha incorretos",
            "identifiants non valides", "nom d'utilisateur ou mot de passe incorrect",
            "falsche anmeldedaten", "ungültiger benutzername oder passwort",
            "credenziali errate", "nome utente o password errati",
            "kredensial salah", "nama pengguna hoặc kata sandi salah",
            "ข้อมูลประจำตัวไม่ถูกต้อง", "凭据错误", "帳號或密碼錯誤", "用户名或密码不正确",
            "بيانات اعتماد خاطئة"
        ]

        exclude_keywords = [
            "connexion impossible", "une erreur inattendue", "unexpected error", "connection error",
            "lỗi kết nối", "lỗi không mong đợi", "error inesperado", "fehler beim verbinden",
            "errore di connessione", "ошибка соединения", "network error", "try again later",
            "thử lại sau", "réessayez", "reconnecter", "s'est produite", "please try again",
            "something went wrong", "đã xảy ra lỗi"
        ]

        containers = driver.find_elements(
            By.XPATH,
            "//*[contains(@class, 'wbloks_74')] | //*[@role='dialog'][.//*[@role='heading']]"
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
                    return c.text.replace("\n", " | ")
            except Exception:
                pass

        ps = driver.page_source
        for phrase in ["Неверные данные", "Wrong credentials", "Identifiants non valides", "Credenciales incorrectas", "Falsche Anmeldedaten"]:
            if phrase in ps:
                return phrase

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

        # 0. Nếu đang có modal cảnh báo hành vi tự động thực sự hiển thị trên màn hình -> CHƯA ĐĂNG NHẬP (bị chặn)
        from actions.m_facebook.login.automated_modal import find_suspect_automated_behavior_modal
        if find_suspect_automated_behavior_modal(driver):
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
