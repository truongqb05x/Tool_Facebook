import time
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# XPath nút Tham gia nhóm trên m.facebook
_JOIN_BTN_XPATH_M = (
    "//*[@data-log-comp-type='group_mall:join_button']"
    " | //*[@role='button'][contains(@aria-label, 'Tham gia nhóm') or contains(@aria-label, 'Join group') or contains(@aria-label, 'Join Group')]"
    " | //*[@role='button'][.//*[contains(text(), 'Tham gia nhóm') or contains(text(), 'Join Group') or contains(text(), 'Tham gia') or contains(text(), 'Join')]]"
    " | //*[text()='Tham gia nhóm' or text()='Tham gia' or text()='Join group' or text()='Join Group']"
    " | //a[contains(@href, 'join') and (contains(., 'Tham gia') or contains(., 'Join'))]"
)

# XPath các nút biểu thị đã tham gia hoặc đã gửi yêu cầu trên m.facebook
_ALREADY_JOINED_XPATH_M = (
    "//*[@role='button'][@aria-label='Mời' or contains(@aria-label, 'Mời') or contains(@aria-label, 'Invite')]"
    " | //*[@role='button'][.//*[text()='Mời' or text()='Invite']]"
    " | //*[text()='Mời' or text()='Invite']"
    " | //*[@role='button'][contains(@aria-label, 'Đã tham gia') or contains(@aria-label, 'Joined')]"
    " | //*[@role='button'][contains(@aria-label, 'Hủy yêu cầu') or contains(@aria-label, 'Cancel request')]"
    " | //*[@role='button'][contains(@aria-label, 'Yêu cầu đang chờ') or contains(@aria-label, 'Pending') or contains(@aria-label, 'Đã gửi yêu cầu')]"
    " | //span[contains(text(), 'Hủy yêu cầu') or contains(text(), 'Đã tham gia') or contains(text(), 'Yêu cầu đang chờ') or contains(text(), 'Đã gửi yêu cầu')]"
    " | //span[contains(text(), 'Joined') or contains(text(), 'Pending') or contains(text(), 'Request sent') or contains(text(), 'Cancel request')]"
)


def _is_already_joined_m(driver):
    """Kiểm tra nhanh xem đã tham gia / đã gửi yêu cầu nhóm trên m.facebook hay chưa."""
    try:
        els = driver.find_elements(By.XPATH, _ALREADY_JOINED_XPATH_M)
        if els:
            return True
    except Exception:
        pass
        
    src = driver.page_source
    if any(kw in src for kw in ["Đã tham gia", "Đã gửi yêu cầu", "Hủy yêu cầu", "Yêu cầu đang chờ"]):
        return True
    if any(kw in src for kw in [">Joined<", ">Pending<", ">Request sent<", ">Cancel request<", '"Joined"', '"Pending"']):
        return True
    return False


def _handle_m_questions_modal(driver, uid, group_id):
    """
    Xử lý popup/form câu hỏi hoặc nội quy nhóm khi tham gia trên m.facebook.
    """
    try:
        # Chờ xem có form câu hỏi xuất hiện không (tối đa 5s)
        time.sleep(2)
        text_inputs = driver.find_elements(
            By.XPATH, "//textarea | //input[@type='text'] | //div[@role='textbox']"
        )
        choices = driver.find_elements(
            By.XPATH, "//input[@type='checkbox'] | //input[@type='radio'] | //*[@role='checkbox'][@aria-checked='false']"
        )

        if text_inputs or choices:
            print(f"[{uid}] 📝 Phát hiện popup câu hỏi nhóm trên m.facebook, tiến hành điền form...")
            # 1. Điền câu trả lời "ok"
            for inp in text_inputs:
                try:
                    inp.clear()
                    inp.send_keys("ok")
                    time.sleep(0.5)
                except Exception:
                    pass

            # 2. Tích chọn các checkbox đồng ý quy tắc
            for cb in choices:
                try:
                    driver.execute_script("arguments[0].click();", cb)
                    time.sleep(0.5)
                except Exception:
                    pass

            # 3. Tìm nút gửi form
            submit_xpath = (
                "//*[@role='button'][contains(., 'Gửi') or contains(., 'Nộp') or contains(., 'Hoàn tất') or "
                "contains(., 'Xác nhận') or contains(., 'Submit') or contains(., 'Done') or contains(., 'Agree')]"
                " | //button[@type='submit']"
            )
            submit_btns = driver.find_elements(By.XPATH, submit_xpath)
            if submit_btns:
                try:
                    driver.execute_script("arguments[0].click();", submit_btns[0])
                    time.sleep(2)
                    print(f"[{uid}] ✅ Đã gửi câu trả lời câu hỏi nhóm {group_id}.")
                except Exception:
                    submit_btns[0].click()
    except Exception as e:
        print(f"[{uid}] ⚠️ Lỗi khi xử lý popup câu hỏi nhóm: {e}")


