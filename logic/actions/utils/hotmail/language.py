import time
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

try:
    from .constants import OPTIONS_TIME_LANG_URL
except ImportError:
    from constants import OPTIONS_TIME_LANG_URL


def check_is_outlook_vietnamese(driver):
    """
    Kiểm tra nhanh xem giao diện hòm thư Outlook hiện tại đã là Tiếng Việt chưa.
    Không cần chuyển trang sang cài đặt để tiết kiệm thời gian.
    Trả về: (is_vi: bool, reason: str)
    """
    try:
        # 1. Kiểm tra lang của thẻ <html>
        lang = (driver.execute_script("return document.documentElement.lang || '';") or "").lower().strip()
        if lang.startswith("vi"):
            return True, f"html lang='{lang}'"

        # 2. Kiểm tra các phần tử đặc trưng Tiếng Việt trên giao diện Outlook
        vi_elements = driver.find_elements(
            By.XPATH,
            "//*[contains(text(), 'Hộp thư đến') or contains(text(), 'Thư rác') or contains(text(), 'Thư đã gửi') or "
            "contains(text(), 'Mục đã xóa') or contains(text(), 'Bản thảo') or "
            "contains(@aria-label, 'Hộp thư đến') or contains(@aria-label, 'Thư rác') or "
            "contains(@placeholder, 'Tìm kiếm')]"
        )
        for el in vi_elements:
            try:
                if el.is_displayed():
                    txt = el.text.strip() or el.get_attribute("aria-label") or el.get_attribute("placeholder") or ""
                    if txt:
                        return True, f"phần tử UI '{txt}'"
            except Exception:
                pass

        # 3. Kiểm tra văn bản trong body
        try:
            body_text = (driver.find_element(By.TAG_NAME, "body").text or "").lower()
            if "hộp thư đến" in body_text or "thư rác" in body_text:
                return True, "văn bản hòm thư 'Hộp thư đến / Thư rác'"
        except Exception:
            pass

    except Exception:
        pass
    return False, ""


