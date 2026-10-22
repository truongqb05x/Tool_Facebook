import time
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains


def click_bloks_button(driver, element, name="Nút"):
    """
    Thử tất cả các phương pháp bấm đối với phần tử giao diện Facebook Bloks UI (m.facebook.com):
    1. CDP Native Mouse Events (Chrome DevTools Protocol - mô phỏng chuột phần cứng, isTrusted = True).
    2. CDP Native Touch Events (TouchStart, TouchEnd tại tọa độ tâm).
    3. Selenium ActionChains (move_to_element -> click_and_hold -> release).
    4. Phím Accessibility Enter & Space (hỗ trợ role='button' tabindex='0').
    5. JavaScript PointerEvent + MouseEvent + TouchEvent kích hoạt đầy đủ lifecycle trên cả:
       - Phần tử chỉ định (element)
       - Phần tử cha có 'cursor: pointer' / 'pointer-events: auto'
       - Phần tử con text/span
    6. Native .click() & driver.execute_script("arguments[0].click();").
    """
    if not element:
        return False

    success = False

    # 0. Cuộn phần tử vào chính giữa viewport
    try:
        driver.execute_script("arguments[0].scrollIntoView({behavior: 'instant', block: 'center', inline: 'center'});", element)
        time.sleep(0.1)
    except Exception:
        pass

    # Lấy tọa độ và kích thước
    rect = None
    try:
        rect = driver.execute_script("""
            var r = arguments[0].getBoundingClientRect();
            return {
                x: Math.round(r.left + r.width / 2),
                y: Math.round(r.top + r.height / 2),
                w: Math.round(r.width),
                h: Math.round(r.height)
            };
        """, element)
    except Exception:
        pass

    # 1. CDP Native Mouse Click (isTrusted = True, cấp phần cứng trình duyệt)
    if rect and rect.get('w', 0) > 0 and rect.get('h', 0) > 0:
        cx, cy = rect['x'], rect['y']
        try:
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": cx, "y": cy})
            time.sleep(0.03)
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {
                "type": "mousePressed", "x": cx, "y": cy, "button": "left", "clickCount": 1
            })
            time.sleep(0.06)
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {
                "type": "mouseReleased", "x": cx, "y": cy, "button": "left", "clickCount": 1
            })
            success = True
        except Exception:
            pass

        # 2. CDP Native Touch Click (cho giao diện mobile m.facebook.com)
        try:
            driver.execute_cdp_cmd("Input.dispatchTouchEvent", {
                "type": "touchStart",
                "touchPoints": [{"x": cx, "y": cy}]
            })
            time.sleep(0.05)
            driver.execute_cdp_cmd("Input.dispatchTouchEvent", {
                "type": "touchEnd",
                "touchPoints": []
            })
            success = True
        except Exception:
            pass

    # 3. Selenium ActionChains
    try:
        actions = ActionChains(driver)
        actions.move_to_element(element).pause(0.05).click().perform()
        success = True
    except Exception:
        pass

    # 4. Phím Accessibility ENTER và SPACE (Bloks role="button" tabindex="0")
    try:
        driver.execute_script("arguments[0].focus();", element)
        element.send_keys(Keys.ENTER)
        success = True
    except Exception:
        try:
            element.send_keys(Keys.SPACE)
            success = True
        except Exception:
            pass

    # 5. JavaScript Toàn diện: Kích hoạt chuỗi sự kiện Pointer/Mouse/Touch trên element, cha cursor:pointer, và con span
    try:
        js_trigger = """
        var el = arguments[0];
        if (!el) return false;

        var targets = [el];
        try {
            var parent = el.closest ? el.closest('[style*="cursor: pointer"], [style*="cursor:pointer"], [data-bloks-visibility-state]') : null;
            if (parent && targets.indexOf(parent) === -1) targets.push(parent);
            var span = el.querySelector ? el.querySelector('span') : null;
            if (span && targets.indexOf(span) === -1) targets.push(span);
        } catch(e) {}

        var r = el.getBoundingClientRect();
        var cx = r.left + r.width / 2;
        var cy = r.top + r.height / 2;

        targets.forEach(function(target) {
            try {
                // Pointer events
                if (window.PointerEvent) {
                    target.dispatchEvent(new PointerEvent('pointerdown', {
                        bubbles: true, cancelable: true, composed: true, view: window,
                        clientX: cx, clientY: cy, button: 0, buttons: 1, isPrimary: true
                    }));
                    target.dispatchEvent(new PointerEvent('pointerup', {
                        bubbles: true, cancelable: true, composed: true, view: window,
                        clientX: cx, clientY: cy, button: 0, buttons: 0, isPrimary: true
                    }));
                }
                // Mouse events
                ['mousedown', 'mouseup', 'click'].forEach(function(type) {
                    target.dispatchEvent(new MouseEvent(type, {
                        bubbles: true, cancelable: true, composed: true, view: window,
                        clientX: cx, clientY: cy, button: 0, buttons: (type === 'mousedown' ? 1 : 0)
                    }));
                });
                // Touch events
                if (window.TouchEvent && window.Touch) {
                    var t = new Touch({ identifier: Date.now(), target: target, clientX: cx, clientY: cy });
                    target.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, cancelable: true, touches: [t] }));
                    target.dispatchEvent(new TouchEvent('touchend', { bubbles: true, cancelable: true, touches: [] }));
                }
                // Native click
                target.click();
            } catch(err) {}
        });
        return true;
        """
        driver.execute_script(js_trigger, element)
        success = True
    except Exception:
        pass

    # 6. Fallback native element.click()
    try:
        element.click()
        success = True
    except Exception:
        pass

    return success


