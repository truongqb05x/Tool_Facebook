# -*- coding: utf-8 -*-
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains

def select_new_posts_sorting(driver, flow_type="0"):
    """
    Quy trình chuẩn chọn sắp xếp 'Bài viết mới':
    1. Nhấn nút 'SẮP XẾP'
    2. Đợi đúng 7 giây ở giữa 2 bước
    3. Nhấn tùy chọn 'Bài viết mới' (Hiển thị bài viết gần đây đầu tiên)
    """
    print(f"[Thread-{flow_type}]  Đang tìm nút 'SẮP XẾP'...")
    try:
        time.sleep(2)

        # Tìm nút 'SẮP XẾP'
        sort_btn = None
        for _ in range(5):
            sort_btn = driver.execute_script("""
                var candidates = document.querySelectorAll('[data-focusable="true"], [role="button"], div, span');
                for (var i = 0; i < candidates.length; i++) {
                    var el = candidates[i];
                    var t = (el.innerText || '').trim();
                    if (t === 'SẮP XẾP' || t === 'SORT' || t === 'Sắp xếp') {
                        var target = el.closest('[data-focusable="true"]') || el.closest('[role="button"]') || el;
                        target.scrollIntoView({block: 'center', inline: 'center', behavior: 'smooth'});
                        return target;
                    }
                }
                return null;
            """)
            if sort_btn:
                break
            driver.execute_script("window.scrollBy({top: 150, behavior: 'smooth'});")
            time.sleep(1)

        if not sort_btn:
            sort_btns = driver.find_elements(
                By.XPATH,
                "//*[@data-focusable='true'][.//*[text()='SẮP XẾP' or text()='Sắp xếp' or text()='SORT' or text()='Sort']] | "
                "//*[text()='SẮP XẾP' or text()='Sắp xếp' or text()='SORT' or text()='Sort']"
            )
            if sort_btns:
                sort_btn = sort_btns[0]

        if not sort_btn:
            print(f"[Thread-{flow_type}]  Không tìm thấy nút 'SẮP XẾP', tiếp tục lướt bài...")
            return False

        # Cuộn nút SẮP XẾP vào chính giữa màn hình
        driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center', behavior: 'smooth'});", sort_btn)
        time.sleep(1.0)

        js_single_click = """
            var el = arguments[0];
            if (!el) return;
            var rect = el.getBoundingClientRect();
            var cx = Math.round(rect.left + rect.width / 2);
            var cy = Math.round(rect.top + rect.height / 2);
            var opts = {bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy};
            ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'].forEach(function(evtName) {
                try { el.dispatchEvent(new MouseEvent(evtName, opts)); } catch(e) {}
            });
            if (typeof el.click === 'function') {
                try { el.click(); } catch(e) {}
            }
        """

        # BƯỚC 1: NHẤN NÚT SẮP XẾP
        driver.execute_script(js_single_click, sort_btn)
        print(f"[Thread-{flow_type}] Đã nhấn nút 'SẮP XẾP', chờ 7s trước khi chọn 'Bài viết mới'...")
        time.sleep(7)

        # Đóng mọi tab phụ nếu vô tình bị mở ra
        if len(driver.window_handles) > 1:
            main_h = driver.window_handles[0]
            for h in driver.window_handles[1:]:
                try:
                    driver.switch_to.window(h)
                    driver.close()
                except Exception:
                    pass
            driver.switch_to.window(main_h)

        target_opt = None
        for _ in range(15):
            new_post_options = driver.find_elements(
                By.XPATH,
                "//*[@role='button'][.//*[contains(text(), 'Hiển thị bài viết gần đây đầu tiên')]] | "
                "//*[@data-focusable='true'][.//*[contains(text(), 'Hiển thị bài viết gần đây đầu tiên')]] | "
                "//*[@data-action-id='32757']"
            )
            for opt in new_post_options:
                if opt.is_displayed():
                    target_opt = opt
                    break

            if target_opt:
                break

            target_opt = driver.execute_script("""
                var all = document.querySelectorAll('*');
                for (var i = 0; i < all.length; i++) {
                    var el = all[i];
                    var txt = (el.innerText || '').trim();
                    if (txt === 'Hiển thị bài viết gần đây đầu tiên' || txt.includes('Hiển thị bài viết gần đây đầu tiên')) {
                        return el.closest('[role="button"]') || el.closest('[data-focusable="true"]') || el;
                    }
                }
                return null;
            """)
            if target_opt:
                break

            time.sleep(1)

        if target_opt:
            print(f"[Thread-{flow_type}]  Đã tìm thấy đúng nút tùy chọn 'Bài viết mới' trong menu!")
            driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center'});", target_opt)
            time.sleep(0.8)

            driver.execute_script(js_single_click, target_opt)
            try:
                ActionChains(driver).move_to_element(target_opt).pause(0.2).click().perform()
            except Exception:
                pass
            print(f"[Thread-{flow_type}]  BƯỚC 2 HOÀN TẤT: ĐÃ NHẤN 'BÀI VIẾT MỚI' THÀNH CÔNG!")
            time.sleep(3)

            if len(driver.window_handles) > 1:
                main_h = driver.window_handles[0]
                for h in driver.window_handles[1:]:
                    try:
                        driver.switch_to.window(h)
                        driver.close()
                    except Exception:
                        pass
                driver.switch_to.window(main_h)

            return True
        else:
            print(f"[Thread-{flow_type}]  Không tìm thấy tùy chọn 'Bài viết mới' trong menu, tiếp tục quét bài.")
            return False

    except Exception as e:
        print(f"[Thread-{flow_type}]  Lỗi khi chọn sắp xếp: {e}")
        return False
