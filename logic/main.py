# -*- coding: utf-8 -*-
"""
Main Script: FB Spam Comment Group with Multi-threading & Persistent Proxies
"""
import sys
import os

# ===== ĐẢM BẢO SYS.PATH ĐÚNG DÙ CHẠY TỪ BẤT KỲ THƯ MỤC NÀO =====
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

# Đảm bảo in tiếng Việt không lỗi trên Windows
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# ===== FIX GETHANDLEVERIFIER CRASH =====
# Khi WPF spawn Python với RedirectStandardOutput/Error=true, Chrome kế thừa các
# pipe handle của WPF. Chrome's GetHandleVerifier phát hiện handle không hợp lệ → crash.
# Giải pháp: đánh dấu các handle stdio là NON-INHERITABLE trước khi Chrome được spawn.
try:
    import os as _os
    for _fd in [0, 1, 2]:  # stdin, stdout, stderr
        try:
            _os.set_inheritable(_fd, False)
        except Exception:
            pass
except Exception:
    pass

print(f"[MAIN] Python: {sys.version}")
print(f"[MAIN] Script dir: {_SCRIPT_DIR}")
print(f"[MAIN] Working dir: {os.getcwd()}")
print(f"[MAIN] Args: {sys.argv}")

try:
    import time
    import shutil
    import random
    import json
    import base64
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from selenium.webdriver.common.by import By

    KIOT_PROXY_LOCK = threading.Lock()
    KIOT_PROXY_CACHE = {}

    from utils.file_utils import read_file
    from config import config
    from utils.locks import FILE_LOCK
    from core.modes import *

    print("[MAIN] ✅ Import thành công, đang chạy run_cli()...")

    if __name__ == '__main__':
        run_cli()

except Exception as _main_ex:
    import traceback
    print(f"\n[MAIN] ❌ LỖI NGHIÊM TRỌNG: {_main_ex}")
    traceback.print_exc()
    input("\n[MAIN] Nhấn Enter để đóng cửa sổ này...")
    sys.exit(1)
