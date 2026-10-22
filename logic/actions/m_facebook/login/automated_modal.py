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


def find_suspect_automated_behavior_modal(driver, uid="", flow_type="0"):
    """
    Kiểm tra và tìm nút Dismiss trên modal/checkpoint cảnh báo hành vi tự động:
    'We suspect automated behavior on your account' (Checkpoint 601051028565049)
    """
    try:
        try:
            driver.switch_to.default_content()
        except Exception:
            pass

        curr_url = (driver.current_url or "").lower()
        curr_title = (driver.title or "").strip()

        # 1. Quét nội dung trang hoặc URL để xác định có đang ở màn hình cảnh báo hay không
        page_text = ""
        try:
            body = driver.find_element(By.TAG_NAME, "body")
            page_text = (body.text or "").lower()
        except Exception:
            pass

        is_suspect_context = (
            "601051028565049" in curr_url
            or "checkpoint" in curr_url
            or "automated" in curr_url
            or "suspect" in curr_url
            or "601051028565049" in page_text
            or any(kw in page_text for kw in AUTOMATED_BEHAVIOR_KEYWORDS)
        )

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

        # Nếu đang ở context Checkpoint / Cảnh báo hành vi, bổ sung thêm các selector form checkpoint
        if is_suspect_context:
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

        if is_suspect_context:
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
    2. Sau khi F5, URL chuyển thành Checkpoint 601051028565049 hoặc xuất hiện modal
       'We suspect automated behavior on your account'.
    3. Bấm nút Dismiss đa ngôn ngữ bằng click_dismiss_button_reliably.
    4. Tự động chuyển tiếp vào trang chủ https://m.facebook.com/ khi đã có cookie xác thực c_user.
    """
    uid_tag = f" [{uid}]" if uid else ""
    try:
        curr_url = (driver.current_url or "").lower()
        curr_ps_lower = (driver.page_source or "").lower()
        is_save_device = "save-device" in curr_url or "save_device" in curr_url
        has_automated_text = any(kw in curr_ps_lower for kw in AUTOMATED_BEHAVIOR_KEYWORDS)
        is_automated_cp = (
            "601051028565049" in curr_url
            or "checkpoint" in curr_url
            or "automated" in curr_url
            or "suspect" in curr_url
            or "601051028565049" in curr_ps_lower
            or has_automated_text
        )

        # BƯỚC 1: Nếu đang ở màn hình save-device -> F5 / Reload trang theo đúng logic người dùng
        if is_save_device:
            print(f"[Thread-{flow_type}]{uid_tag} 🔄 Phát hiện màn hình save-device. Tiến hành F5 lại trang...")
            driver.refresh()
            time.sleep(3)
            curr_url = (driver.current_url or "").lower()
            curr_ps_lower = (driver.page_source or "").lower()
            has_automated_text = any(kw in curr_ps_lower for kw in AUTOMATED_BEHAVIOR_KEYWORDS)
            is_automated_cp = (
                "601051028565049" in curr_url
                or "checkpoint" in curr_url
                or has_automated_text
            )

        # BƯỚC 2: Kiểm tra và tìm nút Dismiss trên modal/checkpoint cảnh báo hành vi tự động
        dismiss_btn = None
        max_attempts = 6 if (is_save_device or is_automated_cp) else 3
        for attempt in range(1, max_attempts + 1):
            dismiss_btn = find_suspect_automated_behavior_modal(driver, uid=uid, flow_type=flow_type)
            if dismiss_btn:
                break
            if attempt < max_attempts:
                time.sleep(1)

        # Nếu tìm thấy nút hoặc URL chắc chắn là checkpoint cảnh báo
        if dismiss_btn or is_automated_cp:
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
                if find_suspect_automated_behavior_modal(driver, uid=uid, flow_type=flow_type):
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
                if "save-device" in curr_url or "save_device" in curr_url:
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

        # BƯỚC 4: Fallback cho màn hình save-device (nếu F5 mà vẫn ở save-device và không chuyển checkpoint)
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
                if has_c_user and ("save-device" in (driver.current_url or "").lower()):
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
