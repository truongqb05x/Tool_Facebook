import time
import random
import requests
import json
import os
import shutil

from seleniumwire import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

from config import config

def resolve_resource_path(filename):
    """Tìm đường dẫn file trong resources dù chạy từ root hay Logic"""
    candidates = [
        os.path.join("resources", filename),
        os.path.join("Logic", "resources", filename),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", filename),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0]

MAX_RETRY = 5
UA_FILE = resolve_resource_path("useragent.txt")
UA_MOBILE_FILE = resolve_resource_path("useragent_mobie.txt")
DEFAULT_DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def load_user_agents(is_mobile=False):
    uas = []
    target_file = UA_MOBILE_FILE if is_mobile else UA_FILE
    try:
        if os.path.exists(target_file):
            with open(target_file, "r", encoding="utf-8") as f:
                for line in f:
                    ua = line.strip()
                    if ua:
                        uas.append(ua)
        elif getattr(config, 'RESOURCE_LOGGING', True):
            pass # print(f"⚠️ Không tìm thấy {target_file}")
    except Exception as e:
        if getattr(config, 'RESOURCE_LOGGING', True):
            pass # print(f"⚠️ Lỗi đọc {target_file}: {e}")
            
    # Mặc định an toàn cho www: nếu danh sách trống thì dùng Desktop UA chuẩn
    if not is_mobile and not uas:
        uas = [DEFAULT_DESKTOP_UA]
    return uas


def load_mobile_user_agents():
    return load_user_agents(is_mobile=True)


def get_random_ua(uas):
    if not uas:
        return None
    ua = random.choice(uas)
    # print(f"🎭 User-Agent: {ua}")
    return ua


def get_real_ip():
    try:
        return requests.get("https://icanhazip.com", timeout=8).text.strip()
    except:
        return "UNKNOWN"


def is_image_disabled(disable_image_param=None):
    """
    Kiểm tra xem có bật tùy chọn 'Tắt tải ảnh' hay không.
    Ưu tiên:
    1. Tham số truyền trực tiếp
    2. config.DISABLE_IMAGE_LOAD (runtime config từ task json)
    3. File settings.json của Tool (do C# lưu từ SettingsWindow)
    4. config.LOAD_IMAGES trong config.py (nếu có)
    """
    if disable_image_param is not None:
        return bool(disable_image_param)
        
    if hasattr(config, 'DISABLE_IMAGE_LOAD') and config.DISABLE_IMAGE_LOAD is not None:
        return bool(config.DISABLE_IMAGE_LOAD)

    candidate_paths = [
        "settings.json",
        os.path.join("..", "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings.json"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "settings.json"),
    ]
    for p in candidate_paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "disableImageLoad" in data:
                        return bool(data.get("disableImageLoad"))
                    if "DisableImageLoad" in data:
                        return bool(data.get("DisableImageLoad"))
            except Exception:
                pass

    if hasattr(config, 'LOAD_IMAGES'):
        return not bool(config.LOAD_IMAGES)

    return False


def _enable_developer_mode_in_profile(user_data_dir):
    """Bật developer mode trong Chrome Preferences để Chrome chấp nhận unpacked extension.
    Phải gọi TRƯỚC khi khởi động driver.
    """
    if not user_data_dir:
        return
    prefs_path = os.path.join(user_data_dir, "Default", "Preferences")
    if not os.path.exists(prefs_path):
        return
    try:
        with open(prefs_path, "r", encoding="utf-8") as f:
            prefs = json.load(f)
        ext_ui = prefs.setdefault("extensions", {}).setdefault("ui", {})
        if not ext_ui.get("developer_mode", False):
            ext_ui["developer_mode"] = True
            with open(prefs_path, "w", encoding="utf-8") as f:
                json.dump(prefs, f, separators=(",", ":"))
    except Exception:
        pass


def _clean_stale_lock_files(user_data_dir):
    """Xóa các file lock hoặc DevToolsActivePort cũ có thể khiến ChromeDriver báo Chrome crashed."""
    if not user_data_dir or not os.path.exists(user_data_dir):
        return
    for fname in ["DevToolsActivePort", "SingletonLock", "SingletonCookie", "SingletonSocket"]:
        target = os.path.join(user_data_dir, fname)
        if os.path.exists(target):
            try:
                os.remove(target)
            except Exception:
                pass


def _find_system_chrome():
    """Kiểm tra xem Google Chrome có được cài đặt sẵn trên máy không."""
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return shutil.which("chrome") or shutil.which("google-chrome")


def _sanitize_profile_for_downgrade(user_data_dir, using_portable_141=False):
    """
    Nếu người dùng bắt buộc dùng Chrome 141 portable nhưng profile từng mở ở phiên bản cao hơn (Chrome 155+),
    dọn dẹp cache không tương thích để tránh crash.
    Nếu đang dùng Chrome hệ thống thì bỏ qua hoàn toàn để giữ nguyên dữ liệu đăng nhập.
    """
    if not using_portable_141 or not user_data_dir or not os.path.exists(user_data_dir):
        return
    last_ver_file = os.path.join(user_data_dir, "Last Version")
    if os.path.exists(last_ver_file):
        try:
            with open(last_ver_file, "r", encoding="utf-8", errors="ignore") as f:
                last_ver_str = f.read().strip()
            major_ver = int(last_ver_str.split(".")[0]) if "." in last_ver_str else 0
            if major_ver > 141:
                default_dir = os.path.join(user_data_dir, "Default")
                if os.path.exists(default_dir):
                    conflict_items = [
                        "Affiliation Database", "Affiliation Database-journal",
                        "Account Web Data", "Account Web Data-journal",
                        "Web Data", "Web Data-journal",
                        "History", "History-journal",
                        "Login Data", "Login Data-journal",
                        "Top Sites", "Top Sites-journal",
                        "Favicons", "Favicons-journal",
                        "Shortcuts", "Shortcuts-journal",
                        "DawnGraphiteCache", "DawnWebGPUCache", "GPUCache"
                    ]
                    for item in conflict_items:
                        p = os.path.join(default_dir, item)
                        if os.path.exists(p):
                            try:
                                if os.path.isdir(p):
                                    shutil.rmtree(p, ignore_errors=True)
                                else:
                                    os.remove(p)
                            except Exception:
                                pass
                with open(last_ver_file, "w", encoding="utf-8") as f:
                    f.write("141.0.7390.122")
        except Exception:
            pass



def _resolve_resource_path(relative_or_abs_path):
    """Tìm đường dẫn tệp tài nguyên, hỗ trợ cả đường dẫn tương đối và tuyệt đối."""
    if not relative_or_abs_path:
        return None
    if os.path.isabs(relative_or_abs_path) and os.path.exists(relative_or_abs_path):
        return os.path.abspath(relative_or_abs_path)
    base_proj_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tool_root = os.path.dirname(base_proj_dir)
    candidates = [
        os.path.join(base_proj_dir, relative_or_abs_path),
        os.path.join(os.getcwd(), relative_or_abs_path),
        os.path.join(tool_root, relative_or_abs_path),
    ]
    for c in candidates:
        if os.path.exists(c):
            return os.path.abspath(c)
    return None


def _find_extension_paths(base_proj_dir):
    """Tìm đường dẫn unpacked extension và .crx file."""
    ext_unpacked_candidates = [
        r"D:\facebook\Tools\Tool_Facebook\Logic\extensions\omocaptcha",
        os.path.join(base_proj_dir, "extensions", "omocaptcha"),
        os.path.join(os.getcwd(), "Logic", "extensions", "omocaptcha"),
        os.path.join(os.getcwd(), "extensions", "omocaptcha"),
    ]
    crx_candidates = [
        r"D:\facebook\Tools\Tool_Facebook\Logic\extensions\omocaptcha.crx",
        os.path.join(base_proj_dir, "extensions", "omocaptcha.crx"),
        os.path.join(os.getcwd(), "Logic", "extensions", "omocaptcha.crx"),
        os.path.join(os.getcwd(), "extensions", "omocaptcha.crx"),
    ]
    unpacked = None
    for ep in ext_unpacked_candidates:
        if os.path.exists(ep) and os.path.exists(os.path.join(ep, "manifest.json")):
            unpacked = os.path.abspath(ep)
            break
    crx = None
    for cp in crx_candidates:
        if os.path.exists(cp):
            crx = os.path.abspath(cp)
            break
    return unpacked, crx


def build_chrome_options(user_data_dir=None, window_pos=None, user_agent=None, is_mobile=False, disable_image=None):
    chrome_options = Options()
    
    # Cấu hình Chrome Binary:
    # 1. Nếu config chỉ định CHROME_BINARY_PATH -> dùng cấu hình đó
    # 2. Nếu config là None -> kiểm tra Chrome hệ thống. Nếu có Chrome hệ thống -> để None (dùng hệ thống)
    # 3. Nếu không có Chrome hệ thống -> fallback sang portable Chrome 141 trong resources/chrome_141
    chrome_bin_cfg = getattr(config, 'CHROME_BINARY_PATH', None)
    resolved_bin = _resolve_resource_path(chrome_bin_cfg) if chrome_bin_cfg else None
    if not resolved_bin and not _find_system_chrome():
        portable_chrome = _resolve_resource_path("resources/chrome_141/chrome-win64/chrome.exe")
        if portable_chrome and os.path.exists(portable_chrome):
            resolved_bin = portable_chrome

    if resolved_bin:
        chrome_options.binary_location = resolved_bin

    is_using_portable_141 = bool(resolved_bin and "chrome_141" in str(resolved_bin).lower())

    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--disable-software-rasterizer")
    chrome_options.add_argument("--disable-logging")
    chrome_options.add_argument("--log-level=3")
    chrome_options.add_argument("--silent")
    chrome_options.add_argument("--disable-crash-reporter")
    chrome_options.add_argument("--disable-in-process-stack-traces")
    chrome_options.add_argument("--output=/dev/null")
    
    if user_data_dir:
        _clean_stale_lock_files(user_data_dir)
        _sanitize_profile_for_downgrade(user_data_dir, using_portable_141=is_using_portable_141)
        chrome_options.add_argument(f"--user-data-dir={user_data_dir}")
        chrome_options.add_argument("--profile-directory=Default")
        # Bật developer mode trong profile để Chrome chấp nhận --load-extension
        _enable_developer_mode_in_profile(user_data_dir)

    chrome_options.page_load_strategy = "eager"
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("--disable-notifications")

    # Cấu hình cửa sổ thu nhỏ & vị trí nếu có
    if window_pos:
        x, y, w, h = window_pos
        chrome_options.add_argument(f"--window-position={x},{y}")
        chrome_options.add_argument(f"--window-size={w},{h}")
    else:
        chrome_options.add_argument("--start-maximized")

    # ===== NẠP EXTENSION OMOCAPTCHA =====
    # Dùng --load-extension với thư mục unpacked — cách duy nhất đảm bảo extension chạy
    # LUẦU Ý: add_extension() với .crx không có signature sẽ bị Chrome unpack nhưng không activate
    base_proj_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    unpacked_path, _ = _find_extension_paths(base_proj_dir)
    print("Extension path:", repr(unpacked_path))

    if unpacked_path:
        manifest_path = os.path.join(unpacked_path, "manifest.json")

        print("Manifest exists:", os.path.isfile(manifest_path))

        if os.path.isfile(manifest_path):
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)

            print("Extension name:", manifest.get("name"))
            print("Extension version:", manifest.get("version"))
            print("Manifest version:", manifest.get("manifest_version"))
    if unpacked_path:
        chrome_options.add_argument(f"--load-extension={unpacked_path}")
        print("Chrome load-extension argument added.")
        print("Chrome options:", chrome_options.arguments)

    # ===== USER AGENT =====
    if user_agent:
        chrome_options.add_argument(f"--user-agent={user_agent}")
    elif is_mobile:
        # Khi chọn mobile (m) mà chưa có UA cụ thể -> lấy từ useragent_mobie.txt
        uas = load_user_agents(is_mobile=True)
        if uas:
            ua = get_random_ua(uas)
            if ua:
                chrome_options.add_argument(f"--user-agent={ua}")
    else:
        # MẶC ĐỊNH CHO WWW (Desktop UA)
        uas = load_user_agents(is_mobile=False)
        ua = get_random_ua(uas) if uas else DEFAULT_DESKTOP_UA
        if ua:
            chrome_options.add_argument(f"--user-agent={ua}")

    # Tùy chọn tắt tải hình ảnh để tiết kiệm băng thông/tăng tốc
    disabled = is_image_disabled(disable_image)
    if disabled:
        chrome_options.add_argument("--blink-settings=imagesEnabled=false")
        images_val = 2 # 2: Block
    else:
        images_val = 1 # 1: Allow

    # QUAN TRỌNG: loại bỏ --enable-automation để Chrome không ngầm tắt extensions
    # ChromeDriver tự động thêm --enable-automation, flag này trigger --disable-extensions bên trong Chrome
    # Dẫn đến --load-extension và add_extension() đều bị bỏ qua hoàn toàn
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)

    prefs = {
        "profile.managed_default_content_settings.images": images_val,
        "profile.default_content_setting_values.images": images_val,
        "profile.managed_default_content_settings.videos": 2
    }
    chrome_options.add_experimental_option("prefs", prefs)

    return chrome_options

