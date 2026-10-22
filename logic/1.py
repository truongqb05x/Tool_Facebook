import time
import os
import sys
import json
import logging
import threading

# Đảm bảo in tiếng Việt / ký tự đặc biệt không lỗi trên Windows
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# Đảm bảo đường dẫn import hoạt động dù chạy từ thư mục root hay Logic/
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

# Ẩn các log lỗi ồn ào của seleniumwire (mitmproxy)
logging.getLogger('seleniumwire').setLevel(logging.CRITICAL)

from utils.driver_utils import create_driver
from config import config
from utils.account_registry import parse_proxy_str

# Đường dẫn Extension OMOCaptcha cần test
EXTENSION_PATH = os.path.join(SCRIPT_DIR, "extensions", "omocaptcha")
if not os.path.exists(EXTENSION_PATH):
    EXTENSION_PATH = r"D:\facebook\Tools\Tool_Facebook\Logic\extensions\omocaptcha"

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


# ==============================================================================
# HÀM DEBUG CHI TIẾT TỪNG BƯỚC CÀI / NẠP EXTENSION
# ==============================================================================

def debug_step_1_inspect_files(ext_path, tag="DEBUG-EX"):
    """BƯỚC 1: Kiểm tra tài nguyên và cấu hình extension trên ổ đĩa."""
    print(f"\n[{tag}] " + "="*65)
    print(f"[{tag}] 🔍 [BƯỚC 1/4] KIỂM TRA FILE & CẤU HÌNH EXTENSION TRÊN ĐĨA")
    print(f"[{tag}] " + "="*65)
    print(f"[{tag}] 📁 Thư mục Extension: {ext_path}")

    if not os.path.exists(ext_path):
        print(f"[{tag}] ❌ Thư mục Extension KHÔNG TỒN TẠI trên đĩa!")
        return {"ok": False, "error": "Folder not found"}

    print(f"[{tag}]   ├─ Thư mục tồn tại: ✅ Có")

    manifest_path = os.path.join(ext_path, "manifest.json")
    if not os.path.exists(manifest_path):
        print(f"[{tag}] ❌ Không tìm thấy file manifest.json tại: {manifest_path}")
        return {"ok": False, "error": "manifest.json not found"}

    manifest_data = {}
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)

        name = manifest_data.get("name", "Unknown")
        ver = manifest_data.get("version", "Unknown")
        mv = manifest_data.get("manifest_version", "Unknown")
        print(f"[{tag}]   ├─ File manifest.json: ✅ Hợp lệ ({os.path.getsize(manifest_path):,} bytes)")
        print(f"[{tag}]   ├─ Tên Extension: {name}")
        print(f"[{tag}]   ├─ Phiên bản: v{ver} (Manifest v{mv})")

        # Kiểm tra Service Worker / Background
        bg = manifest_data.get("background", {})
        sw = bg.get("service_worker", "")
        if sw:
            sw_clean = sw.lstrip("/\\")
            sw_full = os.path.join(ext_path, sw_clean)
            if os.path.exists(sw_full):
                print(f"[{tag}]   ├─ Service Worker: ✅ {sw} ({os.path.getsize(sw_full):,} bytes)")
            else:
                print(f"[{tag}]   ├─ Service Worker: ❌ File không tồn tại trên đĩa ({sw_full})")

        # Kiểm tra popup / default_popup
        action = manifest_data.get("action", {})
        popup = action.get("default_popup", "")
        if popup:
            popup_full = os.path.join(ext_path, popup.lstrip("/\\"))
            status_p = "✅ Có" if os.path.exists(popup_full) else "⚠️ Không thấy file"
            print(f"[{tag}]   ├─ Popup UI ({popup}): {status_p}")

        # Kiểm tra Content Scripts
        content_scripts = manifest_data.get("content_scripts", [])
        print(f"[{tag}]   ├─ Content Scripts: Đã khai báo {len(content_scripts)} nhóm script")
        for idx, cs in enumerate(content_scripts[:2], 1):
            js_files = cs.get("js", [])
            print(f"[{tag}]      • Nhóm {idx}: js={js_files}")
        if len(content_scripts) > 2:
            print(f"[{tag}]      • ... và {len(content_scripts) - 2} nhóm khác")

    except Exception as e:
        print(f"[{tag}] ❌ Lỗi đọc manifest.json: {e}")
        return {"ok": False, "error": str(e)}

    # Kiểm tra configs.json
    configs_path = os.path.join(ext_path, "configs.json")
    configs_info = {}
    if os.path.exists(configs_path):
        try:
            with open(configs_path, "r", encoding="utf-8") as f:
                cfgs = json.load(f)
            api_key = str(cfgs.get("api_key", "")).strip()
            power_on = cfgs.get("power_on", False)
            key_preview = f"{api_key[:10]}...{api_key[-6:]}" if len(api_key) > 20 else (api_key or "Chưa điền")

            active_modules = [k for k, v in cfgs.items() if isinstance(v, dict) and v.get("isActive")]

            print(f"[{tag}]   ├─ File configs.json: ✅ Có")
            print(f"[{tag}]   │  ├─ Trạng thái: {'🟢 BẬT (power_on = true)' if power_on else '🔴 TẮT (power_on = false)'}")
            print(f"[{tag}]   │  ├─ API Key: {key_preview} ({'✅ Hợp lệ' if len(api_key) > 10 else '⚠️ Trống hoặc không hợp lệ'})")
            print(f"[{tag}]   │  └─ Modules bật: {', '.join(active_modules) if active_modules else 'Không có'}")
            configs_info = {"api_key": api_key, "power_on": power_on, "active_modules": active_modules}
        except Exception as e:
            print(f"[{tag}]   ├─ File configs.json: ⚠️ Lỗi đọc ({e})")
    else:
        print(f"[{tag}]   ├─ File configs.json: ⚠️ Không tìm thấy")

    return {
        "ok": True,
        "name": manifest_data.get("name"),
        "version": manifest_data.get("version"),
        "manifest_version": manifest_data.get("manifest_version"),
        "configs": configs_info
    }


