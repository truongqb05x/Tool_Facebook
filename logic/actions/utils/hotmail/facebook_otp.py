import time
import random
import re
import datetime
from selenium.webdriver.common.by import By

try:
    from .session import handle_mailbox_popups
except ImportError:
    from session import handle_mailbox_popups


def extract_otp_code(text):
    """Trích xuất mã OTP Facebook từ tiêu đề, aria-label hoặc nội dung thư"""
    if not text:
        return None
    # Các pattern trích xuất mã OTP Facebook (6-8 chữ số)
    patterns = [
        r'(\d{6,8})\s+là mã',
        r'(?:mã bảo mật|mã xác nhận)[:\s]*(\d{6,8})\b',
        r'mã[:\s]*(\d{6,8})\b',
        r'Facebook[:\s]*(\d{6,8})\b',
        r'(\d{6,8})\s+is your',
        r'(?:security code|código)[:\s]*(\d{6,8})\b',
        r'\b(\d{6,8})\b'
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE)
        if m:
            return m.group(1)
    return None


def parse_email_time(time_str, aria_label=""):
    """
    Phân tích chuỗi thời gian của Outlook thành đối tượng datetime để so sánh.
    Hỗ trợ các định dạng:
    - YYYY-MM-DD HH:MM (ví dụ: '周三 2026-10-21 10:01' hoặc '2026-10-21 10:01')
    - DD/MM/YYYY HH:MM (ví dụ: 'T6 27/02/2026 21:20' hoặc '21/10/2026 10:01')
    - HH:MM (ví dụ: '10:01', '9:20 PM')
    """
    text_to_search = f"{time_str} {aria_label}".strip()
    if not text_to_search:
        return None

    now = datetime.datetime.now()

    # 1. Định dạng năm/tháng/ngày: YYYY-MM-DD HH:MM hoặc YYYY/MM/DD HH:MM (rất phổ biến trong Outlook Tiếng Trung / Quốc tế)
    m_iso = re.search(
        r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?',
        text_to_search
    )
    if m_iso:
        y, m, d, h, minute = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)), int(m_iso.group(4)), int(m_iso.group(5))
        try:
            return datetime.datetime(y, m, d, h, minute)
        except Exception:
            pass

    # 2. Định dạng ngày/tháng/năm: DD/MM/YYYY HH:MM (Việt Nam / Anh / Tây Ban Nha)
    m_full = re.search(
        r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*([apAP][mM]|[cC][hH]|[sS][aA]))?',
        text_to_search
    )
    if m_full:
        d, m, y, h, minute = int(m_full.group(1)), int(m_full.group(2)), int(m_full.group(3)), int(m_full.group(4)), int(m_full.group(5))
        ampm = m_full.group(7)
        if ampm:
            ampm_lower = ampm.lower()
            if ('pm' in ampm_lower or 'ch' in ampm_lower) and h < 12:
                h += 12
            elif ('am' in ampm_lower or 'sa' in ampm_lower) and h == 12:
                h = 0
        try:
            return datetime.datetime(y, m, d, h, minute)
        except ValueError:
            try:
                return datetime.datetime(y, d, m, h, minute)
            except Exception:
                pass

    # 3. Định dạng ngày/tháng/năm và giờ:phút tách biệt
    m_date = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', text_to_search)
    m_time = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*([apAP][mM]|[cC][hH]|[sS][aA]))?', text_to_search)

    h = 0
    minute = 0
    if m_time:
        h = int(m_time.group(1))
        minute = int(m_time.group(2))
        ampm = m_time.group(4)
        if ampm:
            ampm_lower = ampm.lower()
            if ('pm' in ampm_lower or 'ch' in ampm_lower) and h < 12:
                h += 12
            elif ('am' in ampm_lower or 'sa' in ampm_lower) and h == 12:
                h = 0

    if m_date:
        d, m, y = int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3))
        try:
            return datetime.datetime(y, m, d, h, minute)
        except ValueError:
            try:
                return datetime.datetime(y, d, m, h, minute)
            except Exception:
                pass

    # 4. Chỉ có giờ:phút (thường là email đến trong ngày hôm nay)
    if m_time:
        return datetime.datetime(now.year, now.month, now.day, h, minute)

    return None


