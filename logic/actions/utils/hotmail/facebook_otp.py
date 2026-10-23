import time
import random
import re
import datetime
import urllib.request
import email.utils
from selenium.webdriver.common.by import By

try:
    from .session import handle_mailbox_popups
except ImportError:
    from session import handle_mailbox_popups


_cached_time_offset = None  # (real_utc - os_utc) in seconds
_last_offset_check = 0


def get_network_utc_now():
    """
    Lấy thời gian UTC chuẩn nguyên tử từ server (Google/Facebook/Microsoft),
    giúp triệt tiêu hoàn toàn hiện tượng VPS bị sai giờ hệ thống hoặc lệch múi giờ.
    Được cache để không ảnh hưởng tốc độ (chỉ kiểm tra 1 lần mỗi 10 phút, tốn <0.2s).
    """
    global _cached_time_offset, _last_offset_check
    now_mono = time.time()
    if _cached_time_offset is None or (now_mono - _last_offset_check > 600):
        for host in ["https://www.google.com", "https://www.facebook.com", "https://outlook.live.com"]:
            try:
                req = urllib.request.Request(host, method='HEAD')
                with urllib.request.urlopen(req, timeout=3) as resp:
                    server_date = resp.headers.get('Date')
                    if server_date:
                        dt_server = email.utils.parsedate_to_datetime(server_date).astimezone(datetime.timezone.utc).replace(tzinfo=None)
                        sys_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                        _cached_time_offset = (dt_server - sys_utc).total_seconds()
                        _last_offset_check = now_mono
                        break
            except Exception:
                continue

    sys_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    if _cached_time_offset is not None:
        return sys_utc + datetime.timedelta(seconds=_cached_time_offset)
    return sys_utc


