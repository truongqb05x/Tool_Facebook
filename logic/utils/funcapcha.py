# -*- coding: utf-8 -*-
"""
Module hỗ trợ giải FunCaptcha (Arkose Labs) trên Facebook tự động qua OMOCaptcha Extension.
"""
import os
import time
from selenium.webdriver.common.by import By


def is_facebook_security_checkpoint(driver) -> bool:
    """
    Kiểm tra trang hiện tại có phải màn hình Running security checks / FunCaptcha không.
    """
    try:
        # Kiểm tra nhanh URL
        curr_url = (driver.current_url or "").lower()
        if "601051028565049" in curr_url:
            return False
        try:
            ps = (driver.page_source or "").lower()
            if "automated behavior" in ps or "hành vi tự động" in ps:
                return False
        except Exception:
            pass
        if "checkpoint" in curr_url:
            return True

        # Kiểm tra tiêu đề / nội dung trang
        page_text = ""
        try:
            body = driver.find_element(By.TAG_NAME, "body")
            page_text = (body.text or "").lower()
        except Exception:
            pass

        checkpoint_keywords = [
            "running security checks",
            "complete a challenge to verify you're a human",
            "solve a puzzle to continue",
            "trình kiểm tra bảo mật",
            "xác minh bạn là con người",
            "hoàn thành thử thách",
            "kiểm tra bảo mật"
        ]

        for kw in checkpoint_keywords:
            if kw in page_text:
                return True

        # Kiểm tra sự xuất hiện của iframe arkose / funcaptcha
        iframes = driver.find_elements(By.XPATH, "//iframe[contains(@src, 'arkose') or contains(@src, 'funcaptcha') or contains(@id, 'arkose') or contains(@id, 'fc-iframe')]")
        if iframes:
            return True

    except Exception:
        pass
    return False


def find_and_click_start_recursive(driver, depth: int = 0, max_depth: int = 4, log_prefix: str = "[Captcha]") -> bool:
    """
    Duyệt đệ quy tìm và nhấn nút 'Start' / 'Bắt đầu' của Arkose Labs
    (nút này thường nằm sâu bên trong iframe#arkose-captcha).
    """
    if depth > max_depth:
        return False

    # 1. Tìm nút Start ở frame hiện tại
    start_selectors = [
        "//button[contains(translate(., 'START', 'start'), 'start') or contains(., 'Bắt đầu')]",
        "//div[@role='button'][contains(translate(., 'START', 'start'), 'start') or contains(., 'Bắt đầu')]",
        "//a[@role='button'][contains(translate(., 'START', 'start'), 'start') or contains(., 'Bắt đầu')]",
        "//a[contains(translate(., 'START', 'start'), 'start')]",
        "button[aria-label*='Start' i]",
        "button[type='button']"
    ]

    for sel in start_selectors:
        try:
            if sel.startswith("//"):
                btns = driver.find_elements(By.XPATH, sel)
            else:
                btns = driver.find_elements(By.CSS_SELECTOR, sel)

            for btn in btns:
                text = (btn.text or btn.get_attribute("aria-label") or "").strip().lower()
                if "start" in text or "bắt đầu" in text:
                    try:
                        print(f"{log_prefix} 👉 Tìm thấy nút '{btn.text or text}', đang nhấn...")
                        btn.click()
                        return True
                    except Exception:
                        try:
                            driver.execute_script("arguments[0].click();", btn)
                            return True
                        except Exception:
                            pass
        except Exception:
            pass

    # 2. Duyệt các iframe con
    child_frames = driver.find_elements(By.TAG_NAME, "iframe")
    for cf in child_frames:
        try:
            driver.switch_to.frame(cf)
            if find_and_click_start_recursive(driver, depth=depth + 1, max_depth=max_depth, log_prefix=log_prefix):
                return True
            driver.switch_to.parent_frame()
        except Exception:
            try:
                driver.switch_to.parent_frame()
            except Exception:
                pass

    return False


