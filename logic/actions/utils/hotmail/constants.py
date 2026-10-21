import os
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
LOGIC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "../../.."))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "../../../.."))

for p in (LOGIC_DIR, PROJECT_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from config import config

HOTMAIL_LOGIN_URL = "https://outlook.office.com/mail/?ui=es-ES&rs=MX"
OPTIONS_TIME_LANG_URL = "https://outlook.live.com/mail/options/general/timeAndLanguage?ui=es-ES&rs=MX"

# Cấu hình cửa sổ trình duyệt
WIN_WIDTH = 500
WIN_HEIGHT = 700

def get_window_pos(index):
    """Tính toán tọa độ cửa sổ theo index để xếp các profile cạnh nhau"""
    return (index * WIN_WIDTH, 0, WIN_WIDTH, WIN_HEIGHT)

def get_profile_path(account_id):
    """Lấy đường dẫn thư mục lưu trữ profile cho tài khoản"""
    profile_dir = getattr(config, "PROFILE_DIR", "profiles")
    if not os.path.isabs(profile_dir):
        profile_dir = os.path.join(os.getcwd(), profile_dir)
    # Lọc ký tự an toàn cho tên thư mục profile
    safe_name = "".join(c if c.isalnum() or c in ('-', '_') else '_' for c in str(account_id))
    return os.path.join(profile_dir, f"hotmail_{safe_name}")
