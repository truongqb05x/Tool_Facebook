import time
from selenium.webdriver.common.by import By

from actions.m_facebook.login.clicker import click_dismiss_button_reliably


AUTOMATED_BEHAVIOR_KEYWORDS = [
    # Tiếng Anh
    "automated behavior", "suspect automated behavior", "automated activity",
    # Tiếng Việt
    "hành vi tự động", "nghi ngờ hành vi tự động", "hoạt động tự động",
    # Tiếng Tây Ban Nha
    "comportamiento automatizado", "actividad automatizada", "sospechamos que se produjo",
    # Tiếng Bồ Đào Nha
    "comportamento automatizado", "atividade automatizada", "suspeitamos de comportamento",
    # Tiếng Pháp
    "comportement automatisé", "activité automatisée", "soupçonnons un comportement",
    # Tiếng Nga
    "автоматизированные действия", "подозрение на автоматизированные", "автоматизированное поведение",
    # Tiếng Đức
    "automatisiertes verhalten", "automatisierte aktivität", "vermuten automatisiertes",
    # Tiếng Indonesia
    "perilaku otomatis", "aktivitas otomatis", "mencurigai adanya perilaku",
    # Tiếng Ả Rập
    "سلوك آلي", "نشاط آلي", "نشتبه في وجود سلوك",
    # Tiếng Trung
    "自动行为", "自动化行为", "自动操作行为",
    # Tiếng Nhật
    "自動化された動作", "自動アクティビティ", "自動化されたアクティビティ",
    # Tiếng Hàn
    "자동화된 동작", "자동화된 활동", "자동화된 행동",
    # Tiếng Thái
    "พฤติกรรมอัตโนมัติ", "กิจกรรมอัตโนมัติ",
    # Tiếng Ý & Thổ Nhĩ Kỳ & Ba Lan
    "comportamento automatizzato", "otomatik davranış", "zautomatyzowane zachowania"
]


def is_automated_or_checkpoint_url(url: str) -> bool:
    """
    Kiểm tra nhanh URL có phải là URL checkpoint hoặc cảnh báo hành vi tự động không:
    - Chứa id checkpoint 601051028565049
    - Chứa 'checkpoint'
    - Chứa 'automated'
    - Chứa 'suspect'
    """
    if not url:
        return False
    u = url.lower()
    return (
        "601051028565049" in u
        or "checkpoint" in u
        or "automated" in u
        or "suspect" in u
    )


def is_save_device_url(url: str) -> bool:
    """
    Kiểm tra URL có phải là màn hình save-device không:
    - Chứa 'save-device'
    - Chứa 'save_device'
    """
    if not url:
        return False
    u = url.lower()
    return "save-device" in u or "save_device" in u