import threading
_driver_path_lock = threading.Lock()
_resolved_driver_path = None

def get_service():
    """Lấy Service object, ưu tiên path thủ công từ config nếu có. Có lock để tránh lỗi khi multi-thread."""
    global _resolved_driver_path
    
    manual_path = getattr(config, 'CHROMEDRIVER_PATH', None)
    resolved_driver = _resolve_resource_path(manual_path) if manual_path else None

    # Nếu không cấu hình CHROMEDRIVER_PATH và máy chưa có Chrome hệ thống -> fallback sang portable chromedriver 141
    if not resolved_driver and not _find_system_chrome():
        portable_driver = _resolve_resource_path("resources/chrome_141/chromedriver-win64/chromedriver.exe")
        if portable_driver and os.path.exists(portable_driver):
            resolved_driver = portable_driver

    if resolved_driver:
        svc = Service(executable_path=resolved_driver)
    else:
        with _driver_path_lock:
            if _resolved_driver_path is None:
                _resolved_driver_path = ChromeDriverManager().install()
        svc = Service(executable_path=_resolved_driver_path)

    # Fix GetHandleVerifier crash: ChromeDriver không inherit pipe handles từ WPF
    try:
        import subprocess as _sp
        svc.creation_flags = _sp.CREATE_NO_WINDOW
    except Exception:
        pass

    return svc

