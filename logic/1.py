import time
import os
import logging
import threading
import importlib.util

# Ẩn các log lỗi ồn ào của seleniumwire (mitmproxy)
logging.getLogger('seleniumwire').setLevel(logging.CRITICAL)

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from utils.driver_utils import create_driver
from config import config
from utils.account_registry import parse_proxy_str

from actions.m_facebook.doingonnguviet import change_language_to_vietnamese

# Cấu hình cửa sổ
WIN_WIDTH = 500
WIN_HEIGHT = 700

def get_window_pos(index):
    return (index * WIN_WIDTH, 0, WIN_WIDTH, WIN_HEIGHT)

def get_profile_path(uid):
    profile_dir = getattr(config, "PROFILE_DIR", "profiles")
    if not os.path.isabs(profile_dir):
        profile_dir = os.path.join(os.getcwd(), profile_dir)
    return os.path.join(profile_dir, uid)


def check_is_logged_in(driver, uid):
    """Kiểm tra tài khoản đã đăng nhập hay chưa."""
    try:
        # 1. Kiểm tra cookie c_user trong trình duyệt (có c_user là đã đăng nhập)
        cookies = driver.get_cookies()
        for c in cookies:
            if c.get("name") == "c_user":
                val = str(c.get("value", "")).strip()
                if val and (str(uid) in val or val.isdigit()):
                    return True

        # 2. Kiểm tra các phần tử đặc trưng khi đã đăng nhập
        logged_in_selectors = [
            "//a[contains(@href, '/me') or contains(@href, 'profile.php')]",
            "//*[@aria-label='Menu' or @aria-label='Trang chủ' or @aria-label='Home' or @aria-label='Thông báo']",
            "//*[@data-sigil='m-feed-root' or @data-sigil='m-timeline-feed']",
            "//input[@placeholder='Tìm kiếm' or contains(@placeholder, 'Search')]",
        ]
        for sel in logged_in_selectors:
            if driver.find_elements(By.XPATH, sel):
                return True

        # 3. Kiểm tra nếu có form login đang hiện rõ
        login_els = (
            driver.find_elements(By.ID, "m_login_email") 
            or driver.find_elements(By.NAME, "email")
            or driver.find_elements(By.XPATH, "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập']")
        )
        if login_els:
            return False

        # 4. Kiểm tra page_source
        ps = driver.page_source
        if f'"userID":"{uid}"' in ps or f'"ACCOUNT_ID":"{uid}"' in ps or (uid and f'c_user={uid}' in ps):
            return True

        # 5. Nếu URL là trang feed/home và không chứa 'login'
        curr_url = (driver.current_url or "").lower()
        if "login" not in curr_url and "facebook.com" in curr_url:
            if any(k in ps for k in ["logout", "Đăng xuất", "Log Out", "feed", "stories"]):
                return True

    except Exception:
        pass
    return False