def change_outlook_language_to_vietnamese(driver, flow_type):
    """
    Truy cập cài đặt ngôn ngữ và chuyển về Tiếng Việt (Việt Nam) nếu chưa phải Tiếng Việt.
    Nếu đã là Tiếng Việt thì quay về trang chủ không cần đổi.
    """
    try:
        driver.get(OPTIONS_TIME_LANG_URL)
        time.sleep(random.uniform(3.0, 4.5))

        # Chờ nút chọn ngôn ngữ (cultureSelectId) xuất hiện
        try:
            lang_btn = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "cultureSelectId"))
            )
        except Exception:
            btns = driver.find_elements(By.CSS_SELECTOR, "button#cultureSelectId, [id*='cultureSelect']")
            lang_btn = btns[0] if btns else None

        if not lang_btn:
            print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy nút cultureSelectId, quay về trang chủ.")
            driver.get("https://outlook.live.com/mail/")
            return

        current_lang = (lang_btn.text or lang_btn.get_attribute("value") or "").strip()
        print(f"[Thread-{flow_type}] Ngôn ngữ hiện tại trong cài đặt: '{current_lang}'")

        # Nếu đã là Tiếng Việt rồi thì không cần đổi nữa, quay lại trang chủ
        if "tiếng việt" in current_lang.lower() or "tieng viet" in current_lang.lower() or "vietnamese" in current_lang.lower():
            print(f"[Thread-{flow_type}] ✅ Ngôn ngữ đã là Tiếng Việt, không cần đổi nữa.")
            driver.get("https://outlook.live.com/mail/")
            time.sleep(2)
            return

        # Kiểm tra xem dropdown đã mở sẵn chưa để tránh bấm 2 lần làm đóng menu
        is_expanded = lang_btn.get_attribute("aria-expanded") == "true"
        if not is_expanded:
            print(f"[Thread-{flow_type}] Đang nhấp mở dropdown ngôn ngữ (1 lần duy nhất)...")
            time.sleep(random.uniform(0.8, 1.2))
            driver.execute_script("arguments[0].click();", lang_btn)
            time.sleep(random.uniform(1.5, 2.2))
        else:
            print(f"[Thread-{flow_type}] Dropdown ngôn ngữ đã ở trạng thái mở sẵn.")

        # Đợi danh sách option xuất hiện
        time.sleep(random.uniform(1.2, 2.0))

        # Tìm container cuộn (listbox)
        listbox_els = driver.find_elements(By.CSS_SELECTOR, "div[role='listbox'], [role='listbox'], .fui-Dropdown__listbox")
        listbox = listbox_els[0] if listbox_els else None

        # Hàm tìm tùy chọn Tiếng Việt (Việt Nam)
        def find_vietnamese_opt():
            vn_opts = driver.find_elements(
                By.XPATH,
                "//*[@role='option'][contains(., 'Tiếng Việt') or contains(., 'Tieng Viet') or contains(., 'Vietnamese')]"
            )
            if vn_opts:
                return vn_opts[0]
            return None

        target_opt = find_vietnamese_opt()

        # Lướt cuộn từ từ trong menu để tìm Tiếng Việt
        # Vì Tiếng Việt (chữ 'T') nằm ở phía dưới 'español' (chữ 'E') theo thứ tự alphabet
        if listbox:
            # Lướt cuộn xuống dưới
            for _ in range(35):
                driver.execute_script("arguments[0].scrollTop += 140;", listbox)
                time.sleep(0.18)
                target_opt = find_vietnamese_opt()
                if target_opt and target_opt.is_displayed():
                    break

            # Nếu lướt xuống chưa thấy, thử lướt cuộn lên trên
            if not target_opt or not target_opt.is_displayed():
                for _ in range(35):
                    driver.execute_script("arguments[0].scrollTop -= 140;", listbox)
                    time.sleep(0.18)
                    target_opt = find_vietnamese_opt()
                    if target_opt and target_opt.is_displayed():
                        break

        # Khi đã tìm thấy mục Tiếng Việt, thực hiện cuộn mượt và click
        if target_opt:
            opt_title = target_opt.text.strip()
            try:
                driver.execute_script("""
                    var el = arguments[0];
                    var container = arguments[1] || el.closest('[role="listbox"]') || el.parentElement;
                    if (container) {
                        var targetY = el.offsetTop - (container.clientHeight / 2);
                        container.scrollTo({ top: targetY, behavior: 'smooth' });
                    } else {
                        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    }
                """, target_opt, listbox)
                time.sleep(random.uniform(1.2, 1.8))
            except Exception:
                pass

            # Click chọn Tiếng Việt
            try:
                target_opt.click()
            except Exception:
                driver.execute_script("arguments[0].click();", target_opt)
            print(f"[Thread-{flow_type}] ✅ Đã chọn '{opt_title}'.")
            time.sleep(random.uniform(1.5, 2.5))

            # Nhận diện nút Lưu độc lập với ngôn ngữ (dựa vào cấu trúc DOM tabpanel và class primary button)
            save_btn = None
            # Ưu tiên 1: Nút đầu tiên trong container nút tác vụ .Xut6I của tabpanel (nút 1 = Lưu/Save, nút 2 = Bỏ/Cancel)
            action_btns = driver.find_elements(
                By.CSS_SELECTOR,
                "div[role='tabpanel'] div[class*='Xut6I'] button, div[role='tabpanel'] .Xut6I button"
            )
            visible_action = [b for b in action_btns if b.is_displayed()]
            if visible_action:
                save_btn = visible_action[0]

            # Ưu tiên 2: Nút có class Fluent UI primary button (___dhqv000 hoặc ffp7eso) trong tabpanel
            if not save_btn:
                primary_btns = driver.find_elements(
                    By.CSS_SELECTOR,
                    "div[role='tabpanel'] button.___dhqv000, div[role='tabpanel'] button.ffp7eso, button.___dhqv000"
                )
                visible_primary = [b for b in primary_btns if b.is_displayed()]
                if visible_primary:
                    save_btn = visible_primary[0]

            # Ưu tiên 3: Quét theo danh sách từ khóa đa ngôn ngữ
            if not save_btn:
                kw_btns = driver.find_elements(
                    By.XPATH,
                    "//div[@role='tabpanel']//button[normalize-space(text())='Lưu' or normalize-space(text())='Save' or "
                    "normalize-space(text())='Guardar' or normalize-space(text())='Speichern' or "
                    "normalize-space(text())='Enregistrer' or normalize-space(text())='Сохранить' or "
                    "normalize-space(text())='Salvar' or normalize-space(text())='Aceptar']"
                )
                visible_kw = [b for b in kw_btns if b.is_displayed()]
                if visible_kw:
                    save_btn = visible_kw[0]

            if save_btn:
                btn_title = save_btn.text.strip() or "Save/Lưu"
                print(f"[Thread-{flow_type}] 💾 Đang bấm nút Lưu ('{btn_title}')...")
                time.sleep(random.uniform(0.8, 1.5))
                try:
                    save_btn.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", save_btn)
                time.sleep(random.uniform(2.5, 4.0))
                print(f"[Thread-{flow_type}] ✅ Đã lưu cài đặt ngôn ngữ Tiếng Việt thành công.")
            else:
                print(f"[Thread-{flow_type}] ℹ️ Không phát hiện nút Lưu riêng hoặc đã tự động áp dụng.")

        else:
            print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy tùy chọn Tiếng Việt trong dropdown.")

        # Quay lại trang chủ
        driver.get("https://outlook.live.com/mail/")
        time.sleep(2)

    except Exception as e:
        print(f"[Thread-{flow_type}] ❌ Lỗi khi đổi ngôn ngữ: {e}")
        try:
            driver.get("https://outlook.live.com/mail/")
        except Exception:
            pass
