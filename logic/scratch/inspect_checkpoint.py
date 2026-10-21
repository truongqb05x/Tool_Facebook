# -*- coding: utf-8 -*-
import sys
import os
try:
    if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import time
import json
import urllib.parse
from utils.driver_utils import create_driver
from utils.helpers import type_human_like

def inspect():
    uid = "100081142185359"
    password = r"TcHFo.30.12.rD@pdrL6LeTvFf"
    
    driver, wait, _ = create_driver(
        user_data_dir=r"d:\facebook\Tools\Tool_Facebook\profiles\100081142185359",
        is_mobile=True,
        window_pos=(0, 0, 500, 700)
    )
    
    driver.get("https://m.facebook.com/")
    time.sleep(3)
    
    # Tìm ô email/pass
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
            
    print("Đang đợi màn hình checkpoint xuất hiện...")
    time.sleep(6)
    
    # Ghi nhận các iframe
    print("--- DANH SÁCH IFRAMES TRANG CHA ---")
    iframes = driver.find_elements("tag name", "iframe")
    for i, f in enumerate(iframes):
        print(f"Iframe {i}: id={f.get_attribute('id')}, name={f.get_attribute('name')}, src={f.get_attribute('src')}")
        
    # Ghi nhận biến window và postMessage listeners
    inspect_js = """
    var res = {};
    res.keys = Object.keys(window).filter(k => k.toLowerCase().includes('ark') || k.toLowerCase().includes('cap') || k.toLowerCase().includes('fc') || k.toLowerCase().includes('blok'));
    res.forms = Array.from(document.querySelectorAll('form')).map(f => ({ action: f.action, inputs: Array.from(f.elements).map(e => e.name || e.id) }));
    res.inputs = Array.from(document.querySelectorAll('input, textarea')).map(e => ({ name: e.name, id: e.id, type: e.type, val: e.value }));
    return res;
    """
    try:
        data = driver.execute_script(inspect_js)
        print("INSPECT WINDOW CHA:", json.dumps(data, indent=2))
    except Exception as e:
        print("Lỗi inspect window cha:", e)
        
    # Kiểm tra bên trong iframe 0
    for idx, f in enumerate(iframes):
        try:
            driver.switch_to.frame(f)
            print(f"--- BÊN TRONG IFRAME {idx} ---")
            sub_iframes = driver.find_elements("tag name", "iframe")
            for si, sf in enumerate(sub_iframes):
                print(f"  Sub-iframe {si}: id={sf.get_attribute('id')}, src={sf.get_attribute('src')}")
            sub_data = driver.execute_script(inspect_js)
            print(f"  DATA IFRAME {idx}:", json.dumps(sub_data, indent=2))
            driver.switch_to.default_content()
        except Exception as e:
            print(f"Lỗi frame {idx}:", e)
            driver.switch_to.default_content()
            
    driver.quit()

if __name__ == "__main__":
    inspect()