def calculate_age_minutes(dt):
    """
    Tính số phút từ lúc nhận email tới thời điểm hiện tại.
    Tự động đối chiếu cả giờ máy tính (Local) và giờ UTC (múi giờ mặc định của Hotmail/Microsoft)
    để không bị loại trừ nhầm do chênh lệch múi giờ (ví dụ GMT+7 vs UTC).
    """
    if not dt:
        return 999.0

    now_local = datetime.datetime.now()
    now_utc = datetime.datetime.utcnow()

    diff_local = (now_local - dt).total_seconds() / 60.0
    diff_utc = (now_utc - dt).total_seconds() / 60.0

    # Lấy giá trị chênh lệch nhỏ nhất (gần mốc hiện tại nhất)
    if abs(diff_utc) < abs(diff_local):
        return diff_utc
    return diff_local


def switch_to_outlook_tab(driver, flow_type, tab_type):
    """
    Chuyển đổi giữa tab 'focused' (Ưu tiên) và 'other' (Khác).
    Hỗ trợ đa ngôn ngữ (Tiếng Việt, Tiếng Anh, Tiếng Trung, Tiếng Tây Ban Nha).
    """
    if tab_type == 'focused':
        selector = "//button[@role='tab' and (@value='focused' or contains(., 'Ưu tiên') or contains(., 'Focused') or contains(., '重点') or contains(., 'Prioritarios'))]"
        label_vn = "Ưu tiên"
    else:
        selector = "//button[@role='tab' and (@value='other' or contains(., 'Khác') or contains(., 'Other') or contains(., '其它') or contains(., 'Otros'))]"
        label_vn = "Khác"

    tabs = driver.find_elements(By.XPATH, selector)
    visible_tabs = [t for t in tabs if t.is_displayed()]
    if visible_tabs:
        tab_btn = visible_tabs[0]
        is_selected = tab_btn.get_attribute("aria-selected") == "true"
        if not is_selected:
            print(f"[Thread-{flow_type}] 📂 Đang chuyển sang tab '{label_vn}'...")
            try:
                tab_btn.click()
            except Exception:
                driver.execute_script("arguments[0].click();", tab_btn)
            time.sleep(random.uniform(2.0, 3.0))
        else:
            print(f"[Thread-{flow_type}] ℹ️ Đang ở sẵn tab '{label_vn}'.")
        return True
    return False


def get_all_facebook_mails_in_tab(driver):
    """
    Quét và trả về danh sách tất cả các email Facebook đang hiển thị trong tab hiện tại.
    Mỗi phần tử chứa:
    - element: Web element hàng email
    - is_top: True nếu là email đầu tiên trong danh sách (mới nhất của tab)
    - convid: data-convid hoặc id
    - mail_key: định danh duy nhất của thư (để chống trùng lặp)
    - subject: tiêu đề thư
    - date_str: chuỗi ngày giờ hiển thị
    - datetime: đối tượng datetime (nếu phân tích thành công)
    - aria_label: nhãn trợ năng của hàng
    - row_text: toàn bộ text của hàng
    """
    xpath_query = (
        "//div[@role='option' and (@data-convid or @data-focusable-row='true')]["
        "  .//*[contains(translate(text(), 'FACEBOOK', 'facebook'), 'facebook')] or "
        "  contains(translate(@aria-label, 'FACEBOOK', 'facebook'), 'facebook') or "
        "  .//*[@title='security@facebookmail.com'] or "
        "  .//*[contains(@title, 'facebookmail.com')]"
        "]"
    )
    found = driver.find_elements(By.XPATH, xpath_query)
    visible_found = [el for el in found if el.is_displayed()]

    mail_items = []
    for idx, row in enumerate(visible_found):
        convid = row.get_attribute("data-convid") or ""
        item_id = row.get_attribute("id") or ""
        aria_label = row.get_attribute("aria-label") or ""
        row_text = row.text or ""

        subject_els = row.find_elements(By.CSS_SELECTOR, "span.TtcXM")
        subject = subject_els[0].text.strip() if subject_els else ""

        date_els = row.find_elements(By.CSS_SELECTOR, "span.qq2gS")
        date_title = date_els[0].get_attribute("title") if date_els else ""
        date_text = date_els[0].text.strip() if date_els else ""
        date_str = date_title or date_text

        dt = parse_email_time(date_title, aria_label=aria_label) or parse_email_time(date_text, aria_label=aria_label)

        # Định danh duy nhất để chống mở trùng email đã xem
        mail_key = convid or item_id or f"{subject}_{date_str}"

        # Kiểm tra xem tiêu đề có chứa mã OTP hay không
        subject_otp = extract_otp_code(subject)

        mail_items.append({
            "element": row,
            "is_top": (idx == 0),
            "convid": convid,
            "mail_key": mail_key,
            "aria_label": aria_label,
            "row_text": row_text,
            "subject": subject,
            "subject_otp": subject_otp,
            "date_str": date_str,
            "datetime": dt
        })

    return mail_items