def find_suspect_automated_behavior_modal(driver, uid="", flow_type="0"):
    """
    Kiểm tra và tìm nút Dismiss trên modal/checkpoint cảnh báo hành vi tự động:
    'We suspect automated behavior on your account' (Checkpoint 601051028565049)
    Tối ưu: Chỉ khi URL thỏa mãn điều kiện checkpoint/suspect mới bắt đầu quét tìm nút.
    """
    try:
        curr_url = (driver.current_url or "").lower()

        # Tối ưu hóa: Nếu URL KHÔNG thỏa mãn điều kiện checkpoint/automated/suspect/601051028565049
        # thì bỏ qua ngay lập tức, không tốn tài nguyên quét danh sách selector
        if not is_automated_or_checkpoint_url(curr_url):
            return None

        try:
            driver.switch_to.default_content()
        except Exception:
            pass

        # 2. Selector chuẩn xác cho nút DISMISS đa ngôn ngữ
        dismiss_selectors = [
            # Khớp trực tiếp thuộc tính value / text Dismiss
            "button[value='Dismiss']",
            "button[value='dismiss']",
            "button[data-sigil='touchable'][value='Dismiss']",
            "//button[translate(normalize-space(@value), 'DISMISS', 'dismiss')='dismiss']",
            "//button[contains(translate(., 'DISMISS', 'dismiss'), 'dismiss') or contains(translate(@value, 'DISMISS', 'dismiss'), 'dismiss')]",
            "//*[@role='button'][contains(translate(., 'DISMISS', 'dismiss'), 'dismiss')]",
            "//a[contains(translate(., 'DISMISS', 'dismiss'), 'dismiss')]",
            "//*[contains(translate(text(), 'DISMISS', 'dismiss'), 'dismiss')]/ancestor::*[@role='button' or self::button or self::a][1]",
            "//button[contains(., 'Dismiss') or contains(@value, 'Dismiss')]",
            "//div[@role='button'][contains(., 'Dismiss')]",
            "//span[contains(text(), 'Dismiss')]/ancestor::button",

            # Tiếng Việt: Bỏ qua / Đóng
            "//button[@value='Bỏ qua' or contains(., 'Bỏ qua') or contains(., 'Đóng')]",
            "//span[contains(text(), 'Bỏ qua') or contains(text(), 'Đóng')]/ancestor::button",
            "//*[@role='button'][contains(., 'Bỏ qua') or contains(., 'Đóng')]",

            # Tiếng Tây Ban Nha / Bồ Đào Nha / Pháp
            "//button[contains(translate(., 'DESCARTAR', 'descartar'), 'descartar') or contains(., 'Dispensar') or contains(., 'Ignorer') or contains(., 'Cerrar') or contains(., 'Fermer')]",

            # Tiếng Nga
            "//button[contains(., 'Закрыть') or contains(., 'Пропустить') or contains(., 'Отклонить')]",

            # Tiếng Đức
            "//button[contains(., 'Verwerfen') or contains(., 'Schließen')]",

            # Tiếng Indonesia / Malaysia
            "//button[contains(., 'Tutup') or contains(., 'Abaikan')]",

            # Tiếng Ả Rập
            "//button[contains(., 'تجاهل') or contains(., 'إغلاق')]",

            # Tiếng Trung
            "//button[contains(., '忽略') or contains(., '关闭')]",

            # Tiếng Nhật
            "//button[contains(., '閉じる') or contains(., '無視')]",

            # Tiếng Hàn
            "//button[contains(., '닫기') or contains(., '무시')]",

            # Tiếng Thái
            "//button[contains(., 'ปิด') or contains(., 'ละเว้น')]",

            # Tiếng Ý / Thổ Nhĩ Kỳ / Ba Lan
            "//button[contains(., 'Ignora') or contains(., 'Chiudi') or contains(., 'Kapat') or contains(., 'Odrzuć')]"
        ]

        # Bổ sung các selector form checkpoint khi ở context checkpoint
        dismiss_selectors.extend([
            "//form[contains(@action, 'checkpoint')]//button[@type='submit']",
            "//form[contains(@action, 'checkpoint')]//button",
            "//form[contains(@action, 'checkpoint')]//input[@type='submit']",
            "div._857a button",
            "article._55wr div._857a button",
            "//div[contains(@class, '_857a')]//button",
            "//div[contains(@class, '_857a')]//*[@role='button']",
            "//article[contains(@class, '_55wr')]//button[@type='submit']",
            "//article[contains(@class, '_55wr')]//button[contains(@class, '_54k8')]"
        ])

        for sel in dismiss_selectors:
            try:
                if sel.startswith("//"):
                    found = driver.find_elements(By.XPATH, sel)
                else:
                    found = driver.find_elements(By.CSS_SELECTOR, sel)
                for btn in found:
                    try:
                        if btn.is_displayed():
                            return btn
                    except Exception:
                        pass
            except Exception:
                pass

        cand_btns = (
            driver.find_elements(By.CSS_SELECTOR, "div._857a button, article._55wr button[type='submit']")
            or driver.find_elements(By.XPATH, "//form[contains(@action, 'checkpoint')]//button")
            or driver.find_elements(By.XPATH, "//article[contains(@class, '_55wr')]//button")
        )
        for b in cand_btns:
            try:
                if b.is_displayed():
                    return b
            except Exception:
                pass

    except Exception:
        pass

    return None


