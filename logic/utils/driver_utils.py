import base64
import json
import os
import random
import requests
import select
import socket
import socketserver
import subprocess
import sys
import threading
import time

from selenium import webdriver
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
DEFAULT_DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def load_user_agents():
    uas = []
    try:
        if os.path.exists(UA_FILE):
            with open(UA_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    ua = line.strip()
                    if ua:
                        uas.append(ua)
        elif getattr(config, 'RESOURCE_LOGGING', True):
            pass # print(f"⚠️ Không tìm thấy {UA_FILE}")
    except Exception as e:
        if getattr(config, 'RESOURCE_LOGGING', True):
            pass # print(f"⚠️ Lỗi đọc {UA_FILE}: {e}")

    # Mặc định an toàn cho www: nếu danh sách trống thì dùng Desktop UA chuẩn
    if not uas:
        uas = [DEFAULT_DESKTOP_UA]
    return uas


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


def build_chrome_options(user_data_dir=None, window_pos=None, user_agent=None, disable_image=None):
    chrome_options = Options()

    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--disable-logging")
    chrome_options.add_argument("--log-level=3")
    chrome_options.add_argument("--silent")
    chrome_options.add_argument("--disable-crash-reporter")
    chrome_options.add_argument("--disable-in-process-stack-traces")
    chrome_options.add_argument("--output=/dev/null")
    chrome_options.add_argument("--remote-allow-origins=*")
    chrome_options.add_argument("--disable-features=RendererCodeIntegrity,IsolateOrigins,site-per-process")
    chrome_options.add_argument("--disable-site-isolation-trials")
    chrome_options.add_argument("--disable-renderer-backgrounding")
    chrome_options.add_argument("--disable-backgrounding-occluded-windows")
    chrome_options.add_argument("--js-flags=--max-old-space-size=512")
    
    if user_data_dir:
        _clean_stale_lock_files(user_data_dir)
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

    # ===== USER AGENT =====
    if user_agent:
        chrome_options.add_argument(f"--user-agent={user_agent}")
    else:
        # MẶC ĐỊNH CHO WWW (Desktop UA)
        uas = load_user_agents()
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

    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)

    prefs = {
        "profile.managed_default_content_settings.images": images_val,
        "profile.default_content_setting_values.images": images_val,
        "profile.managed_default_content_settings.videos": 2
    }
    chrome_options.add_experimental_option("prefs", prefs)

    return chrome_options

def _enable_no_window_subprocess():
    """Đảm bảo mọi tiến trình con (webdriver_manager, selenium-manager, chromedriver) không mở cửa sổ CMD trên Windows."""
    if sys.platform != "win32":
        return
    if getattr(subprocess.Popen, "_fb_no_window_patched", False):
        return
    orig_init = subprocess.Popen.__init__
    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    create_new_console = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
    detached_process = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)

    def _patched_init(self, *args, **kwargs):
        if len(args) <= 13:
            flags = kwargs.get("creationflags", 0) or 0
            if not (flags & (create_new_console | detached_process | create_no_window)):
                kwargs["creationflags"] = flags | create_no_window
        return orig_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = _patched_init
    subprocess.Popen._fb_no_window_patched = True


_enable_no_window_subprocess()

_driver_path_lock = threading.Lock()
_resolved_driver_path = None
_driver_resolve_attempted = False


def _resolve_driver_with_selenium_manager():
    """Fallback dùng Selenium Manager (tương thích cả Selenium 4.15 và 4.20+) để chỉ chạy 1 lần dưới lock."""
    try:
        from selenium.webdriver.common.selenium_manager import SeleniumManager
        sm = SeleniumManager()
        if hasattr(sm, "binary_paths"):
            res = sm.binary_paths(["--browser", "chrome"])
            path = (res or {}).get("driver_path")
            if path and os.path.exists(path):
                return path
        elif hasattr(sm, "driver_location"):
            path = sm.driver_location(Options())
            if path and os.path.exists(path):
                return path
    except Exception:
        pass
    return None