def get_top_facebook_mail_in_tab(driver):
    """
    Lấy thông tin email Facebook đầu tiên trong danh sách của tab hiện tại.
    """
    all_mails = get_all_facebook_mails_in_tab(driver)
    return all_mails[0] if all_mails else None


def select_recent_facebook_otp_email(driver, flow_type, max_age_minutes=5, max_attempts=10, retry_delay=5):
    """
    Tìm và mở email OTP Facebook nhận trong vòng max_age_minutes (mặc định 5 phút gần nhất).
    Thực hiện tối đa max_attempts (mặc định 10 lần) kiểm tra/mở, không mở trùng các email đã xem.
    Tự động xử lý chênh lệch múi giờ giữa máy tính và Hotmail.
    """

    # Đảm bảo đang ở trang hòm thư chính
    curr_url = (driver.current_url or "").lower()
    if not ("outlook.live.com/mail" in curr_url or "outlook.office.com/mail" in curr_url) or "/options/" in curr_url:
        driver.get("https://outlook.live.com/mail/")
        time.sleep(random.uniform(2.5, 3.5))

    # Đóng modal layout nếu xuất hiện
    handle_mailbox_popups(driver, flow_type, timeout=5)

    seen_mail_keys = set()
    open_count = 0

    now_local = datetime.datetime.now()
    now_utc = datetime.datetime.utcnow()

    for attempt in range(1, max_attempts + 1):
        print(f"\n[Thread-{flow_type}] 🔄 [Lượt {attempt}/{max_attempts}] Đang quét cả 2 mục 'Ưu tiên' và 'Khác'...")

        candidates = []

        # 1. Quét mục 'Ưu tiên' (Focused)
        switch_to_outlook_tab(driver, flow_type, 'focused')
        time.sleep(random.uniform(1.2, 1.8))
        focused_mails = get_all_facebook_mails_in_tab(driver)
        print(f"[Thread-{flow_type}]    🔎 Quét mục 'Ưu tiên': tìm thấy {len(focused_mails)} email Facebook.")

        for m in focused_mails:
            if m['mail_key'] in seen_mail_keys:
                continue

            dt = m['datetime']
            age_mins = calculate_age_minutes(dt)
            is_today = False
            if dt:
                is_today = (dt.date() == now_local.date() or dt.date() == now_utc.date())

            # Điều kiện nhận diện email hợp lệ:
            # - Tuổi thư <= max_age_minutes (bù lệch múi giờ)
            # - HOẶC là thư trên cùng (is_top) nhận trong ngày hôm nay
            # - HOẶC tiêu đề có chứa mã OTP/security code và nhận trong ngày hôm nay
            is_recent = (-5.0 <= age_mins <= float(max_age_minutes)) or (m['is_top'] and is_today) or (m['subject_otp'] and is_today)

            status_str = f"CHỌN (Cách ~{round(age_mins, 1)}p)" if is_recent else f"BỎ QUA (> {max_age_minutes}p)"
            print(f"[Thread-{flow_type}]       • '{m['subject'] or 'Không rõ'}' | Nhận: {m['date_str']} | {status_str}")

            if is_recent:
                m['tab'] = 'focused'
                m['diff_mins'] = age_mins
                candidates.append(m)

        # 2. Quét mục 'Khác' (Other)
        switch_to_outlook_tab(driver, flow_type, 'other')
        time.sleep(random.uniform(1.2, 1.8))
        other_mails = get_all_facebook_mails_in_tab(driver)
        print(f"[Thread-{flow_type}]    🔎 Quét mục 'Khác': tìm thấy {len(other_mails)} email Facebook.")

        for m in other_mails:
            if m['mail_key'] in seen_mail_keys:
                continue

            dt = m['datetime']
            age_mins = calculate_age_minutes(dt)
            is_today = False
            if dt:
                is_today = (dt.date() == now_local.date() or dt.date() == now_utc.date())

            is_recent = (-5.0 <= age_mins <= float(max_age_minutes)) or (m['is_top'] and is_today) or (m['subject_otp'] and is_today)

            status_str = f"CHỌN (Cách ~{round(age_mins, 1)}p)" if is_recent else f"BỎ QUA (> {max_age_minutes}p)"
            print(f"[Thread-{flow_type}]       • '{m['subject'] or 'Không rõ'}' | Nhận: {m['date_str']} | {status_str}")

            if is_recent:
                m['tab'] = 'other'
                m['diff_mins'] = age_mins
                candidates.append(m)

        # Nếu tìm thấy ứng viên thỏa mãn điều kiện thời gian và chưa xem
        if candidates:
            # Sắp xếp ưu tiên: email có mã OTP trong tiêu đề trước, sau đó đến email mới nhất
            candidates.sort(key=lambda x: (not bool(x.get('subject_otp')), x.get('diff_mins', 999.0)))
            target = candidates[0]
            best_tab = target['tab']
            best_label = "Ưu tiên" if best_tab == 'focused' else "Khác"
            mail_key = target['mail_key']
            subject = target['subject']
            date_str = target['date_str']

            # Đánh dấu đã xem ngay lập tức để không bao giờ mở lại
            seen_mail_keys.add(mail_key)
            open_count += 1

            print(f"\n[Thread-{flow_type}] 🎯 ĐÃ CHỌN EMAIL PHÙ HỢP ĐỂ MỞ (Lần {open_count}/{max_attempts}):")
            print(f"[Thread-{flow_type}]    - Mục: {best_label}")
            print(f"[Thread-{flow_type}]    - Tiêu đề: {subject or 'Không rõ'}")
            print(f"[Thread-{flow_type}]    - Thời gian nhận: {date_str or 'Không rõ'}")
            if target['datetime']:
                print(f"[Thread-{flow_type}]    - Cách hiện tại khoảng: ~{round(target['diff_mins'], 1)} phút")

            # Chuyển về tab chứa email
            switch_to_outlook_tab(driver, flow_type, best_tab)
            time.sleep(random.uniform(1.0, 1.5))

            # Tìm lại element trong DOM mới để tránh StaleElementReferenceException
            refreshed_mails = get_all_facebook_mails_in_tab(driver)
            matched_el = None
            for rm in refreshed_mails:
                if rm['mail_key'] == mail_key:
                    matched_el = rm['element']
                    break
            if not matched_el and refreshed_mails:
                matched_el = refreshed_mails[0]['element']

            if matched_el:
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'smooth'});", matched_el)
                    time.sleep(random.uniform(0.5, 0.8))
                except Exception:
                    pass

                content_area = matched_el.find_elements(By.CSS_SELECTOR, "div.S2NDX, div.gCSJa, div.ukpDB")
                click_target = content_area[0] if content_area else matched_el

                print(f"[Thread-{flow_type}] 👆 Đang nhấp mở email...")
                try:
                    click_target.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", click_target)

                # Chờ Reading Pane tải nội dung (tối đa 8s, bỏ qua màn hình chờ QR code)
                reading_pane_el = None
                reading_wait_start = time.time()
                while time.time() - reading_wait_start < 8:
                    panes = driver.find_elements(
                        By.CSS_SELECTOR,
                        "#ReadingPaneContainerId, div[data-app-section='MailReadCompose'], div[role='main']"
                    )
                    if panes:
                        p_text = panes[0].text or ""
                        if "Quét mã QR" not in p_text and (len(p_text) > 40 or "Facebook" in p_text):
                            reading_pane_el = panes[0]
                            break
                    time.sleep(1)

                # Trích xuất thời gian nhận chi tiết trong ngăn đọc nếu có
                received_time = date_str
                if reading_pane_el:
                    time_headers = reading_pane_el.find_elements(
                        By.CSS_SELECTOR,
                        "span[title*='/'], span[title*=':'], div[class*='Date'], div[class*='time'], span[id*='date']"
                    )
                    for th in time_headers:
                        t_val = th.get_attribute("title") or th.text.strip()
                        if t_val and any(char.isdigit() for char in t_val):
                            received_time = t_val
                            break

                # Trích xuất mã OTP từ tiêu đề, aria-label, hoặc reading pane
                otp_code = target.get('subject_otp') or extract_otp_code(subject) or extract_otp_code(target['aria_label']) or extract_otp_code(target['row_text'])
                if reading_pane_el:
                    pane_otp = extract_otp_code(reading_pane_el.text or "")
                    if pane_otp:
                        otp_code = pane_otp

                print(f"[Thread-{flow_type}] 📩 THÔNG TIN EMAIL ĐÃ ĐỌC:")
                print(f"[Thread-{flow_type}]    - Mục: {best_label}")
                print(f"[Thread-{flow_type}]    - Tiêu đề: {subject or 'Không rõ'}")
                print(f"[Thread-{flow_type}]    - 🕒 Thời gian nhận: {received_time or 'Không rõ'}")
                if target['datetime']:
                    print(f"[Thread-{flow_type}]    - 📅 Thời gian chuẩn hóa: {target['datetime'].strftime('%d/%m/%Y %H:%M')}")

                if otp_code:
                    print(f"[Thread-{flow_type}] 🎉 MÃ OTP FACEBOOK HỢP LỆ: {otp_code} (Nhận lúc: {received_time})")
                    return otp_code
                else:
                    print(f"[Thread-{flow_type}] ⚠️ Đã mở mail nhận lúc '{received_time}' nhưng không chứa mã OTP số 6-8 ký tự.")
                    if attempt < max_attempts:
                        print(f"[Thread-{flow_type}] 🔄 Đã lưu vào danh sách đã xem, tiếp tục tìm email khác...")
                        time.sleep(1.5)
                        continue

        else:
            print(f"[Thread-{flow_type}] ℹ️ Chưa thấy email Facebook mới phù hợp trong 30 phút qua (hoặc tất cả thư đã xem).")
            if attempt < max_attempts:
                print(f"[Thread-{flow_type}] ⏳ Đang đợi {retry_delay}s để nhận thư mới từ Facebook (lần {attempt}/{max_attempts})...")
                time.sleep(retry_delay)

    print(f"[Thread-{flow_type}] ❌ Đã kết thúc {max_attempts} lần kiểm tra nhưng không tìm thấy email OTP Facebook nào trong {max_age_minutes} phút qua.")
    return None


def select_latest_facebook_otp_email(driver, flow_type, timeout=30, max_age_minutes=30, max_attempts=10):
    """
    Tương thích ngược: Tìm và chọn mail OTP Facebook gần nhất trong 30 phút qua (tối đa 10 lần kiểm tra).
    """
    return select_recent_facebook_otp_email(
        driver,
        flow_type,
        max_age_minutes=max_age_minutes,
        max_attempts=max_attempts
    )