def calculate_age_minutes(dt):
    """
    Tính số phút từ lúc nhận email tới thời điểm hiện tại.
    Độc lập hoàn toàn với múi giờ hoặc sai số đồng hồ trên VPS:
    - Sử dụng Network UTC chuẩn nguyên tử từ Google/Facebook/Microsoft
    - Hỗ trợ mọi múi giờ của tài khoản Hotmail (UTC +0, Việt Nam +7, Giờ VPS, Mỹ PDT/EDT...)
    """
    if not dt:
        return 999.0

    net_utc = get_network_utc_now()
    now_local = datetime.datetime.now()

    # Các múi giờ phổ biến của Hotmail / Outlook:
    # 0 (UTC - mặc định quốc tế của Hotmail), 7 (Việt Nam), -4 (EDT), -7 (PDT), 8 (Singapore/China)
    common_offsets = [0, 7, -4, -7, 8, 1, 9]

    # Tính thêm offset thực tế giữa VPS local và net_utc
    try:
        vps_offset_hours = round((now_local - net_utc).total_seconds() / 3600.0)
        if vps_offset_hours not in common_offsets:
            common_offsets.append(vps_offset_hours)
    except Exception:
        pass

    candidates = []
    for off in common_offsets:
        ref_time = net_utc + datetime.timedelta(hours=off)
        diff_mins = (ref_time - dt).total_seconds() / 60.0
        candidates.append(diff_mins)

        # Bù trừ khi dt chỉ có giờ:phút hoặc lệch ngày quanh mốc nửa đêm giữa các múi giờ
        try:
            dt_same_day = dt.replace(year=ref_time.year, month=ref_time.month, day=ref_time.day)
            candidates.append((ref_time - dt_same_day).total_seconds() / 60.0)
        except Exception:
            pass

    # Lọc các khoảng thời gian hợp lý xung quanh hiện tại (-3 phút đến 15 phút)
    valid_candidates = [d for d in candidates if -3.0 <= d <= 15.0]
    if valid_candidates:
        return min(valid_candidates, key=lambda x: abs(x))

    # Nếu không có ứng viên nào trong 15 phút, trả về độ lệch nhỏ nhất
    return min(candidates, key=lambda x: abs(x))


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
    Hỗ trợ:
    - Các từ tương đối: 'Vừa xong', 'Just now', 'm ago', 'phút trước' -> return datetime.now()
    - HH:MM AM/PM (Ví dụ: '5:45 AM', '10:26 PM') -> datetime hôm nay
    - Month/Day/Year HH:MM AM/PM (Ví dụ: 'Fri 10/23/2026 5:45 AM' trong Outlook tiếng Anh)
    - Day/Month/Year HH:MM (Ví dụ: '23/10/2026 05:45' trong Outlook tiếng Việt)
    - Year-Month-Day HH:MM (ISO)
    """
    text_to_search = f"{time_str} {aria_label}".strip()
    if not text_to_search:
        return None

    now = datetime.datetime.now()
    text_lower = text_to_search.lower()

    # 0. Nếu là thời gian tương đối ("Vừa xong", "Just now", "<1m", "phút trước")
    if any(k in text_lower for k in ["vừa xong", "just now", "giây trước", "sec ago", "vừa gửi"]):
        return now

    m_ago = re.search(r'(\d+)\s*(?:phút trước|m ago|min ago|mins ago)', text_lower)
    if m_ago:
        mins = int(m_ago.group(1))
        return now - datetime.timedelta(minutes=mins)

    is_pm = bool(re.search(r'\b(?:pm|ch|chiều|tối|p\.?\s*m\.?)\b|مساءً|(?<=\s)م(?=[\s\.,]|$)', text_to_search, re.IGNORECASE))
    is_am = bool(re.search(r'\b(?:am|sa|sáng|a\.?\s*m\.?)\b|صباحاً|(?<=\s)ص(?=[\s\.,]|$)', text_to_search, re.IGNORECASE))

    # 1. Định dạng năm/tháng/ngày: YYYY-MM-DD HH:MM
    m_iso = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?', text_to_search)
    if m_iso:
        y, m, d, h, minute = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)), int(m_iso.group(4)), int(m_iso.group(5))
        if is_pm and h < 12: h += 12
        elif is_am and h == 12: h = 0
        try:
            return datetime.datetime(y, m, d, h, minute)
        except Exception:
            pass

    # 2. Định dạng ngày/tháng/năm hoặc tháng/ngày/năm: MM/DD/YYYY HH:MM hoặc DD/MM/YYYY HH:MM
    m_full = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?', text_to_search)
    if m_full:
        p1, p2, y, h, minute = int(m_full.group(1)), int(m_full.group(2)), int(m_full.group(3)), int(m_full.group(4)), int(m_full.group(5))
        if is_pm and h < 12: h += 12
        elif is_am and h == 12: h = 0

        # Kiểm tra thứ tiếng Anh (Mon, Tue, Wed, Thu, Fri, Sat, Sun) -> Outlook dùng format US: Month/Day/Year
        has_en_day = bool(re.search(r'\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b', text_to_search, re.IGNORECASE))
        if has_en_day or p1 > 12:
            if p1 > 12:
                d, m = p1, p2
            else:
                m, d = p1, p2
        else:
            if p1 == now.month:
                m, d = p1, p2
            elif p2 == now.month:
                d, m = p1, p2
            else:
                d, m = p1, p2
        try:
            return datetime.datetime(y, m, d, h, minute)
        except ValueError:
            try:
                return datetime.datetime(y, d, m, h, minute)
            except Exception:
                pass

    # 3. Chỉ có giờ:phút (VD: '5:45 AM', '13:30', '10:01') -> Đây là email nhận trong ngày hôm nay!
    m_time = re.search(r'(\d{1,2}):(\d{2})(?::(\d{2}))?', text_to_search)
    if m_time:
        h = int(m_time.group(1))
        minute = int(m_time.group(2))
        if is_pm and h < 12: h += 12
        elif is_am and h == 12: h = 0
        return datetime.datetime(now.year, now.month, now.day, h, minute)

    return None




def has_focused_other_tabs(driver):
    """Kiểm tra xem hộp thư có phân chia 2 tab 'Ưu tiên' và 'Khác' hay không"""
    try:
        tabs = driver.find_elements(By.XPATH, "//button[@role='tab' and (@value='focused' or @value='other' or contains(translate(., 'FOCUSED', 'focused'), 'focused') or contains(., 'Ưu tiên') or contains(., 'Khác'))]")
        visible_tabs = [t for t in tabs if t.is_displayed()]
        return len(visible_tabs) >= 2
    except Exception:
        return False


def wait_for_mailbox_loaded(driver, timeout=8):
    """Chờ danh sách thư trong Outlook load xong sau khi reload/refresh trang"""
    start_t = time.time()
    while time.time() - start_t < timeout:
        try:
            items = driver.find_elements(By.CSS_SELECTOR, "div[role='option'], div[data-testid='virtuoso-item-list']")
            if items:
                opts = driver.find_elements(By.CSS_SELECTOR, "div[role='option']")
                if opts:
                    time.sleep(1.0)
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def get_current_active_tab(driver):
    """Xác định tab đang thực sự hiển thị trên giao diện ('focused', 'other' hoặc 'inbox')"""
    try:
        if not has_focused_other_tabs(driver):
            return "inbox"
        active_tabs = driver.find_elements(By.XPATH, "//button[@role='tab'][@aria-selected='true']")
        if active_tabs:
            val = (active_tabs[0].get_attribute("value") or "").lower()
            txt = (active_tabs[0].text or "").lower()
            if "other" in val or "khác" in txt or "other" in txt:
                return "other"
            return "focused"
    except Exception:
        pass
    return "inbox"


def switch_to_outlook_tab(driver, flow_type, tab_type):
    """
    Chuyển đổi giữa tab 'focused' (Ưu tiên) và 'other' (Khác).
    Đảm bảo chờ cho tới khi tab thực sự được chọn và danh sách render xong.
    Nếu hộp thư không có 2 tab (chỉ có Inbox duy nhất), bỏ qua.
    """
    if tab_type == 'inbox':
        return True

    if tab_type == 'focused':
        selector = "//button[@role='tab' and (@value='focused' or contains(translate(., 'FOCUSED', 'focused'), 'focused') or contains(., 'Ưu tiên') or contains(., '重点') or contains(., 'Prioritarios'))]"
        label_vn = "Ưu tiên"
    else:
        selector = "//button[@role='tab' and (@value='other' or contains(translate(., 'OTHER', 'other'), 'other') or contains(., 'Khác') or contains(., '其它') or contains(., 'Otros'))]"
        label_vn = "Khác"

    tabs = driver.find_elements(By.XPATH, selector)
    visible_tabs = [t for t in tabs if t.is_displayed()]
    if not visible_tabs:
        return False

    tab_btn = visible_tabs[0]
    if tab_btn.get_attribute("aria-selected") == "true":
        return True

    print(f"[Thread-{flow_type}] 📂 Đang chuyển sang tab '{label_vn}'...")
    try:
        tab_btn.click()
    except Exception:
        driver.execute_script("arguments[0].click();", tab_btn)

    start_w = time.time()
    while time.time() - start_w < 5:
        if tab_btn.get_attribute("aria-selected") == "true":
            break
        time.sleep(0.5)

    time.sleep(1.5)
    return True


def get_all_facebook_mails_in_tab(driver):
    """
    Quét và trả về danh sách tất cả các email Facebook đang hiển thị trong tab hiện tại.
    Trích xuất toàn diện: subject, date_title, date_text, preview, và mã OTP ngay tại dòng nếu có.
    """
    active_tab = get_current_active_tab(driver)

    xpath_query = (
        "//div[@role='option' and (@data-convid or @data-focusable-row='true')]["
        "  .//*[contains(translate(text(), 'FACEBOOK', 'facebook'), 'facebook')] or "
        "  contains(translate(@aria-label, 'FACEBOOK', 'facebook'), 'facebook') or "
        "  .//*[@title='security@facebookmail.com'] or "
        "  .//*[contains(@title, 'facebookmail.com')]"
        "]"
    )
    found = driver.find_elements(By.XPATH, xpath_query)

    # Chấp nhận element hiển thị hoặc có aria-label/height hợp lệ trong virtuoso-scroller
    valid_found = []
    for el in found:
        try:
            if el.is_displayed() or el.get_attribute("aria-label") or el.size.get('height', 0) > 0:
                valid_found.append(el)
        except Exception:
            pass

    mail_items = []
    for idx, row in enumerate(valid_found):
        try:
            convid = row.get_attribute("data-convid") or ""
            item_id = row.get_attribute("id") or ""
            aria_label = row.get_attribute("aria-label") or ""
            row_text = row.text or ""

            # 1. Trích xuất tiêu đề (subject)
            subject = ""
            subject_els = row.find_elements(By.CSS_SELECTOR, "span.TtcXM, div.IjzWp span, span[class*='TtcXM']")
            if subject_els:
                subject = subject_els[0].text.strip()
            if not subject and aria_label:
                m_sub = re.search(r'Facebook\s+(.+?)(?:\s+\d{1,2}:\d{2}|\s+Hun|\s+Hi|\s+Confirm|$)', aria_label)
                if m_sub:
                    subject = m_sub.group(1).strip()
            if not subject:
                subject = "Facebook Email"

            # 2. Trích xuất thời gian nhận
            date_title = ""
            date_text = ""
            date_els = row.find_elements(By.CSS_SELECTOR, "span.qq2gS, span[class*='qq2gS'], span[title*=':']")
            if date_els:
                date_title = date_els[0].get_attribute("title") or ""
                date_text = date_els[0].text.strip() or ""

            date_str = date_title or date_text
            if not date_str and aria_label:
                m_time_aria = re.search(r'(\d{1,2}:\d{2}(?:\s*[AaPp][Mm])?)', aria_label)
                if m_time_aria:
                    date_str = m_time_aria.group(1).strip()

            dt = parse_email_time(date_title, aria_label=aria_label) or parse_email_time(date_text, aria_label=aria_label) or parse_email_time(date_str, aria_label=aria_label)

            # 3. Trích xuất mã OTP trực tiếp từ subject, aria-label, hoặc row_text nếu có sẵn!
            row_otp = (
                extract_otp_code(subject) or
                extract_otp_code(aria_label) or
                extract_otp_code(row_text)
            )

            # Định danh duy nhất
            mail_key = convid or item_id or f"{subject}_{date_str}_{row_otp or ''}"

            is_unread = bool(
                "unread" in aria_label.lower() or
                "chưa đọc" in aria_label.lower() or
                "未读" in aria_label.lower()
            )

            mail_items.append({
                "element": row,
                "is_top": (idx == 0),
                "is_unread": is_unread,
                "tab": active_tab,
                "convid": convid,
                "mail_key": mail_key,
                "aria_label": aria_label,
                "row_text": row_text,
                "subject": subject,
                "subject_otp": row_otp,
                "date_str": date_str,
                "datetime": dt
            })
        except Exception:
            continue

    return mail_items


def get_top_facebook_mail_in_tab(driver):
    """
    Lấy thông tin email Facebook đầu tiên trong danh sách của tab hiện tại.
    """
    all_mails = get_all_facebook_mails_in_tab(driver)
    return all_mails[0] if all_mails else None


def select_recent_facebook_otp_email(driver, flow_type, max_age_minutes=15, max_attempts=10, retry_delay=5):
    """
    Tìm và mở email OTP Facebook nhận trong vòng max_age_minutes (mặc định 15 phút gần nhất).
    Tự động quét cả 2 mục 'Ưu tiên' và 'Khác', không reload trang khi danh sách đã được tải để tránh lag.
    """
    curr_url = (driver.current_url or "").lower()
    if not ("outlook.live.com/mail" in curr_url or "outlook.office.com/mail" in curr_url) or "/options/" in curr_url:
        driver.get("https://outlook.live.com/mail/")
        time.sleep(random.uniform(2.5, 3.5))

    handle_mailbox_popups(driver, flow_type, timeout=5)

    seen_mail_keys = set()
    open_count = 0
    mail_list_loaded = False

    for attempt in range(1, max_attempts + 1):
        has_tabs = has_focused_other_tabs(driver)
        if has_tabs:
            print(f"\n[Thread-{flow_type}] 🔄 [Lượt {attempt}/{max_attempts}] Đang quét cả 2 mục 'Ưu tiên' và 'Khác'...")
        else:
            print(f"\n[Thread-{flow_type}] 🔄 [Lượt {attempt}/{max_attempts}] Đang quét 'Hộp thư đến' (Inbox)...")

        # Chỉ reload trang nếu từ lượt 2 trở đi mà CHƯA TỪNG bắt được danh sách thư lần nào.
        # Nếu đã bắt được danh sách thư rồi thì KHÔNG reload lại trang nữa để tránh gây lag, giật màn hình!
        if attempt >= 2:
            if not mail_list_loaded:
                try:
                    refresh_btns = driver.find_elements(By.XPATH, "//button[@aria-label='Refresh' or @aria-label='Làm mới' or @title='Sync' or @title='Đồng bộ hóa']")
                    if refresh_btns and refresh_btns[0].is_displayed():
                        refresh_btns[0].click()
                        time.sleep(2)
                    else:
                        driver.refresh()
                        wait_for_mailbox_loaded(driver, timeout=120)
                    handle_mailbox_popups(driver, flow_type, timeout=3)
                except Exception:
                    pass
            else:
                # Đã bắt được danh sách thư: Chỉ bấm nút Sync nhẹ nếu có trong UI, tuyệt đối không reload toàn trang
                try:
                    refresh_btns = driver.find_elements(By.XPATH, "//button[@aria-label='Refresh' or @aria-label='Làm mới' or @title='Sync' or @title='Đồng bộ hóa']")
                    if refresh_btns and refresh_btns[0].is_displayed():
                        refresh_btns[0].click()
                        time.sleep(1)
                except Exception:
                    pass

        candidates = []

        if has_tabs:
            # 1. Quét mục 'Ưu tiên' (Focused)
            switch_to_outlook_tab(driver, flow_type, 'focused')
            focused_mails = get_all_facebook_mails_in_tab(driver)
            if focused_mails:
                mail_list_loaded = True
            print(f"[Thread-{flow_type}]    🔎 Quét mục 'Ưu tiên': tìm thấy {len(focused_mails)} email Facebook.")

            for m in focused_mails:
                dt = m['datetime']
                age_mins = calculate_age_minutes(dt)
                is_recent = (-3.0 <= age_mins <= float(max_age_minutes))
                if not is_recent and m.get('is_top') and m.get('subject_otp') and age_mins <= 20.0:
                    is_recent = True

                status_str = f"CHỌN (Cách ~{round(age_mins, 1)}p)" if is_recent else f"BỎ QUA (> {max_age_minutes}p)"
                print(f"[Thread-{flow_type}]       • '{m['subject'] or 'Không rõ'}' | Nhận: {m['date_str']} | {status_str}")

                if is_recent and m['mail_key'] not in seen_mail_keys:
                    m['diff_mins'] = age_mins
                    candidates.append(m)

            # 2. Quét mục 'Khác' (Other)
            switch_to_outlook_tab(driver, flow_type, 'other')
            other_mails = get_all_facebook_mails_in_tab(driver)
            if other_mails:
                mail_list_loaded = True
            print(f"[Thread-{flow_type}]    🔎 Quét mục 'Khác': tìm thấy {len(other_mails)} email Facebook.")

            for m in other_mails:
                dt = m['datetime']
                age_mins = calculate_age_minutes(dt)
                is_recent = (-3.0 <= age_mins <= float(max_age_minutes))
                if not is_recent and m.get('is_top') and m.get('subject_otp') and age_mins <= 20.0:
                    is_recent = True

                status_str = f"CHỌN (Cách ~{round(age_mins, 1)}p)" if is_recent else f"BỎ QUA (> {max_age_minutes}p)"
                print(f"[Thread-{flow_type}]       • '{m['subject'] or 'Không rõ'}' | Nhận: {m['date_str']} | {status_str}")

                if is_recent and m['mail_key'] not in seen_mail_keys:
                    m['diff_mins'] = age_mins
                    candidates.append(m)
        else:
            # Hộp thư đơn (Inbox duy nhất)
            inbox_mails = get_all_facebook_mails_in_tab(driver)
            if inbox_mails:
                mail_list_loaded = True
            print(f"[Thread-{flow_type}]    🔎 Quét 'Hộp thư đến': tìm thấy {len(inbox_mails)} email Facebook.")

            for m in inbox_mails:
                dt = m['datetime']
                age_mins = calculate_age_minutes(dt)
                is_recent = (-3.0 <= age_mins <= float(max_age_minutes))
                if not is_recent and m.get('is_top') and m.get('subject_otp') and age_mins <= 20.0:
                    is_recent = True

                status_str = f"CHỌN (Cách ~{round(age_mins, 1)}p)" if is_recent else f"BỎ QUA (> {max_age_minutes}p)"
                print(f"[Thread-{flow_type}]       • '{m['subject'] or 'Không rõ'}' | Nhận: {m['date_str']} | {status_str}")

                if is_recent and m['mail_key'] not in seen_mail_keys:
                    m['diff_mins'] = age_mins
                    candidates.append(m)

        # 3. Nếu tìm thấy ứng viên thỏa mãn điều kiện thời gian
        if candidates:
            # Sắp xếp ưu tiên:
            # 1. Email đầu hòm thư (is_top)
            # 2. Email chưa đọc (is_unread)
            # 3. Email có độ tuổi gần nhất (diff_mins nhỏ nhất)
            # 4. Email có sẵn mã OTP trong tiêu đề/nhãn
            candidates.sort(key=lambda x: (
                not bool(x.get('is_top')),
                not bool(x.get('is_unread')),
                x.get('diff_mins', 999.0),
                not bool(x.get('subject_otp'))
            ))
            target = candidates[0]
            best_tab = target.get('tab', 'inbox')
            if best_tab == 'focused':
                best_label = "Ưu tiên"
            elif best_tab == 'other':
                best_label = "Khác"
            else:
                best_label = "Hộp thư đến"

            mail_key = target['mail_key']
            subject = target['subject']
            date_str = target['date_str']

            open_count += 1
            print(f"\n[Thread-{flow_type}] 🎯 ĐÃ CHỌN EMAIL PHÙ HỢP ĐỂ MỞ (Lần {open_count}/{max_attempts}):")
            print(f"[Thread-{flow_type}]    - Mục: {best_label}")
            print(f"[Thread-{flow_type}]    - Tiêu đề: {subject or 'Không rõ'}")
            print(f"[Thread-{flow_type}]    - Thời gian nhận: {date_str or 'Không rõ'}")
            if target['datetime']:
                print(f"[Thread-{flow_type}]    - Cách hiện tại khoảng: ~{round(target['diff_mins'], 1)} phút")

            # Đảm bảo đang đứng đúng tab chứa email nếu có tab
            if has_tabs and best_tab in ['focused', 'other']:
                switch_to_outlook_tab(driver, flow_type, best_tab)
                time.sleep(1.0)

            # Ưu tiên lấy trực tiếp mã OTP nếu đã có sẵn trong tiêu đề hoặc nhãn dòng
            direct_otp = target.get('subject_otp')

            # Tìm element để click mở Reading Pane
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
                    time.sleep(0.5)
                except Exception:
                    pass

                content_area = matched_el.find_elements(By.CSS_SELECTOR, "div.S2NDX, div.gCSJa, div.ukpDB")
                click_target = content_area[0] if content_area else matched_el

                print(f"[Thread-{flow_type}] 👆 Đang nhấp mở email...")
                try:
                    click_target.click()
                except Exception:
                    driver.execute_script("arguments[0].click();", click_target)

                # Nếu ĐÃ CÓ direct_otp, chỉ cần kiểm tra nhanh reading pane (2s)
                # Nếu CHƯA CÓ direct_otp, chờ tối đa 8s
                max_pane_wait = 2 if direct_otp else 8
                reading_pane_el = None
                reading_wait_start = time.time()
                while time.time() - reading_wait_start < max_pane_wait:
                    panes = driver.find_elements(
                        By.CSS_SELECTOR,
                        "#ReadingPaneContainerId, div[data-app-section='MailReadCompose'], div[role='main']"
                    )
                    if panes:
                        p_text = panes[0].text or ""
                        if "Quét mã QR" not in p_text and (len(p_text) > 40 or "Facebook" in p_text):
                            reading_pane_el = panes[0]
                            break
                    time.sleep(0.5)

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

                # Trích xuất mã OTP từ reading pane hoặc fallback direct_otp
                otp_code = None
                if reading_pane_el:
                    otp_code = extract_otp_code(reading_pane_el.text or "")
                if not otp_code:
                    otp_code = direct_otp or extract_otp_code(subject) or extract_otp_code(target.get('aria_label', ''))

                print(f"[Thread-{flow_type}] 📩 THÔNG TIN EMAIL ĐÃ ĐỌC:")
                print(f"[Thread-{flow_type}]    - Mục: {best_label}")
                print(f"[Thread-{flow_type}]    - Tiêu đề: {subject or 'Không rõ'}")
                print(f"[Thread-{flow_type}]    - 🕒 Thời gian nhận: {received_time or 'Không rõ'}")

                if otp_code:
                    print(f"[Thread-{flow_type}] 🎉 MÃ OTP FACEBOOK HỢP LỆ: {otp_code} (Nhận lúc: {received_time})")
                    seen_mail_keys.add(mail_key)
                    return otp_code
                else:
                    print(f"[Thread-{flow_type}] ⚠️ Đã mở mail nhận lúc '{received_time}' nhưng không chứa mã OTP số 6-8 ký tự.")
                    seen_mail_keys.add(mail_key)
            else:
                # Nếu không tìm thấy element trong DOM nhưng đã có direct_otp trong tiêu đề/aria-label
                if direct_otp:
                    print(f"[Thread-{flow_type}] 🎉 Trích xuất trực tiếp mã OTP Facebook từ tiêu đề thư: {direct_otp}")
                    seen_mail_keys.add(mail_key)
                    return direct_otp

        else:
            print(f"[Thread-{flow_type}] ℹ️ Chưa thấy email Facebook mới phù hợp trong {max_age_minutes} phút qua.")
            if attempt < max_attempts:
                print(f"[Thread-{flow_type}] ⏳ Đang đợi {retry_delay}s để nhận thư mới từ Facebook (lần {attempt}/{max_attempts})...")
                time.sleep(retry_delay)

    print(f"[Thread-{flow_type}] ❌ Đã kết thúc {max_attempts} lần kiểm tra nhưng không tìm thấy email OTP Facebook nào trong {max_age_minutes} phút qua.")
    return None


def select_latest_facebook_otp_email(driver, flow_type, timeout=30, max_age_minutes=5, max_attempts=10):
    """
    Tương thích ngược: Tìm và chọn mail OTP Facebook gần nhất trong max_age_minutes (mặc định 5 phút qua).
    """
    return select_recent_facebook_otp_email(
        driver,
        flow_type,
        max_age_minutes=max_age_minutes,
        max_attempts=max_attempts
    )

