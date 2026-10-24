import random
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from utils.helpers import type_human_like
from .post_finder import (
    extract_post_id_from_url,
    save_commented_post_id,
    get_commented_history_file
)

def post_comment(driver, content="Tương tác chéo bài viết uy tín nhé ạ!", flow_type="0", uid="", group_id=""):
    """
    Thực hiện nhập nội dung bình luận vào ô textarea và nhấn nút 'Đăng bình luận'.
    Nếu phát hiện nút 'Tham gia nhóm' (Join group), tự động click tham gia như join_group.py rồi tiếp tục.
    Sau khi đăng, trích xuất và in ID bài viết từ URL.
    """
    if not content:
        content = "Check inbox nhé ạ!"

    time.sleep(1.5)

    # 0. NẾU PHÁT HIỆN NÚT THAM GIA NHÓM THÌ BẤM THAM GIA NHƯ LOGIC JOIN_GROUP
    try:
        from actions.m_facebook.join_group import check_and_join_if_needed_m
        if check_and_join_if_needed_m(driver, uid=uid, flow_type=flow_type, group_id=group_id):
            time.sleep(2.0)
    except Exception:
        pass

    # 1. TÌM VÀ NHẬP NỘI DUNG VÀO Ô BÌNH LUẬN (TEXTAREA)
    textarea = None
    for attempt in range(15):
        if attempt == 3:
            try:
                from actions.m_facebook.join_group import check_and_join_if_needed_m
                if check_and_join_if_needed_m(driver, uid=uid, flow_type=flow_type, group_id=group_id):
                    time.sleep(2.0)
            except Exception:
                pass

        boxes = driver.find_elements(
            By.XPATH,
            "//textarea[@placeholder='Viết bình luận công khai…'] | "
            "//div[@data-name='comment']//textarea | "
            "//textarea[contains(@class, 'native-input')] | "
            "//textarea"
        )
        for b in boxes:
            try:
                if b.is_displayed():
                    textarea = b
                    break
            except Exception:
                pass
        if textarea:
            break
        time.sleep(1)

    if not textarea:
        print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy ô nhập bình luận (textarea)!")
        return False

    try:
        driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center', behavior: 'smooth'});", textarea)
        time.sleep(0.5)
        try:
            textarea.click()
        except Exception:
            driver.execute_script("arguments[0].focus(); arguments[0].click();", textarea)
        time.sleep(0.5)
        typed_ok = False
        try:
            try:
                textarea.send_keys(Keys.CONTROL, "a")
                textarea.send_keys(Keys.BACKSPACE)
            except Exception:
                pass
            time.sleep(0.2)

            type_human_like(driver, content, element=textarea)
            typed_ok = True
        except Exception:
            pass

        # Fallback nếu send_keys lỗi: gán value trực tiếp 1 lần
        if not typed_ok:
            driver.execute_script("""
                var el = arguments[0];
                var text = arguments[1];
                el.focus();
                try {
                    var nativeInputValueSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value").set;
                    nativeInputValueSetter.call(el, text);
                } catch(e) {
                    el.value = text;
                }
            """, textarea, content)

        # Kích hoạt sự kiện input/change cho React của Facebook nhận diện để enable nút Đăng
        driver.execute_script("""
            var el = arguments[0];
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
        """, textarea)
        time.sleep(1.0)
    except Exception as e:
        print(f"[Thread-{flow_type}] ⚠️ Lỗi khi nhập text bình luận: {e}")

    # 2. TÌM VÀ NHẤN NÚT 'ĐĂNG BÌNH LUẬN' (data-action-id='32706')
    clicked_send = False

    js_click_send_btn = """
        var btn = document.querySelector('[data-action-id="32706"]') || 
                  document.querySelector('[aria-label="Đăng bình luận"]') ||
                  document.querySelector('[role="button"][aria-label*="Đăng"]') ||
                  document.querySelector('[data-comp-id="24"] [role="button"]') ||
                  document.querySelector('[data-comp-id="27"] [role="button"]');
        if (btn) {
            var p = btn;
            while (p && p !== document.body) {
                if (p.classList && p.classList.contains('visibility-hidden')) {
                    p.classList.remove('visibility-hidden');
                }
                if (p.style) {
                    p.style.display = 'block';
                    p.style.visibility = 'visible';
                }
                p = p.parentElement;
            }
            var rect = btn.getBoundingClientRect();
            var cx = Math.round(rect.left + rect.width / 2);
            var cy = Math.round(rect.top + rect.height / 2);
            var opts = {bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy};
            ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'].forEach(function(evt) {
                try { btn.dispatchEvent(new MouseEvent(evt, opts)); } catch(e) {}
            });
            if (typeof btn.click === 'function') {
                try { btn.click(); } catch(e) {}
            }
            return true;
        }
        return false;
    """

    for _ in range(6):
        try:
            res = driver.execute_script(js_click_send_btn)
            if res:
                clicked_send = True
                print(f"[Thread-{flow_type}] 👉 Đã nhấn nút 'Đăng bình luận' thành công!")
                break
        except Exception:
            pass
        time.sleep(1.0)

    if not clicked_send:
        try:
            textarea.send_keys(Keys.ENTER)
            clicked_send = True
        except Exception:
            try:
                ActionChains(driver).send_keys(Keys.ENTER).perform()
                clicked_send = True
            except Exception:
                pass

    # 3. ĐỢI ĐÚNG 10 GIÂY SAU KHI NHẤN BÌNH LUẬN RỒI MỚI BÁO HOÀN THÀNH
    time.sleep(10.0)

    current_url = driver.current_url
    post_id = extract_post_id_from_url(current_url)

    if post_id:
        save_commented_post_id(post_id)

    return post_id or True

# Alias tương thích ngược
post_comment_with_image = post_comment