def click_dismiss_button_reliably(driver, btn, uid="", flow_type="0", logger=None):
    """
    Nhấn nút Dismiss của Facebook Form Checkpoint bằng tất cả các phương pháp đảm bảo 100% ăn lệnh:
    1. Cuộn vào giữa viewport
    2. CDP Native Hardware Touch Input (touchStart / touchEnd tại tọa độ tâm)
    3. CDP Native Hardware Mouse Input (mouseMoved, mousePressed, mouseReleased)
    4. JavaScript PointerEvent + MouseEvent + TouchEvent kích hoạt đầy đủ lifecycle trên cả button và span con (class _55sr)
    5. Form Submit chuẩn HTML5 (form.requestSubmit(btn) / form.submit())
    6. Native ActionChains & Native Selenium btn.click()
    """
    if not btn:
        if logger:
            logger(f"❌ [click_dismiss] Button truyền vào là None!", uid, flow_type)
        return False

    def _log(msg):
        if logger:
            logger(msg, uid, flow_type)

    clicked = False

    # Lấy thông tin cơ bản của nút để debug
    try:
        tag = btn.tag_name
        text = btn.text.strip()
        val = btn.get_attribute("value") or ""
        cls = btn.get_attribute("class") or ""
        outer = (btn.get_attribute("outerHTML") or "")[:250].replace("\n", " ")
        _log(f"🔘 [click_dismiss] Chuẩn bị click: <{tag}> text='{text}', val='{val}', class='{cls}' | HTML: {outer}")
    except Exception as e:
        _log(f"⚠️ [click_dismiss] Không lấy được info button: {e}")

    # 1. Cuộn phần tử vào viewport
    try:
        driver.execute_script("arguments[0].scrollIntoView({behavior: 'instant', block: 'center', inline: 'center'});", btn)
        time.sleep(0.15)
        _log(f"   ├─ [1/6] Đã cuộn phần tử vào giữa viewport")
    except Exception as e:
        _log(f"   ├─ [1/6] Lỗi cuộn: {e}")

    # Lấy tọa độ tâm
    rect = None
    try:
        rect = driver.execute_script("""
            var r = arguments[0].getBoundingClientRect();
            return {
                x: Math.round(r.left + r.width / 2),
                y: Math.round(r.top + r.height / 2),
                w: Math.round(r.width),
                h: Math.round(r.height)
            };
        """, btn)
        _log(f"   ├─ [2/6] Tọa độ tâm: x={rect.get('x')}, y={rect.get('y')}, w={rect.get('w')}, h={rect.get('h')}")
    except Exception as e:
        _log(f"   ├─ [2/6] Lỗi lấy tọa độ: {e}")

    # 2. CDP Hardware Touch & Mouse (mô phỏng chạm thật trên màn hình cảm ứng)
    if rect and rect.get('w', 0) > 0 and rect.get('h', 0) > 0:
        cx, cy = rect['x'], rect['y']
        try:
            driver.execute_cdp_cmd("Input.dispatchTouchEvent", {
                "type": "touchStart",
                "touchPoints": [{"x": cx, "y": cy}]
            })
            time.sleep(0.05)
            driver.execute_cdp_cmd("Input.dispatchTouchEvent", {
                "type": "touchEnd",
                "touchPoints": []
            })
            _log(f"   ├─ [3/6] Đã gửi CDP Touch Event (touchStart/touchEnd) tại ({cx}, {cy})")
            clicked = True
        except Exception as e:
            _log(f"   ├─ [3/6] Lỗi CDP Touch: {e}")

        try:
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": cx, "y": cy})
            time.sleep(0.02)
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {"type": "mousePressed", "x": cx, "y": cy, "button": "left", "clickCount": 1})
            time.sleep(0.05)
            driver.execute_cdp_cmd("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": cx, "y": cy, "button": "left", "clickCount": 1})
            _log(f"   ├─ [3/6] Đã gửi CDP Mouse Click tại ({cx}, {cy})")
            clicked = True
        except Exception as e:
            _log(f"   ├─ [3/6] Lỗi CDP Mouse: {e}")

    # 3. JavaScript Click trực tiếp vào button VÀ span con bên trong
    try:
        driver.execute_script("""
            var btn = arguments[0];
            if (!btn) return;
            var span = btn.querySelector('span') || btn;
            
            var rect = btn.getBoundingClientRect();
            var cx = rect.left + rect.width / 2;
            var cy = rect.top + rect.height / 2;

            if (window.TouchEvent && window.Touch) {
                try {
                    var touch = new Touch({ identifier: Date.now(), target: span, clientX: cx, clientY: cy });
                    span.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, cancelable: true, touches: [touch] }));
                    span.dispatchEvent(new TouchEvent('touchend', { bubbles: true, cancelable: true, touches: [] }));
                } catch(e) {}
            }
            
            ['mousedown', 'mouseup', 'click'].forEach(function(evt) {
                span.dispatchEvent(new MouseEvent(evt, {bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy}));
                btn.dispatchEvent(new MouseEvent(evt, {bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy}));
            });

            span.click();
            btn.click();
        """, btn)
        _log(f"   ├─ [4/6] Đã kích hoạt chuỗi sự kiện JS (TouchEvent + MouseEvent + click())")
        clicked = True
    except Exception as e:
        _log(f"   ├─ [4/6] Lỗi JS Click: {e}")

    # 4. Form Submit HTML5 (Nếu là nút submit của Checkpoint Form)
    try:
        form_submitted = driver.execute_script("""
            var btn = arguments[0];
            if (!btn) return false;
            var form = btn.form || (btn.closest ? btn.closest('form') : null);
            if (form) {
                try {
                    if (form.requestSubmit) {
                        form.requestSubmit(btn);
                        return 'requestSubmit_success';
                    } else {
                        form.submit();
                        return 'submit_success';
                    }
                } catch(err) {
                    try {
                        form.submit();
                        return 'fallback_submit_success';
                    } catch(err2) {
                        return 'submit_failed: ' + err2;
                    }
                }
            }
            return 'no_parent_form';
        """, btn)
        _log(f"   ├─ [5/6] Kích hoạt Form Submit: {form_submitted}")
        if 'success' in str(form_submitted):
            clicked = True
    except Exception as e:
        _log(f"   ├─ [5/6] Lỗi Form Submit: {e}")

    # 5. Native Selenium click & ActionChains (CHỈ gọi khi các phương thức JS/CDP ở trên chưa thành công để tránh ChromeDriver bị treo điều hướng)
    if not clicked:
        try:
            btn.click()
            _log(f"   ├─ [6/6] Selenium native btn.click() thành công")
            clicked = True
        except Exception as e:
            try:
                ActionChains(driver).move_to_element(btn).click().perform()
                _log(f"   ├─ [6/6] ActionChains click thành công")
                clicked = True
            except Exception as e2:
                _log(f"   ├─ [6/6] Lỗi Native/ActionChains click: {e} | {e2}")

    return clicked