def get_service():
    """Tự động tải và sử dụng ChromeDriver phù hợp với phiên bản Chrome trên máy. Có lock để tránh lỗi khi multi-thread."""
    global _resolved_driver_path, _driver_resolve_attempted

    _enable_no_window_subprocess()

    with _driver_path_lock:
        if not _driver_resolve_attempted:
            _driver_resolve_attempted = True
            try:
                path = ChromeDriverManager().install()
                # Fix lỗi webdriver_manager trả về file không phải .exe (như THIRD_PARTY_NOTICES.chromedriver)
                if path:
                    if not path.lower().endswith(".exe"):
                        dir_name = os.path.dirname(path) if os.path.isfile(path) else path
                        candidate = os.path.join(dir_name, "chromedriver.exe")
                        if os.path.exists(candidate):
                            path = candidate
                        else:
                            for root, _, files in os.walk(dir_name):
                                if "chromedriver.exe" in files:
                                    path = os.path.join(root, "chromedriver.exe")
                                    break
                    # Kiểm tra file tồn tại và dung lượng > 0
                    if os.path.exists(path) and path.lower().endswith(".exe") and os.path.getsize(path) > 0:
                        _resolved_driver_path = path
                    else:
                        _resolved_driver_path = None
            except Exception:
                _resolved_driver_path = None

            if not _resolved_driver_path:
                _resolved_driver_path = _resolve_driver_with_selenium_manager()

    if _resolved_driver_path and os.path.exists(_resolved_driver_path):
        svc = Service(executable_path=_resolved_driver_path)
    else:
        # Fallback sang Selenium Manager mặc định của Selenium 4.x (tự tải ChromeDriver/Chrome phù hợp)
        svc = Service()

    # Fix GetHandleVerifier crash: ChromeDriver không inherit pipe handles từ WPF
    try:
        svc.creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    except Exception:
        pass

    return svc

class _ProxyAuthHandler(socketserver.BaseRequestHandler):
    """Forward TCP/HTTP CONNECT qua proxy có user/pass mà không giải mã SSL."""

    @staticmethod
    def _recv_until_double_crlf(sock, max_bytes=65536):
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buf += chunk
            if len(buf) > max_bytes:
                break
        if b"\r\n\r\n" in buf:
            idx = buf.index(b"\r\n\r\n") + 4
            return buf[:idx], buf[idx:]
        return buf, b""

    @staticmethod
    def _relay(client_sock, upstream_sock):
        sockets = [client_sock, upstream_sock]
        while True:
            readable, _, _ = select.select(sockets, [], [], 60)
            if not readable:
                break
            for s in readable:
                data = s.recv(65536)
                if not data:
                    return
                target = upstream_sock if s is client_sock else client_sock
                target.sendall(data)

    def handle(self):
        client_sock = self.request
        upstream_sock = None
        try:
            client_sock.settimeout(20)
            head, rest = self._recv_until_double_crlf(client_sock)
            if not head:
                return

            lines = head.split(b"\r\n")
            request_line = lines[0]
            method = request_line.split(b" ", 1)[0].upper()
            is_connect = (method == b"CONNECT")

            filtered_headers = []
            for h in lines[1:]:
                if not h:
                    continue
                low = h.lower()
                if low.startswith(b"proxy-authorization:"):
                    continue
                if not is_connect and (low.startswith(b"proxy-connection:") or low.startswith(b"connection:")):
                    continue
                filtered_headers.append(h)

            filtered_headers.append(f"Proxy-Authorization: Basic {self.server.auth_b64}".encode("ascii"))
            if not is_connect:
                filtered_headers.append(b"Proxy-Connection: close")
                filtered_headers.append(b"Connection: close")

            out_head = b"\r\n".join([request_line] + filtered_headers) + b"\r\n\r\n"

            upstream_sock = socket.create_connection((self.server.upstream_host, self.server.upstream_port), timeout=20)
            upstream_sock.settimeout(20)
            upstream_sock.sendall(out_head)
            if rest:
                upstream_sock.sendall(rest)

            if is_connect:
                resp_head, resp_rest = self._recv_until_double_crlf(upstream_sock)
                if not resp_head:
                    return
                client_sock.sendall(resp_head)
                if resp_rest:
                    client_sock.sendall(resp_rest)
                status_parts = resp_head.split(b"\r\n", 1)[0].split()
                if len(status_parts) < 2 or status_parts[1] != b"200":
                    return

            client_sock.settimeout(None)
            upstream_sock.settimeout(None)
            self._relay(client_sock, upstream_sock)
        except Exception:
            pass
        finally:
            for s in (upstream_sock, client_sock):
                if s is not None:
                    try:
                        s.close()
                    except Exception:
                        pass


