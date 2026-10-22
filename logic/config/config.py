# config.py

COOKIE_FILE = "resources/account.txt"
LOAD_IMAGES = True  # Đổi thành True nếu muốn xem hình ảnh để kiểm tra giao diện

# --- PROFILE CONFIG ---
# Thư mục chứa profile của Chrome. 
# Có thể đổi thành đường dẫn tuyệt đối (ví dụ r"D:\shared_profiles") để dùng chung giữa nhiều bản copy của tool.
# Mặc định là thư mục "profiles" nằm ngay bên trong thư mục chạy tool.
PROFILE_DIR = "profiles"



# --- DRIVER & RESOURCE CONFIG ---
# Để None để tự động nhận diện:
# 1. Mặc định ưu tiên Google Chrome hệ thống (tương thích tuyệt đối với profile hiện có trên máy).
# 2. Nếu máy chưa cài Chrome (VPS mới), tự động dùng Chrome v141 portable trong resources/chrome_141.
CHROME_BINARY_PATH = None
CHROMEDRIVER_PATH  = None

# Ẩn các cảnh báo về thiếu file proxy/useragent nếu đặt là False
RESOURCE_LOGGING = False


# Cấu hình Avatar
AVATAR_FOLDER = "C:\\Users\\Administrator\\Downloads\\Avatar"
AVATAR_STT_FILE = "resources/stt.txt"

# Cấu hình File Paths
KIOT_FILE = "resources/kiot.txt"
PAGES_FILE = "resources/id_pages.txt"
TTC_COMMENTED_FILE = "resources/ttc_commented.txt"
GROUP_FILE = "resources/group.txt"
TARGET_GROUPS_FILE = "resources/target_groups.txt"
CONFIG_JSON_FILE = "resources/config.json"
KEYWORD_FILE = "resources/keyword.txt"
GROUP_JOIN_FILE = "resources/id_groups_join.txt"

# Cấu hình đăng bài (post)
TARGET_UIDS = ["100044408347036", "100044255598168", "100012078365894"]
FALLBACK_TOKEN = "EAAAAUaZA8jlABQ7IWv8yBHIu1AnOHE8Wt4XqrACtZAKm0EERw8rcXoVIs2VQ2obfE98kpawmClywgMJzjEyJIYslODXFvAmr5v0ELBKs8Q6vMMX8dVgxpARgOPhPKzHkkKZAeGYpE2y8gNyStB1vWbwh2chje8H3CnNIAk8IXszu4LOEPZA4lMZAFvU1TEZBbz2PcX00EZCzwZDZD"