def debug_step_2_inspect_profile(profile_path, tag="DEBUG-EX"):
    """BƯỚC 2: Kiểm tra Chrome Profile và Developer Mode trong Preferences."""
    print(f"\n[{tag}] " + "="*65)
    print(f"[{tag}] 📁 [BƯỚC 2/4] KIỂM TRA CHROME PROFILE & DEVELOPER MODE")
    print(f"[{tag}] " + "="*65)
    print(f"[{tag}] 📂 Profile Path: {profile_path}")

    if not os.path.exists(profile_path):
        print(f"[{tag}]   └─ Trạng thái: Profile mới (sẽ được Chrome khởi tạo)")
        return

    prefs_file = os.path.join(profile_path, "Default", "Preferences")
    sec_prefs_file = os.path.join(profile_path, "Default", "Secure Preferences")

    if os.path.exists(prefs_file):
        try:
            with open(prefs_file, "r", encoding="utf-8") as f:
                prefs = json.load(f)
            dev_mode = prefs.get("extensions", {}).get("ui", {}).get("developer_mode", False)
            status_dm = "🟢 ĐÃ BẬT (True)" if dev_mode else "🟡 CHƯA BẬT (False -> driver_utils sẽ tự kích hoạt)"
            print(f"[{tag}]   ├─ File Preferences: ✅ Có | developer_mode: {status_dm}")
        except Exception as e:
            print(f"[{tag}]   ├─ File Preferences: ⚠️ Lỗi đọc: {e}")
    else:
        print(f"[{tag}]   ├─ File Preferences: Chưa tạo (profile lần đầu)")

    if os.path.exists(sec_prefs_file):
        try:
            with open(sec_prefs_file, "r", encoding="utf-8") as f:
                sec_prefs = json.load(f)
            ext_settings = sec_prefs.get("extensions", {}).get("settings", {})
            print(f"[{tag}]   └─ Secure Preferences: Ghi nhận {len(ext_settings)} extension(s)")
            for ext_id, meta in ext_settings.items():
                name = meta.get("manifest", {}).get("name", "N/A")
                print(f"[{tag}]      • {name} (ID: {ext_id})")
        except Exception:
            pass


