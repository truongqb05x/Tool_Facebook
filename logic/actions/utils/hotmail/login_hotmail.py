import time
import os
import sys

# Đảm bảo thư mục Logic và thư mục gốc dự án nằm trong sys.path để import an toàn
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
LOGIC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "../../.."))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "../../../.."))

for p in (LOGIC_DIR, PROJECT_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from .constants import HOTMAIL_LOGIN_URL
    from .session import (
        wait_for_login_or_mailbox,
        handle_mailbox_popups,
    )
    from .auth import login_hotmail_account
    from .language import (
        change_outlook_language_to_vietnamese,
        check_is_outlook_vietnamese,
    )
    from .facebook_otp import select_recent_facebook_otp_email
except ImportError:
    from constants import HOTMAIL_LOGIN_URL
    from session import (
        wait_for_login_or_mailbox,
        handle_mailbox_popups,
    )
    from auth import login_hotmail_account
    from language import (
        change_outlook_language_to_vietnamese,
        check_is_outlook_vietnamese,
    )
    from facebook_otp import select_recent_facebook_otp_email


def get_facebook_otp_from_hotmail(driver, email, password, flow_type="0", max_attempts=10, retry_delay=5) -> str:
    """
    Hàm hỗ trợ lấy mã OTP Facebook từ Hotmail/Outlook trong một tab mới của cùng trình duyệt:
    1. Ghi nhớ tab hiện tại (tab Facebook).
    2. Kiểm tra xem đã mở sẵn tab Hotmail/Outlook chưa. Nếu chưa thì mở tab mới.
    3. Truy cập HOTMAIL_LOGIN_URL, kiểm tra đăng nhập hoặc thực hiện đăng nhập.
    4. Quét hòm thư tìm mã OTP Facebook gần nhất (thử tối đa max_attempts lần).
    5. Luôn quay trở lại tab Facebook trước khi trả về mã OTP.
    """
    if not email or not password:
        print(f"[Thread-{flow_type}] ⚠️ Không có thông tin Email ({email}) hoặc Mật khẩu Hotmail để lấy OTP!")
        return None

    fb_handle = driver.current_window_handle
    original_ua = None
    try:
        original_ua = driver.execute_script("return navigator.userAgent;")
    except Exception:
        pass
    outlook_handle = None

    # 1. Tìm xem đã có tab Outlook/Hotmail nào trong trình duyệt chưa
    for h in driver.window_handles:
        if h != fb_handle:
            try:
                driver.switch_to.window(h)
                cur_url = (driver.current_url or "").lower()
                if "live.com" in cur_url or "outlook." in cur_url or "office.com" in cur_url or "microsoft.com" in cur_url:
                    outlook_handle = h
                    print(f"[Thread-{flow_type}] 🔄 Tái sử dụng tab Hotmail/Outlook đã mở trước đó: {cur_url[:60]}...")
                    break
            except Exception:
                pass

    try:
        # Nếu chưa có tab Hotmail nào, mở tab mới
        if not outlook_handle:
            print(f"[Thread-{flow_type}] 🌐 Đang mở tab mới để đăng nhập Hotmail...")
            driver.switch_to.window(fb_handle)
            driver.execute_script("window.open('about:blank', '_blank');")
            time.sleep(1)
            # Handle của tab mới tạo
            for h in driver.window_handles:
                if h != fb_handle:
                    outlook_handle = h
            driver.switch_to.window(outlook_handle)

            # Đặt User-Agent Desktop cho tab Outlook để giao diện web đầy đủ
            try:
                desktop_ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
                driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": desktop_ua})
            except Exception:
                pass

            print(f"[Thread-{flow_type}] Đang mở Hotmail URL: {HOTMAIL_LOGIN_URL}")
            driver.get(HOTMAIL_LOGIN_URL)
        else:
            driver.switch_to.window(outlook_handle)

        # 2. Chờ xác định trạng thái phiên hoặc login
        already_logged_in, email_input = wait_for_login_or_mailbox(driver, flow_type, timeout=15)
        if already_logged_in:
            print(f"[Thread-{flow_type}] 🚀 Đã có sẵn phiên Hotmail trong tab, vào thẳng hòm thư!")
        else:
            print(f"[Thread-{flow_type}] Tiến hành đăng nhập Hotmail ({email})...")
            login_success = login_hotmail_account(driver, email, password, flow_type, email_input=email_input)
            if not login_success:
                print(f"[Thread-{flow_type}] ⚠️ Đăng nhập Hotmail không thành công.")
                return None

        # 3. Xử lý popup nếu có
        handle_mailbox_popups(driver, flow_type, timeout=10)

        # 4. Kiểm tra và chuyển đổi ngôn ngữ sang Tiếng Việt (nếu chưa)
        is_vi, reason = check_is_outlook_vietnamese(driver)
        if is_vi:
            print(f"[Thread-{flow_type}] ✅ Hòm thư Hotmail/Outlook đã là Tiếng Việt ({reason}), không cần đổi ngôn ngữ.")
        else:
            print(f"[Thread-{flow_type}] 🌐 Ngôn ngữ Hotmail chưa phải Tiếng Việt, đang mở cài đặt đổi sang Tiếng Việt...")
            change_outlook_language_to_vietnamese(driver, flow_type)

        # 5. Tìm và trích xuất mã OTP Facebook
        print(f"[Thread-{flow_type}] 🔍 Đang quét email tìm mã OTP Facebook (tối đa {max_attempts} lần, mỗi lần cách {retry_delay}s)...")
        otp = select_recent_facebook_otp_email(
            driver,
            flow_type,
            max_age_minutes=5,
            max_attempts=max_attempts,
            retry_delay=retry_delay
        )

        if otp:
            print(f"[Thread-{flow_type}] 🎉 Lấy được mã OTP Facebook thành công: {otp}")
            return otp
        else:
            print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy email OTP Facebook trong {max_attempts} lần kiểm tra.")
            return None

    except Exception as e:
        print(f"[Thread-{flow_type}] ⚠️ Lỗi trong quy trình lấy OTP Hotmail: {e}")
        return None
    finally:
        # 6. Luôn đảm bảo chuyển lại tab Facebook và khôi phục UA ban đầu
        try:
            driver.switch_to.window(fb_handle)
            if original_ua:
                driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": original_ua})
            else:
                mobile_ua = "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
                driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": mobile_ua})
        except Exception:
            pass
