import time
import random
import requests
import json
import os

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


def build_chrome_options(user_data_dir=None, window_pos=None, user_agent=None, is_mobile=False, disable_image=None):
    chrome_options = Options()
    if user_data_dir:
        chrome_options.add_argument(f"--user-data-dir={user_data_dir}")
        chrome_options.add_argument("--profile-directory=Default")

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

    # Tự động nạp Extension OMOCaptcha nếu có trong dự án
    base_proj_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ext_candidates = [
        os.path.join(base_proj_dir, "extensions", "omocaptcha"),
        os.path.join(os.getcwd(), "Logic", "extensions", "omocaptcha"),
        os.path.join(os.getcwd(), "extensions", "omocaptcha"),
    ]
    for ep in ext_candidates:
        if os.path.exists(ep) and os.path.exists(os.path.join(ep, "manifest.json")):
            chrome_options.add_argument(f"--load-extension={ep}")
            break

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
    if manual_path:
        if not os.path.isabs(manual_path):
            project_root = os.getcwd()
            manual_path = os.path.join(project_root, manual_path)
            
        if os.path.exists(manual_path):
            return Service(executable_path=manual_path)
            
    with _driver_path_lock:
        if _resolved_driver_path is None:
            _resolved_driver_path = ChromeDriverManager().install()
            
    return Service(executable_path=_resolved_driver_path)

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
        print(f"❌ Lỗi khởi tạo driver: {e}")
        raise e
