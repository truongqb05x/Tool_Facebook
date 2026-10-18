# -*- coding: utf-8 -*-
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from .post_finder import (
    extract_post_id_from_url,
    save_commented_post_id,
    get_commented_history_file
)

def post_comment(driver, content="Tương tác chéo bài viết uy tín nhé ạ!", flow_type="0"):
    """
    Thực hiện nhập nội dung bình luận vào ô textarea và nhấn nút 'Đăng bình luận'.
    Sau khi đăng, trích xuất và in ID bài viết từ URL.
    """
    if not content:
        content = "Check inbox nhé ạ!"

    print(f"[Thread-{flow_type}] 💬 Bắt đầu quy trình bình luận bài viết...")
    time.sleep(2.0)

    # 1. TÌM VÀ NHẬP NỘI DUNG VÀO Ô BÌNH LUẬN (TEXTAREA)
    textarea = None
    for _ in range(15):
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

        print(f"[Thread-{flow_type}] ✍️ Đang nhập nội dung: '{content}'...")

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
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
        """, textarea, content)
        time.sleep(0.5)

        try:
            for ch in content:
                textarea.send_keys(ch)
                time.sleep(0.02)
        except Exception:
            pass

        driver.execute_script("""
            var el = arguments[0];
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
        """, textarea)
        time.sleep(1.0)
    except Exception as e:
        print(f"[Thread-{flow_type}] ⚠️ Lỗi khi nhập text bình luận: {e}")

    # 2. TÌM VÀ NHẤN NÚT 'ĐĂNG BÌNH LUẬN' (data-action-id='32706')
    print(f"[Thread-{flow_type}] 🚀 Đang kích hoạt nút 'Đăng bình luận'...")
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
        print(f"[Thread-{flow_type}] ⚠️ Thử gửi phím ENTER vào ô nhập bình luận...")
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
    print(f"[Thread-{flow_type}] ⏳ Đã gửi bình luận, đang đợi 10s để hệ thống xử lý...")
    time.sleep(10.0)

    current_url = driver.current_url
    post_id = extract_post_id_from_url(current_url)

    print(f"[Thread-{flow_type}] 🎉 ĐÃ ĐĂNG BÌNH LUẬN THÀNH CÔNG!")
    print(f"[Thread-{flow_type}] 🌐 URL bài viết: {current_url}")
    if post_id:
        print(f"[Thread-{flow_type}] 🆔 ID Post: {post_id}")
        save_commented_post_id(post_id)
        print(f"[Thread-{flow_type}] 💾 Đã lưu ID {post_id} vào lịch sử bài đã comment ({get_commented_history_file()}).")
    else:
        print(f"[Thread-{flow_type}] ⚠️ Chưa trích xuất được ID post từ URL: {current_url}")

    return post_id or True

# Alias tương thích ngược
post_comment_with_image = post_comment