def join_single_group_m(driver, wait, uid, group_id):
    """
    Thực hiện logic tham gia một nhóm cụ thể trên m.facebook.com:
    - Điều hướng đến https://m.facebook.com/groups/{group_id}
    - Kiểm tra nhóm chặn / không khả dụng (trả về "SKIP")
    - Kiểm tra nếu đã tham gia / đã gửi yêu cầu trước đó (trả về True)
    - Tìm và bấm nút 'Tham gia nhóm' (kèm scroll, retry, JS click)
    - Xử lý popup câu hỏi / nội quy nếu có
    - Trả về True nếu thành công, False nếu lỗi.
    """
    local_wait = WebDriverWait(driver, 35)

    try:
        # Chuẩn hóa URL cho m.facebook
        gid_clean = group_id.strip()
        if gid_clean.startswith("http://") or gid_clean.startswith("https://"):
            import re
            group_url = re.sub(r"https?://(www\.|m\.)?facebook\.com", "https://m.facebook.com", gid_clean)
        else:
            group_url = f"https://m.facebook.com/groups/{gid_clean}"

        print(f"[{uid}] 🌐 [m.facebook] Đang chuyển hướng đến nhóm: {group_url}")
        driver.get(group_url)

        # Chờ trình duyệt tải xong
        try:
            local_wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        except Exception:
            pass

        # Thêm delay ngẫu nhiên nhỏ tránh hit dồn
        time.sleep(random.uniform(1.5, 3.0))

        # Kiểm tra nhóm bị chặn hoặc không khả dụng
        current_url = driver.current_url
        if f"facebook.com/{gid_clean}" in current_url and "/groups/" not in current_url:
            print(f"[{uid}] 🚫 Nhóm {gid_clean} bị chặn hoặc không khả dụng (URL: {current_url}). Bỏ qua ID này.")
            return "SKIP"

        src = driver.page_source
        if any(kw in src for kw in ["Nội dung này hiện không khả dụng", "This content isn't available", "Trang không tìm thấy"]):
            print(f"[{uid}] 🚫 Nhóm {gid_clean} không tồn tại hoặc bị xóa. Bỏ qua.")
            return "SKIP"

        # Kiểm tra trước xem đã join hoặc gửi yêu cầu chưa
        if _is_already_joined_m(driver):
            print(f"[{uid}] ℹ️ Đã tham gia hoặc đã gửi yêu cầu nhóm {gid_clean} từ trước.")
            return True

        click_success = False

        for attempt in range(3):
            try:
                # Quét nút 'Tham gia nhóm'
                join_buttons = driver.find_elements(By.XPATH, _JOIN_BTN_XPATH_M)
                if not join_buttons:
                    # Kiểm tra lại xem có nút 'Mời' hay đã join chưa
                    if _is_already_joined_m(driver):
                        return True
                    time.sleep(2)
                    continue

                join_btn = join_buttons[0]
                
                # Ưu tiên lấy container click phù hợp trên m.facebook
                try:
                    target = join_btn.find_element(By.XPATH, "./ancestor-or-self::*[@role='button' or @data-focusable='true'][1]")
                except Exception:
                    target = join_btn

                # Scroll đến nút
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});", target)
                    time.sleep(1)
                except Exception:
                    pass

                # Thử Click
                try:
                    driver.execute_script("arguments[0].click();", target)
                    click_success = True
                except Exception:
                    try:
                        target.click()
                        click_success = True
                    except Exception:
                        from selenium.webdriver.common.action_chains import ActionChains
                        ActionChains(driver).move_to_element(target).pause(0.5).click().perform()
                        click_success = True

                if click_success:
                    print(f"[{uid}] ✅ [m.facebook] Đã bấm nút 'Tham gia nhóm' thành công (Lần thử {attempt + 1})!")
                    time.sleep(3)
                    # Xử lý popup câu hỏi nếu xuất hiện
                    _handle_m_questions_modal(driver, uid, gid_clean)
                    break

            except Exception as e:
                err_str = str(e).lower()
                if _is_already_joined_m(driver):
                    return True
                if "stale" in err_str or "not interactable" in err_str:
                    time.sleep(2)
                else:
                    time.sleep(2)

        if not click_success:
            if _is_already_joined_m(driver):
                return True
            print(f"[{uid}] ❌ [m.facebook] Không tìm thấy nút tham gia cho nhóm {gid_clean} sau 3 lần thử.")
            return False

        return True

    except Exception as e:
        print(f"[{uid}] ❌ [m.facebook] Lỗi không xác định khi xử lý group {group_id}: {e}")
        return False