def handle_save_device_flow(driver, uid="", flow_type="0") -> bool:
    """
    Xử lý:
    1. Khi URL chuyển đến https://m.facebook.com/login/save-device/ -> F5 / Reload trang (driver.refresh()).
    2. Sau khi F5 (hoặc khi mở trình duyệt đã login sẵn), kiểm tra URL:
       Nếu URL thỏa mãn checkpoint/suspect ("601051028565049", "checkpoint", "automated", "suspect")
       mới bắt đầu quét và nhấn nút Dismiss. Còn nếu URL không thỏa mãn thì không cần check.
    3. Tự động chuyển tiếp vào trang chủ https://m.facebook.com/ khi đã có cookie xác thực c_user.
    """
    uid_tag = f" [{uid}]" if uid else ""
    try:
        curr_url = (driver.current_url or "").lower()
        is_save_device = is_save_device_url(curr_url)
        is_automated_cp = is_automated_or_checkpoint_url(curr_url)

        # TỐI ƯU HÓA: Nếu URL KHÔNG thỏa mãn save-device và KHÔNG thỏa mãn checkpoint/suspect
        # thì bỏ qua ngay lập tức, không tốn thời gian check và nhấn.
        if not is_save_device and not is_automated_cp:
            return False

        # TRƯỜNG HỢP 1: Nếu đang ở màn hình save-device -> F5 / Reload trang theo đúng logic người dùng
        if is_save_device:
            print(f"[Thread-{flow_type}]{uid_tag} 🔄 Phát hiện màn hình save-device. Tiến hành F5 lại trang...")
            driver.refresh()
            time.sleep(3)
            curr_url = (driver.current_url or "").lower()
            is_save_device = is_save_device_url(curr_url)
            is_automated_cp = is_automated_or_checkpoint_url(curr_url)

        # Nếu sau khi F5 mà URL đã thoát vào trang chủ bình thường (không còn checkpoint hay save-device)
        if not is_save_device and not is_automated_cp:
            return True

        # TRƯỜNG HỢP 2: Nếu URL thỏa mãn checkpoint / cảnh báo hành vi tự động -> Bắt đầu check và nhấn Dismiss
        dismiss_btn = None
        if is_automated_cp:
            max_attempts = 4
            for attempt in range(1, max_attempts + 1):
                dismiss_btn = find_suspect_automated_behavior_modal(driver, uid=uid, flow_type=flow_type)
                if dismiss_btn:
                    break
                if attempt < max_attempts:
                    time.sleep(1)

            if not dismiss_btn:
                # Cố gắng fallback lần cuối lấy submit button trong form checkpoint
                try:
                    cand = driver.find_elements(By.XPATH, "//form[contains(@action, 'checkpoint')]//button | //button[@type='submit' and contains(@class, '_54k8')]")
                    for c in cand:
                        if c.is_displayed():
                            dismiss_btn = c
                            break
                except Exception:
                    pass

            if dismiss_btn:
                print(f"[Thread-{flow_type}]{uid_tag} 🎯 Phát hiện nút Dismiss (cảnh báo hành vi/checkpoint)! Đang bấm Dismiss bằng click_dismiss_button_reliably...")
                click_dismiss_button_reliably(driver, dismiss_btn, uid=uid, flow_type=flow_type)
                time.sleep(3)

                # Thử lại nếu modal vẫn còn chưa đóng
                recheck_btn = find_suspect_automated_behavior_modal(driver, uid=uid, flow_type=flow_type)
                if recheck_btn:
                    print(f"[Thread-{flow_type}]{uid_tag} 👉 Modal vẫn còn, nhấn lại nút Dismiss lần 2...")
                    click_dismiss_button_reliably(driver, recheck_btn, uid=uid, flow_type=flow_type)
                    time.sleep(2)

                # Nếu sau 2 lần bấm mà vẫn chưa thoát, thử F5 lại trang một lần nữa
                curr_url = (driver.current_url or "").lower()
                if is_automated_or_checkpoint_url(curr_url) and find_suspect_automated_behavior_modal(driver, uid=uid, flow_type=flow_type):
                    driver.refresh()
                    time.sleep(3)
                    final_btn = find_suspect_automated_behavior_modal(driver, uid=uid, flow_type=flow_type)
                    if final_btn:
                        print(f"[Thread-{flow_type}]{uid_tag} 👉 Nhấn nút Dismiss lần cuối sau khi F5...")
                        click_dismiss_button_reliably(driver, final_btn, uid=uid, flow_type=flow_type)
                        time.sleep(2)

                # BƯỚC 3: Điều hướng ngay vào m.facebook.com để làm mới trang và thoát khỏi màn hình checkpoint
                try:
                    print(f"[Thread-{flow_type}]{uid_tag} 🌐 Đã bấm Dismiss! Đang chuyển hướng vào m.facebook.com...")
                    driver.get("https://m.facebook.com/")
                    time.sleep(2)

                    # Nếu sau khi vào m.facebook.com mà vẫn hiển thị màn hình save-device -> bấm OK/Lúc khác
                    curr_url = (driver.current_url or "").lower()
                    if is_save_device_url(curr_url):
                        for sel in [
                            "//button[@value='OK' or @name='ok' or contains(translate(., 'OK', 'ok'), 'ok') or contains(., 'Lưu')]",
                            "//input[@type='submit' and (@value='OK' or contains(@value, 'OK') or contains(@value, 'Lưu'))]",
                            "//button[@type='submit' and not(contains(@value, 'Cancel')) and not(contains(@value, 'Dismiss'))]",
                            "//a[contains(@href, 'save-device') or contains(translate(., 'NOT NOW', 'not now'), 'not now') or contains(., 'Lúc khác') or contains(., 'Để sau')]",
                            "//button[contains(translate(., 'NOT NOW', 'not now'), 'not now') or contains(., 'Lúc khác')]"
                        ]:
                            try:
                                for b in driver.find_elements(By.XPATH, sel):
                                    if b.is_displayed():
                                        driver.execute_script("arguments[0].click();", b)
                                        time.sleep(2)
                                        break
                            except Exception:
                                pass
                except Exception as e_nav:
                    print(f"[Thread-{flow_type}]{uid_tag} Lỗi điều hướng m.facebook.com: {e_nav}")

                return True

        # Fallback cho màn hình save-device (nếu F5 mà vẫn ở save-device và không chuyển checkpoint)
        if is_save_device:
            time.sleep(1)

            save_device_selectors = [
                "//button[@value='OK' or @name='ok' or contains(translate(., 'OK', 'ok'), 'ok') or contains(., 'Lưu')]",
                "//input[@type='submit' and (@value='OK' or contains(@value, 'OK') or contains(@value, 'Lưu'))]",
                "//button[@type='submit' and not(contains(@value, 'Cancel')) and not(contains(@value, 'Dismiss'))]",
                "//a[contains(@href, 'save-device') or contains(translate(., 'NOT NOW', 'not now'), 'not now') or contains(., 'Lúc khác') or contains(., 'Để sau')]",
                "//button[contains(translate(., 'NOT NOW', 'not now'), 'not now') or contains(., 'Lúc khác')]"
            ]

            for sel in save_device_selectors:
                try:
                    btns = driver.find_elements(By.XPATH, sel)
                    clicked = False
                    for b in btns:
                        if b.is_displayed():
                            click_dismiss_button_reliably(driver, b, uid=uid, flow_type=flow_type)
                            clicked = True
                            time.sleep(2)
                            break
                    if clicked:
                        break
                except Exception:
                    pass

            try:
                cookies = driver.get_cookies()
                has_c_user = any(c.get("name") == "c_user" for c in cookies)
                if has_c_user and is_save_device_url(driver.current_url):
                    driver.get("https://m.facebook.com/")
                    time.sleep(2)
            except Exception:
                pass

            return True

        if dismiss_btn:
            return True

    except Exception:
        pass

    return False