def debug_step_3_launch_driver(profile_path, proxy_config, win_pos, ext_path, tag="DEBUG-EX"):
    """BƯỚC 3: Cấu hình tham số và kích hoạt Chrome Driver."""
    print(f"\n[{tag}] " + "="*65)
    print(f"[{tag}] 🚀 [BƯỚC 3/4] CẤU HÌNH THAM SỐ KHỞI ĐỘNG VÀ MỞ CHROME")
    print(f"[{tag}] " + "="*65)
    print(f"[{tag}]   ├─ Cờ nạp Extension: --load-extension={ext_path}")
    print(f"[{tag}]   ├─ Cờ loại bỏ Automation: excludeSwitches=['enable-automation']")
    print(f"[{tag}]   ├─ Vô hiệu Automation Extension: useAutomationExtension=False")
    print(f"[{tag}]   └─ Đang gọi create_driver() ...")

    t0 = time.time()
    driver, wait, resolved_proxy = create_driver(
        user_data_dir=profile_path,
        proxy_config=proxy_config,
        window_pos=win_pos,
        is_mobile=False
    )
    elapsed = time.time() - t0
    print(f"[{tag}]   └─ ✅ ChromeDriver đã mở thành công sau {elapsed:.2f}s!")
    return driver, wait, resolved_proxy


def debug_step_4_verify_runtime_extension(driver, ext_path, tag="DEBUG-EX"):
    """BƯỚC 4: Xác minh Extension thực tế trong Chrome runtime qua chrome://version và CDP."""
    print(f"\n[{tag}] " + "="*65)
    print(f"[{tag}] 🔬 [BƯỚC 4/4] XÁC MINH EXTENSION TRONG CHROME RUNTIME")
    print(f"[{tag}] " + "="*65)

    # 1. Mở chrome://version/ và kiểm tra Command Line
    actual_cmd_line = ""
    has_load_ext_flag = False
    try:
        driver.get("chrome://version/")
        time.sleep(1)
        chrome_ver = driver.capabilities.get("browserVersion", "Unknown")
        print(f"[{tag}]   ├─ Phiên bản Chrome: {chrome_ver}")

        try:
            cmd_el = driver.find_element("id", "command_line")
            actual_cmd_line = cmd_el.text
            has_load_ext_flag = "--load-extension" in actual_cmd_line
            print(f"[{tag}]   ├─ Kiểm tra Command Line thực tế của Chrome:")
            if has_load_ext_flag:
                print(f"[{tag}]   │  ✅ CỜ --load-extension ĐÃ XUẤT HIỆN trong Command Line!")
            else:
                print(f"[{tag}]   │  ⚠️ CẢNH BÁO: Không tìm thấy --load-extension trong Command Line!")

            # In trích đoạn cờ liên quan
            for arg in actual_cmd_line.split(" --"):
                if "extension" in arg.lower() or "automation" in arg.lower():
                    print(f"[{tag}]   │  • --{arg.strip()}")
        except Exception as e:
            print(f"[{tag}]   ├─ ⚠️ Không thể trích xuất element #command_line: {e}")
    except Exception as e:
        print(f"[{tag}]   ├─ ⚠️ Lỗi khi mở chrome://version/: {e}")

    # 2. Sử dụng CDP để quét Targets trong Chrome
    print(f"\n[{tag}]   🔍 Đang quét Targets trong Chrome bằng CDP (Chrome DevTools Protocol)...")
    detected_extensions = []
    try:
        targets_res = driver.execute_cdp_cmd("Target.getTargets", {})
        targets = targets_res.get("targetInfos", [])
        print(f"[{tag}]   ├─ Tổng số Target đang chạy trong Chrome: {len(targets)}")

        for t in targets:
            url = t.get("url", "")
            target_type = t.get("type", "")
            title = t.get("title", "")
            target_id = t.get("targetId", "")

            if url.startswith("chrome-extension://") or target_type in ("service_worker", "background_page"):
                ext_id = ""
                if url.startswith("chrome-extension://"):
                    parts = url.replace("chrome-extension://", "").split("/")
                    ext_id = parts[0]

                detected_extensions.append({
                    "id": ext_id,
                    "type": target_type,
                    "title": title,
                    "url": url,
                    "targetId": target_id
                })
                print(f"[{tag}]   │  🧩 [PHÁT HIỆN TARGET EXTENSION]:")
                print(f"[{tag}]   │     • Extension ID: {ext_id}")
                print(f"[{tag}]   │     • Loại Target : {target_type}")
                print(f"[{tag}]   │     • Tiêu đề     : {title or '(Không có tiêu đề)'}")
                print(f"[{tag}]   │     • URL         : {url}")
                print(f"[{tag}]   │     • Target ID   : {target_id}")

    except Exception as e:
        print(f"[{tag}]   ├─ ⚠️ Lỗi khi gọi CDP Target.getTargets: {e}")

    ext_active = len(detected_extensions) > 0
    primary_id = detected_extensions[0]["id"] if detected_extensions else None

    # 3. Thử mở popup giao diện của Extension để xác minh hoàn toàn
    popup_ok = False
    if primary_id:
        popup_url = f"chrome-extension://{primary_id}/index.html"
        print(f"\n[{tag}]   🌐 Kiểm tra truy cập trang GUI Extension: {popup_url}")
        try:
            driver.get(popup_url)
            time.sleep(1)
            page_title = driver.title
            print(f"[{tag}]   ├─ Tiêu đề trang GUI: '{page_title}'")
            popup_ok = True
            print(f"[{tag}]   └─ ✅ Giao diện Extension OMOCaptcha mở thành công!")
        except Exception as e:
            print(f"[{tag}]   └─ ⚠️ Không thể mở trang GUI Extension: {e}")

    return {
        "active": ext_active,
        "primary_id": primary_id,
        "extensions": detected_extensions,
        "cmd_line_has_flag": has_load_ext_flag,
        "popup_ok": popup_ok
    }