def solve_facebook_funcaptcha_extension(driver, timeout: int = 180, log_prefix: str = "[Captcha-Extension]") -> bool:
    """
    Giải FunCaptcha (Arkose Labs) trên Facebook bằng OMOCaptcha Extension:
    - Bấm nút 'Start' nếu Arkose đang đợi bấm nút bắt đầu.
    - Để Extension OMOCaptcha tự động phát hiện, trích xuất dải ảnh sprite gốc,
      tính toán nấc xoay và submit hoàn toàn tự động.
    - Giám sát trạng thái checkpoint cho đến khi vượt qua thành công.
    """
    print(f"{log_prefix} 🚀 Kích hoạt OMOCaptcha Extension tự động giải FunCaptcha...")

    start_time = time.time()
    last_start_click = 0

    while time.time() - start_time < timeout:
        driver.switch_to.default_content()

        # Kiểm tra nếu đã vượt qua checkpoint
        if not is_facebook_security_checkpoint(driver):
            elapsed = time.time() - start_time
            print(f"{log_prefix} 🎉 VƯỢT CHECKPOINT THÀNH CÔNG! Extension OMOCaptcha đã giải xong ({elapsed:.1f}s).")
            return True

        # Hỗ trợ click nút 'Start' nếu Arkose đang chờ click bắt đầu
        if time.time() - start_time < 30 and (time.time() - last_start_click > 4):
            driver.switch_to.default_content()
            if find_and_click_start_recursive(driver, log_prefix=log_prefix):
                last_start_click = time.time()

        time.sleep(1.5)

    driver.switch_to.default_content()
    if not is_facebook_security_checkpoint(driver):
        print(f"{log_prefix} 🎉 Captcha đã hoàn thành!")
        return True

    print(f"{log_prefix} ⚠️ Hết thời gian chờ Extension giải Captcha ({timeout}s)!")
    return False


def solve_facebook_funcaptcha(
    driver,
    api_key: str = None,
    provider: str = None,
    timeout: int = 180,
    proxy: dict = None,
    log_prefix: str = "[Captcha]",
    **kwargs
) -> bool:
    """
    Hàm giải FunCaptcha trên Facebook (sử dụng OMOCaptcha Extension).
    """
    return solve_facebook_funcaptcha_extension(driver, timeout=timeout, log_prefix=log_prefix)


if __name__ == "__main__":
    import sys
    try:
        if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8')
        if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

    current_dir = os.path.dirname(os.path.abspath(__file__))
    logic_dir = os.path.dirname(current_dir)
    if logic_dir not in sys.path:
        sys.path.insert(0, logic_dir)

    print("=" * 65)
    print("🚀 CHẠY TEST ĐỘC LẬP: ARKOSE FUNCAPTCHA VỚI OMOCAPTCHA EXTENSION")
    print("=" * 65)

    try:
        from utils.driver_utils import create_driver
        test_uid = "100081142185359"
        test_pwd = r"TcHFo.30.12.rD@pdrL6LeTvFf"
        profile_path = os.path.join(logic_dir, "profiles", test_uid)

        print("\n🌐 Khởi tạo trình duyệt Chrome Mobile (Đã nạp sẵn Extension OMOCaptcha)...")
        driver, _, _ = create_driver(
            user_data_dir=profile_path,
            is_mobile=True,
            window_pos=(0, 0, 500, 700)
        )
        print("✅ Khởi tạo trình duyệt thành công!")

        print("\n📱 Truy cập https://m.facebook.com/ ...")
        driver.get("https://m.facebook.com/")
        time.sleep(3)

        email_el = driver.find_elements(By.ID, "m_login_email") or driver.find_elements(By.NAME, "email")
        pass_el = driver.find_elements(By.ID, "m_login_password") or driver.find_elements(By.NAME, "pass")
        if email_el and pass_el:
            print("🔑 Tự động điền tài khoản / mật khẩu test...")
            email_el[0].send_keys(test_uid)
            pass_el[0].send_keys(test_pwd)
            time.sleep(1)
            btn = driver.find_elements(By.XPATH, "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập' or contains(., 'Log in') or contains(., 'Đăng nhập')]")
            if btn:
                btn[0].click()
            time.sleep(5)

        print("🔍 Đang kiểm tra xem có màn hình FunCaptcha không...")
        is_cp = False
        for _ in range(8):
            if is_facebook_security_checkpoint(driver):
                is_cp = True
                break
            time.sleep(1)

        if is_cp:
            print("🛡️ Phát hiện màn hình FunCaptcha! Đang để OMOCaptcha Extension tự động giải...")
            res = solve_facebook_funcaptcha(
                driver=driver,
                timeout=180,
                log_prefix="[Test-Extension]"
            )
            print(f"\n🎯 KẾT QUẢ GIẢI CAPTCHA: {'✅ VƯỢT THÀNH CÔNG' if res else '❌ THẤT BẠI'}")
        else:
            print("ℹ️ Không phát hiện checkpoint FunCaptcha trên trang hiện tại.")

        print("\n⏸️ Giữ trình duyệt để bạn quan sát. Đóng cửa sổ Chrome khi muốn dừng test...")
        while True:
            _ = driver.window_handles
            time.sleep(3)

    except KeyboardInterrupt:
        print("\n🛑 Người dùng dừng test.")
    except Exception as err:
        print(f"\n⚠️ Lỗi: {err}")