def create_driver(user_data_dir=None, proxy_config=None, window_pos=None, user_agent=None, is_mobile=False, disable_image=None):
    """
    Tạo driver với proxy, window pos và user_agent cụ thể.
    proxy_config là dict: {"host":..., "port":..., "user":..., "pass":...}
    Nếu is_mobile=True và không truyền user_agent thì tự động lấy từ useragent_mobie.txt.
    disable_image=True/False (nếu None sẽ tự phát hiện từ config/settings.json).
    """
    
    if proxy_config == "DIRECT" or not proxy_config:
        proxy_config = None

    seleniumwire_options = None
    if proxy_config:
        seleniumwire_options = {
            "proxy": {
                "http": f"http://{proxy_config['user']}:{proxy_config['pass']}@{proxy_config['host']}:{proxy_config['port']}",
                "https": f"http://{proxy_config['user']}:{proxy_config['pass']}@{proxy_config['host']}:{proxy_config['port']}",
            },
            "verify_ssl": False,
            "connection_timeout": 20,
            "request_timeout": 20
        }
    
    try:
        service = get_service()
        options = build_chrome_options(user_data_dir, window_pos, user_agent, is_mobile=is_mobile, disable_image=disable_image)
        
        if seleniumwire_options:
            driver = webdriver.Chrome(
                service=service,
                seleniumwire_options=seleniumwire_options,
                options=options
            )
        else:
            driver = webdriver.Chrome(
                service=service,
                options=options
            )
            
        driver.set_page_load_timeout(45)
        wait = WebDriverWait(driver, 20)
        return driver, wait, proxy_config
        
    except OSError as e:
        if "193" in str(e):
            print("\n" + "!"*50)
            print("❌ LỖI [WinError 193]: %1 is not a valid Win32 application")
            print("👉 Nguyên nhân: Bản Chromedriver tự động tải về không khớp kiến trúc VPS (32/64 bit).")
            print("👉 Cách xử lý: Tải Chromedriver thủ công fit với bản Chrome trên VPS,")
            print("   sau đó copy đường dẫn vào CHROMEDRIVER_PATH trong config/config.py")
            print("!"*50 + "\n")
        raise e
    except Exception as e:
        try:
            print(f"[ERROR] Lỗi khởi tạo driver: {e}")
        except Exception:
            pass
        raise e