def print_extension_debug_summary(file_res, runtime_res, ext_path, tag="DEBUG-EX"):
    """In bảng tổng kết toàn diện quá trình cài đặt Extension."""
    print("\n" + "#"*70)
    print(f"[{tag}] 📋 BẢNG TỔNG KẾT QUÁ TRÌNH CÀI & NẠP EXTENSION OMOCAPTCHA")
    print("#"*70)

    f_ok = file_res.get("ok", False)
    name = file_res.get("name", "OMOCaptcha")
    ver = file_res.get("version", "?")
    cfgs = file_res.get("configs", {})
    api_key_valid = bool(cfgs.get("api_key"))
    power_on = cfgs.get("power_on", False)

    cmd_ok = runtime_res.get("cmd_line_has_flag", False)
    active = runtime_res.get("active", False)
    ext_id = runtime_res.get("primary_id") or "Chưa phát hiện"
    popup_ok = runtime_res.get("popup_ok", False)

    print(f"[{tag}] 1. File & Thư mục       : {'✅ TỒN TẠI' if f_ok else '❌ LỖI'} ({ext_path})")
    print(f"[{tag}] 2. Manifest & Config     : {'✅ HỢP LỆ' if f_ok else '❌ LỖI'} ({name} v{ver})")
    print(f"[{tag}] 3. Cấu hình OMOCaptcha   : {'✅ SẴN SÀNG' if api_key_valid else '⚠️ CHƯA CÓ KEY'} (Công tắc: {'BẬT' if power_on else 'TẮT'})")
    print(f"[{tag}] 4. Cờ Chrome Command Line: {'✅ ĐÃ NẠP' if cmd_ok else '⚠️ KHÔNG RÕ'}")
    print(f"[{tag}] 5. Chrome CDP Runtime     : {'✅ ĐANG CHẠY' if active else '❌ CHƯA PHÁT HIỆN'}")
    if active:
        print(f"[{tag}]    └─ Extension ID        : {ext_id}")
    print(f"[{tag}] 6. Giao diện GUI Popup    : {'✅ LOAD THÀNH CÔNG' if popup_ok else '⚠️ CHƯA THỬ/LỖI'}")
    print("-" * 70)

    if active and f_ok:
        print(f"[{tag}] 🎉 KẾT LUẬN: EXTENSION OMOCAPTCHA ĐÃ ĐƯỢC CÀI ĐẶT & HOẠT ĐỘNG HOÀN TOÀN BÌNH THƯỜNG!")
    elif cmd_ok and not active:
        print(f"[{tag}] ⚠️ KẾT LUẬN: Cờ --load-extension đã nạp nhưng Service Worker chưa thức dậy.")
    else:
        print(f"[{tag}] ❌ KẾT LUẬN: CÓ LỖI XẢY RA TRONG QUÁ TRÌNH CÀI NẠP EXTENSION!")
    print("#"*70 + "\n")