class _ProxyAuthTunnelServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, upstream_host, upstream_port, username, password):
        self.upstream_host = str(upstream_host).strip()
        self.upstream_port = int(upstream_port)
        token = f"{username}:{password}".encode("utf-8")
        self.auth_b64 = base64.b64encode(token).decode("ascii")
        super().__init__(("127.0.0.1", 0), _ProxyAuthHandler)
        self.port = self.server_address[1]
        self._thread = threading.Thread(target=self.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        try:
            self.shutdown()
        except Exception:
            pass
        try:
            self.server_close()
        except Exception:
            pass


def create_driver(user_data_dir=None, proxy_config=None, window_pos=None, user_agent=None, disable_image=None):
    """
    Tạo driver với proxy, window pos và user_agent cụ thể.
    proxy_config là dict: {"host":..., "port":..., "user":..., "pass":...}
    disable_image=True/False (nếu None sẽ tự phát hiện từ config/settings.json).
    """

    if proxy_config == "DIRECT" or not proxy_config:
        proxy_config = None

    proxy_tunnel = None
    try:
        service = get_service()
        options = build_chrome_options(user_data_dir, window_pos, user_agent, disable_image=disable_image)

        if proxy_config and proxy_config.get("host") and proxy_config.get("port"):
            host = str(proxy_config["host"]).strip()
            port = int(proxy_config["port"])
            user = str(proxy_config.get("user") or "").strip()
            pwd = str(proxy_config.get("pass") or "").strip()

            if user and pwd:
                proxy_tunnel = _ProxyAuthTunnelServer(host, port, user, pwd)
                options.add_argument(f"--proxy-server=http://127.0.0.1:{proxy_tunnel.port}")
            else:
                options.add_argument(f"--proxy-server=http://{host}:{port}")

        driver = webdriver.Chrome(
            service=service,
            options=options
        )

        if proxy_tunnel is not None:
            orig_quit = driver.quit
            def _quit_with_tunnel():
                try:
                    orig_quit()
                finally:
                    proxy_tunnel.stop()
            driver.quit = _quit_with_tunnel
            setattr(driver, "_proxy_tunnel", proxy_tunnel)

        driver.set_page_load_timeout(45)
        wait = WebDriverWait(driver, 20)
        return driver, wait, proxy_config

    except OSError as e:
        if proxy_tunnel is not None:
            proxy_tunnel.stop()
        if "193" in str(e):
            print("\n" + "!"*50)
            print("❌ LỖI [WinError 193]: %1 is not a valid Win32 application")
            print("👉 Nguyên nhân: Bản Chromedriver tự động tải về không khớp kiến trúc VPS (32/64 bit).")
            print("👉 Cách xử lý: Tải Chromedriver thủ công fit với bản Chrome trên VPS.")
            print("!"*50 + "\n")
        raise e
    except Exception as e:
        if proxy_tunnel is not None:
            proxy_tunnel.stop()
        try:
            print(f"[ERROR] Lỗi khởi tạo driver: {e}")
        except Exception:
            pass
        raise e
