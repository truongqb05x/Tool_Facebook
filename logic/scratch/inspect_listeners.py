# -*- coding: utf-8 -*-
import sys
import os
try:
    if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import time
import json
from utils.driver_utils import create_driver

def inspect_listeners():
    uid = "100081142185359"
    password = r"TcHFo.30.12.rD@pdrL6LeTvFf"
    
    driver, _, _ = create_driver(
        user_data_dir=r"d:\facebook\Tools\Tool_Facebook\profiles\100081142185359",
        is_mobile=True,
        window_pos=(0, 0, 500, 700)
    )
    
    driver.get("https://m.facebook.com/")
    time.sleep(3)
    
    email_el = driver.find_elements("id", "m_login_email") or driver.find_elements("name", "email")
    pass_el = driver.find_elements("id", "m_login_password") or driver.find_elements("name", "pass")
    
    if email_el:
        email_el[0].send_keys(uid)
    if pass_el:
        pass_el[0].send_keys(password)
        time.sleep(1)
        btn = driver.find_elements("xpath", "//*[@role='button'][@aria-label='Log in' or @aria-label='Đăng nhập' or contains(., 'Log in') or contains(., 'Đăng nhập')]")
        if btn:
            btn[0].click()
            
    time.sleep(6)
    
    # Hook postMessage trên window cha và tất cả iframes để log mọi message
    hook_js = """
    window.__captured_messages = [];
    window.addEventListener('message', function(e) {
        try {
            window.__captured_messages.push({
                origin: e.origin,
                data: typeof e.data === 'object' ? JSON.stringify(e.data) : String(e.data)
            });
        } catch(err) {}
    });
    return 'hooked';
    """
    driver.execute_script(hook_js)
    
    # Tìm iframe arkose-captcha
    arkose_frame = driver.find_element("id", "arkose-captcha")
    driver.switch_to.frame(arkose_frame)
    driver.execute_script(hook_js)
    
    # Lấy toàn bộ HTML của iframe arkose-captcha
    arkose_html = driver.page_source
    print("=== HTML BÊN TRONG IFRAME ARKOSE-CAPTCHA (1500 ký tự đầu) ===")
    print(arkose_html[:1500])
    
    # Kiểm tra các hàm JS trong iframe arkose
    js_vars = driver.execute_script("""
    var res = {};
    for (var k in window) {
        if (k.toLowerCase().includes('ark') || k.toLowerCase().includes('enforce') || k.toLowerCase().includes('solve') || k.toLowerCase().includes('call') || k.toLowerCase().includes('token')) {
            try { res[k] = typeof window[k]; } catch(e) {}
        }
    }
    return res;
    """)
    print("=== CÁC BIẾN/HÀM TRONG IFRAME ARKOSE-CAPTCHA ===")
    print(json.dumps(js_vars, indent=2))
    
    driver.quit()

if __name__ == "__main__":
    inspect_listeners()