# ==============================================================================
# HÀM MỞ CHROME & MAIN TEST
# ==============================================================================

def open_chrome(cookie_line, window_index=0):
    flow_type = str(window_index)
    tag = f"Thread-{flow_type}"
    parts = cookie_line.split("|")
    uid = parts[0].strip() if parts else "default_profile"

    print(f"\n[{tag}] ======================================================")
    print(f"[{tag}] 🚀 BẮT ĐẦU QUY TRÌNH MỞ CHROME & DEBUG EXTENSION")
    print(f"[{tag}] UID: {uid}")
    print(f"[{tag}] ======================================================")

    # BƯỚC 1: Kiểm tra file extension
    file_res = debug_step_1_inspect_files(EXTENSION_PATH, tag=tag)

    # Lấy proxy nếu có trong chuỗi tài khoản
    proxy_str = None
    for p in parts[1:]:
        p = p.strip()
        if ":" in p and len(p.split(":")) in (2, 4) and not p.startswith("http"):
            proxy_str = p
            break

    proxy_config = parse_proxy_str(proxy_str) if proxy_str else None
    if proxy_config:
        print(f"[{tag}] 🌐 Proxy sử dụng: {proxy_str}")

    profile_path = get_profile_path(uid)
    win_pos = get_window_pos(window_index)

    # BƯỚC 2: Kiểm tra profile preferences
    debug_step_2_inspect_profile(profile_path, tag=tag)

    try:
        # BƯỚC 3: Mở Chrome Driver
        driver, wait, _ = debug_step_3_launch_driver(
            profile_path=profile_path,
            proxy_config=proxy_config,
            win_pos=win_pos,
            ext_path=EXTENSION_PATH,
            tag=tag
        )

        current_ua = driver.execute_script("return navigator.userAgent;")
        print(f"[{tag}] 🎭 User-Agent: {current_ua}")

        # BƯỚC 4: Xác minh extension trong runtime
        runtime_res = debug_step_4_verify_runtime_extension(driver, EXTENSION_PATH, tag=tag)

        # In bảng tổng kết
        print_extension_debug_summary(file_res, runtime_res, EXTENSION_PATH, tag=tag)

        # Điều hướng đến trang test thực tế
        print(f"[{tag}] 🌐 Đang truy cập trang web test https://tuongtaccheo.com/index.php/ ...")
        driver.get("https://tuongtaccheo.com/index.php/")
        print(f"[{tag}] ✅ Trình duyệt đã sẵn sàng với Extension OMOCaptcha tự động giải captcha.")

        # Giữ trình duyệt mở & tự động xử lý cảnh báo hành vi tự động nếu người dùng mở Facebook
        while True:
            _ = driver.window_handles
            try:
                curr_url = (driver.current_url or "").lower()
                if "facebook.com" in curr_url:
                    from actions.m_facebook.login import handle_save_device_flow
                    handle_save_device_flow(driver, uid=tag, flow_type="0")
            except Exception:
                pass
            time.sleep(3)

    except Exception as e:
        print(f"[{tag}] Trình duyệt đã đóng hoặc lỗi: {e}")


def main():
    lines = [
        r"1000734011934611"
    ]

    print("*" * 70)
    print("🚀 TOOL_FACEBOOK: DEBUG QUÁ TRÌNH CÀI & NẠP EXTENSION OMOCAPTCHA")
    print(f"📁 Đường dẫn Extension mục tiêu: {EXTENSION_PATH}")
    print("*" * 70)

    threads = []
    for i, acc in enumerate(lines):
        t = threading.Thread(target=open_chrome, args=(acc, i))
        threads.append(t)
        t.start()
        time.sleep(2)

    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("\n[*] Dừng chương trình từ bàn phím.")


if __name__ == "__main__":
    main()
