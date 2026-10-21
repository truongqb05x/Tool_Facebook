import os
import sys
import zipfile
import urllib.request

try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

CHROME_URL = "https://storage.googleapis.com/chrome-for-testing-public/141.0.7390.122/win64/chrome-win64.zip"
DRIVER_URL = "https://storage.googleapis.com/chrome-for-testing-public/141.0.7390.122/win64/chromedriver-win64.zip"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEST_DIR = os.path.join(SCRIPT_DIR, "resources", "chrome_141")

def download_file(url, target_path):
    print(f"📥 Đang tải từ: {url}")
    print(f"   Lưu vào: {target_path}")
    
    def reporthook(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            percent = downloaded * 100 / total_size
            mb_downloaded = downloaded / (1024 * 1024)
            mb_total = total_size / (1024 * 1024)
            print(f"\r   Tiến độ: {percent:.1f}% ({mb_downloaded:.1f}/{mb_total:.1f} MB)", end="")
        else:
            mb_downloaded = downloaded / (1024 * 1024)
            print(f"\r   Đã tải: {mb_downloaded:.1f} MB", end="")
            
    urllib.request.urlretrieve(url, target_path, reporthook)
    print("\n   ✅ Hoàn thành tải file!")

def extract_zip(zip_path, extract_to):
    print(f"📦 Đang giải nén: {zip_path} -> {extract_to}")
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)
    print("   ✅ Giải nén thành công!")

def main():
    os.makedirs(DEST_DIR, exist_ok=True)
    
    chrome_zip = os.path.join(DEST_DIR, "chrome-win64.zip")
    driver_zip = os.path.join(DEST_DIR, "chromedriver-win64.zip")
    
    chrome_exe = os.path.join(DEST_DIR, "chrome-win64", "chrome.exe")
    driver_exe = os.path.join(DEST_DIR, "chromedriver-win64", "chromedriver.exe")
    
    # 1. Tải và giải nén Chrome v141
    if not os.path.exists(chrome_exe):
        if not os.path.exists(chrome_zip):
            download_file(CHROME_URL, chrome_zip)
        extract_zip(chrome_zip, DEST_DIR)
        if os.path.exists(chrome_zip):
            try:
                os.remove(chrome_zip)
            except Exception:
                pass
    else:
        print(f"✅ Chrome 141 đã tồn tại tại: {chrome_exe}")

    # 2. Tải và giải nén ChromeDriver v141
    if not os.path.exists(driver_exe):
        if not os.path.exists(driver_zip):
            download_file(DRIVER_URL, driver_zip)
        extract_zip(driver_zip, DEST_DIR)
        if os.path.exists(driver_zip):
            try:
                os.remove(driver_zip)
            except Exception:
                pass
    else:
        print(f"✅ ChromeDriver 141 đã tồn tại tại: {driver_exe}")

    print("\n" + "="*60)
    print("🎉 ĐÃ HOÀN TẤT THIẾT LẬP CHROME 141 PORTABLE")
    print(f"📍 Chrome Binary: {chrome_exe}")
    print(f"📍 ChromeDriver  : {driver_exe}")
    print("="*60)

if __name__ == "__main__":
    main()