def run_account_flow(cookie_line, window_index):
    flow_type = str(window_index)
    parts = cookie_line.split("|")
    uid = parts[0].strip()
    password = parts[1].strip() if len(parts) > 1 else ""

    cookie_str = ""
    for p in parts[2:]:
        p = p.strip()
        if "c_user=" in p or "xs=" in p or "sb=" in p or "datr=" in p or ";" in p:
            cookie_str = p
            break

    print(f"[Thread-{flow_type}] Bắt đầu tài khoản UID: {uid}")

    # Tách cookie thành danh sách dict
    actual_cookies = []
    if cookie_str:
        for c in cookie_str.split(";"):
            c = c.strip()
            if not c or "=" not in c:
                continue
            k, v = c.split("=", 1)
            k = k.strip()
            v = v.strip()
            if k.lower() != "useragent":
                actual_cookies.append({
                    "name": k,
                    "value": v,
                    "domain": ".facebook.com",
                    "path": "/"
                })

    proxy_str = "proxy.muaproxy.shop:57815:7oIUzAPh:wLXzpZ7kIj"
    proxy_config = parse_proxy_str(proxy_str)
    print(f"[Thread-{flow_type}] Sử dụng Proxy chỉ định: {proxy_str}")

    profile_path = get_profile_path(uid)
    win_pos = get_window_pos(window_index)

    try:
        driver, wait, _ = create_driver(
            user_data_dir=profile_path,
            proxy_config=proxy_config,
            window_pos=win_pos,
            is_mobile=True
        )

        print(f"[Thread-{flow_type}] Đang mở https://m.facebook.com/ ...")
        driver.get("https://m.facebook.com/")
        
        # Đợi trang nạp và kiểm tra xem profile trình duyệt đã đăng nhập sẵn chưa
        print(f"[Thread-{flow_type}] Kiểm tra trạng thái đăng nhập sẵn có...")
        logged_in = False
        start_check = time.time()
        while time.time() - start_check < 8:
            time.sleep(2)
            if check_is_logged_in(driver, uid):
                logged_in = True
                break
            if driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email"):
                break

        # Nếu đã có sẵn trạng thái login thì BỎ QUA toàn bộ bước login
        if logged_in:
            print(f"[Thread-{flow_type}] ✅ Trình duyệt đã có sẵn phiên đăng nhập (bỏ qua bước login)!")
        else:
            print(f"[Thread-{flow_type}] ⚠️ Chưa có phiên đăng nhập. Bắt đầu quy trình login...")
            
            # Bước 1: Thử nạp cookie
            if actual_cookies:
                print(f"[Thread-{flow_type}] Nạp cookie vào trình duyệt...")
                expiry_time = int(time.time()) + (365 * 24 * 3600)
                for c in actual_cookies:
                    try:
                        c["expiry"] = expiry_time
                        driver.add_cookie(c)
                    except Exception:
                        pass
                driver.refresh()
                time.sleep(5)
                logged_in = check_is_logged_in(driver, uid)

            if logged_in:
                print(f"[Thread-{flow_type}] ✅ Đăng nhập bằng Cookie thành công!")
            else:
                print(f"[Thread-{flow_type}] ⚠️ Cookie không dùng được hoặc hết hạn. Tiến hành đăng nhập bằng UID / Mật khẩu...")

                # Đảm bảo có ô nhập email
                email_inputs = driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")
                if not email_inputs:
                    driver.get("https://m.facebook.com/login/")
                    time.sleep(3)
                    email_inputs = driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")

                if not email_inputs:
                    print(f"[Thread-{flow_type}] ❌ Không tìm thấy form đăng nhập!")
                else:
                    # Nhập UID / Email
                    email_el = email_inputs[0]
                    email_el.clear()
                    email_el.send_keys(uid)
                    time.sleep(1)

                    # Nhập Password
                    pass_inputs = driver.find_elements(By.ID, "m_login_password") or driver.find_elements(By.NAME, "pass")
                    pass_el = None
                    if pass_inputs:
                        pass_el = pass_inputs[0]
                        pass_el.clear()
                        pass_el.send_keys(password)
                        time.sleep(1)

                    # Click nút Log in
                    login_buttons = (
                        driver.find_elements(By.XPATH, "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập']")
                        or driver.find_elements(By.XPATH, "//*[@role='button'][.//*[text()='Log in' or text()='Đăng nhập']]")
                        or driver.find_elements(By.NAME, "login")
                        or driver.find_elements(By.XPATH, "//button[@type='submit']")
                    )

                    if login_buttons:
                        login_btn = login_buttons[0]
                        try:
                            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", login_btn)
                            time.sleep(1)
                            login_btn.click()
                        except Exception:
                            driver.execute_script("arguments[0].click();", login_btn)
                        print(f"[Thread-{flow_type}] Đã nhấn nút Đăng nhập. Chờ kết quả...")
                    elif pass_el:
                        pass_el.send_keys(Keys.ENTER)

                    # Chờ xem đăng nhập thành công hay không (tối đa 30s)
                    start_login_wait = time.time()
                    while time.time() - start_login_wait < 30:
                        time.sleep(2)
                        if check_is_logged_in(driver, uid):
                            logged_in = True
                            break

                    if logged_in:
                        print(f"[Thread-{flow_type}] ✅ Đăng nhập bằng UID và Mật khẩu thành công!")
                    else:
                        print(f"[Thread-{flow_type}] ⚠️ Đang ở bước xác minh (2FA/Checkpoint) hoặc chưa thể hoàn tất login.")

        # Khi vào trang chủ thành công (ở cả 3 trường hợp: sẵn có, cookie, hoặc uid/pass)
        if logged_in:
            print(f"[Thread-{flow_type}] 🚀 Vào trang chủ thành công! Gọi module đổi ngôn ngữ tiếng Việt...")
            change_language_to_vietnamese(driver, flow_type=flow_type)
        else:
            print(f"[Thread-{flow_type}] ❌ Không thể vào trang chủ do chưa đăng nhập được.")

        print(f"[Thread-{flow_type}] Giữ trình duyệt mở...")
        while True:
            _ = driver.window_handles
            time.sleep(5)

    except Exception as e:
        print(f"[Thread-{flow_type}] Lỗi hoặc trình duyệt đóng: {e}")


def main():
    # --- Dùng cứng Account được chỉ định ---
    lines = [
        r"100073409336246|TCHFT19/12XO@J3DX5aoA6eq|datr=395DaRAckfQpY604cMdbSe7R;sb=395DabWAOZO4kw0ysAJmPEwJ;m_pixel_ratio=1.875;wd=385x860;fr=1I6cCWEKLQlPeLmRy.AWfvkmrNxybua7eaBJoF810R5O76xb6ujWkLO0npw-sLMhTklak.BpRLed..AAA.0.0.BpRPe_.AWeJXmCqWgRx7e_TT_Yc0UqzlbA;locale=en_US;pas=100073409336246:T7tgzQipj1;c_user=100073409336246;xs=44%3AQyyE3-I2sY_N2g%3A2%3A1766127543%3A-1%3A-1;|"
    ]

    print(f"[*] Chạy demo trực tiếp với dữ liệu cứng...")

    threads = []
    for i, acc in enumerate(lines):
        t = threading.Thread(target=run_account_flow, args=(acc, i))
        threads.append(t)
        t.start()
        time.sleep(5)

    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("\n[*] Dừng chương trình từ bàn phím.")

if __name__ == "__main__":
    main()
