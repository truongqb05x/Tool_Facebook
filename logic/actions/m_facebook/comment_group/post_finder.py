import os
import time
import re
from selenium.webdriver.common.by import By

try:
    from utils.locks import FILE_LOCK
except ImportError:
    try:
        from Logic.utils.locks import FILE_LOCK
    except ImportError:
        import threading
        FILE_LOCK = threading.Lock()

def get_commented_history_file():
    candidates = [
        "resources/commented_post_ids.txt",
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "resources", "commented_post_ids.txt"),
        os.path.abspath("resources/commented_post_ids.txt")
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return "resources/commented_post_ids.txt"

def load_commented_post_ids():
    history_file = get_commented_history_file()
    commented = set()
    try:
        with FILE_LOCK:
            if os.path.exists(history_file):
                with open(history_file, 'r', encoding='utf-8') as f:
                    commented = {line.strip() for line in f if line.strip()}
    except Exception as e:
        print(f"[History] Lỗi đọc {history_file}: {e}")
    return commented

def save_commented_post_id(post_id):
    if not post_id:
        return
    history_file = get_commented_history_file()
    try:
        with FILE_LOCK:
            os.makedirs(os.path.dirname(history_file) or ".", exist_ok=True)
            with open(history_file, 'a', encoding='utf-8') as f:
                f.write(str(post_id).strip() + "\n")
    except Exception as e:
        print(f"[History] Lỗi ghi post_id vào {history_file}: {e}")


# Từ khóa thời gian hợp lệ
VALID_TIME_WORDS = [
    "vừa xong", "phút", "giờ", "ngày", "tháng", "năm", "hôm qua", "hôm nay",
    "just now", "min", "mins", "minute", "minutes", "hr", "hrs", "hour", "hours",
    "day", "days", "yesterday", "today"
]

# Tác giả rác hoặc thuộc về giao diện / nhóm
INVALID_AUTHORS = [
    "tương tác chéo", "thành viên", "nhóm công khai", "nhóm riêng tư",
    "public group", "private group", "bài viết mới", "sắp xếp", "tất cả bài viết",
    "hoạt động gần đây", "giới thiệu", "chủ đề", "ảnh", "sự kiện", "file", "tệp",
    "quản trị viên", "người kiểm duyệt"
]

def clean_post_time(raw_text):
    if not raw_text:
        return ""
    cleaned = re.sub(r'[\u200e\u200f\u202a-\u202e\u2060-\u206f]', '', raw_text)
    cleaned = re.sub(r'[\U00010000-\U0010ffff]', '', cleaned).strip()

    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    for p in parts:
        p_lower = p.lower()
        if any(kw in p_lower for kw in VALID_TIME_WORDS) or re.search(r'\b\d+\s*(m|h|d|phút|giờ|ngày)\b', p_lower):
            return p
    return ""

def is_fresh_post_time(post_time):
    """
    Chỉ chấp nhận bài đăng mới (vừa xong, phút, giờ).
    Bỏ qua bài đăng từ ngày trở lên (ngày, hôm qua, tháng, năm, day, yesterday, month, year, d).
    """
    if not post_time:
        return False
    t_lower = post_time.lower().strip()

    OLD_TIME_KEYWORDS = [
        "ngày", "hôm qua", "tháng", "năm",
        "day", "days", "yesterday", "month", "months", "year", "years"
    ]
    for kw in OLD_TIME_KEYWORDS:
        if kw in t_lower:
            return False

    if re.search(r'\b\d+\s*d\b', t_lower):
        return False

    FRESH_KEYWORDS = [
        "vừa xong", "phút", "giờ",
        "just now", "min", "mins", "minute", "hr", "hrs", "hour"
    ]
    if any(kw in t_lower for kw in FRESH_KEYWORDS) or re.search(r'\b\d+\s*(m|h|phút|giờ)\b', t_lower):
        return True

    return False

def is_valid_author(author):
    if not author or author == "Ẩn danh":
        return False
    a_lower = author.lower().strip()
    if any(inv in a_lower for inv in INVALID_AUTHORS):
        return False
    if re.match(r'^\d+(\.\d+)?[kKmM]?$', a_lower):
        return False
    return True

def slow_scroll_down(driver, total_pixels=250, step=45, delay=0.8):
    """
    Cuộn chậm từng bước nhỏ mượt mà
    """
    scrolled = 0
    while scrolled < total_pixels:
        driver.execute_script(f"window.scrollBy({{top: {step}, behavior: 'smooth'}});")
        scrolled += step
        time.sleep(delay)

def scan_group_posts(driver, flow_type="0", target_count=5):
    """
    Lướt xuống trang nhóm và quét thời gian đăng của target_count bài viết theo thời gian thực.
    """
    print(f"[Thread-{flow_type}]  Bắt đầu lướt xuống quét thời gian đăng của {target_count} bài viết...")

    collected_posts = []
    seen_records = []
    max_scrolls = 60
    scroll_count = 0
    max_scrolled_y = 0

    js_extract_visible_posts = """
    const items = [];
    const vHeight = window.innerHeight || document.documentElement.clientHeight || 750;

    const divs = document.querySelectorAll('div[aria-label]');
    for (const d of divs) {
        const rect = d.getBoundingClientRect();
        if (rect.top < 30 || rect.top > vHeight - 30) {
            continue;
        }

        const aria = (d.getAttribute('aria-label') || '').trim();
        if (!aria) continue;
        const lower = aria.toLowerCase();

        const isOld = lower.includes('ngày') || lower.includes('hôm qua') || lower.includes('tháng') || 
                      lower.includes('năm') || lower.includes('day') || lower.includes('yesterday') || 
                      lower.includes('month') || lower.includes('year') || /\\b\\d+\\s*d\\b/.test(lower);
        if (isOld) continue;

        const hasTime = lower.includes('phút') || lower.includes('giờ') || lower.includes('vừa xong') || 
                        lower.includes('min') || lower.includes('hour') || lower.includes('hr') || lower.includes('just now');
        const isTimeFmt = lower.includes('trước') || lower.includes('ago') || lower.includes('vừa xong') || 
                          lower.includes('just now') || aria.startsWith(',');
        if (!hasTime || !isTimeFmt) continue;

        let parent = d;
        let author = '';
        for (let i = 0; i < 7 && parent; i++) {
            const opt = parent.querySelector('[aria-label*="Lựa chọn khác cho"], [aria-label*="Ảnh đại diện của"], [aria-label*="Tin đã xem của"]');
            if (opt) {
                const oAria = opt.getAttribute('aria-label') || '';
                for (const prefix of ['Lựa chọn khác cho ', 'Ảnh đại diện của ', 'Tin đã xem của ']) {
                    if (oAria.includes(prefix)) {
                        author = oAria.replace(prefix, '').trim();
                        break;
                    }
                }
                if (author) break;
            }
            parent = parent.parentElement;
        }

        const absY = Math.round(window.pageYOffset + rect.top);
        items.push({
            raw_time: aria,
            text_time: (d.innerText || '').trim(),
            author: author || 'Ẩn danh',
            y: absY,
            top: Math.round(rect.top)
        });
    }

    items.sort((a, b) => a.top - b.top);
    return items;
    """

    while len(collected_posts) < target_count and scroll_count < max_scrolls:
        try:
            current_y = driver.execute_script("return window.pageYOffset || document.documentElement.scrollTop || 0;")
            if current_y > max_scrolled_y:
                max_scrolled_y = current_y
            elif max_scrolled_y > 350 and current_y < max_scrolled_y - 250:
                steps = int((max_scrolled_y - current_y) / 40)
                for _ in range(min(steps, 20)):
                    driver.execute_script("window.scrollBy({top: 40, behavior: 'smooth'});")
                    time.sleep(0.4)
                time.sleep(1.2)
        except Exception:
            pass

        try:
            visible_items = driver.execute_script(js_extract_visible_posts) or []
        except Exception:
            visible_items = []

        found_new_on_screen = False

        for it in visible_items:
            if len(collected_posts) >= target_count:
                break

            raw_time = it.get("raw_time", "")
            text_time = it.get("text_time", "")
            post_time = clean_post_time(raw_time) or clean_post_time(text_time)
            if not post_time or not is_fresh_post_time(post_time):
                continue

            author = it.get("author", "Ẩn danh")
            abs_y = it.get("y", 0)

            is_dup = False
            for rec in seen_records:
                if author != "Ẩn danh" and author == rec["author"] and abs(abs_y - rec["y"]) < 350:
                    is_dup = True
                    break
                if abs(abs_y - rec["y"]) < 120:
                    is_dup = True
                    break

            if is_dup:
                continue

            seen_records.append({"author": author, "y": abs_y, "time": post_time})
            item = {
                "index": len(collected_posts) + 1,
                "time": post_time
            }
            collected_posts.append(item)
            found_new_on_screen = True
            print(f"[Thread-{flow_type}]  [Bài {item['index']}] Thời gian đăng: {item['time']}")
            time.sleep(1.2)

        if len(collected_posts) >= target_count:
            break

        scroll_distance = 260 if found_new_on_screen else 180
        slow_scroll_down(driver, total_pixels=scroll_distance, step=45, delay=0.7)
        scroll_count += 1
        time.sleep(1.8)

    print(f"\n[Thread-{flow_type}]  Đã quét thành công {len(collected_posts)} bài đăng:")
    for p in collected_posts:
        print(f"   👉 Bài {p['index']}: Time = {p['time']}")

    return collected_posts

def find_and_click_first_post(driver, flow_type="0"):
    """
    Tìm bài viết đầu tiên (mới đăng) sau khi đã sắp xếp 'Bài viết mới',
    đọc thời gian đăng của bài đó, kiểm tra bài đã comment chưa,
    cuộn vào giữa màn hình và nhấn vào bài đó.
    Nếu bài đã comment trước đó: bỏ qua, quay lại và tìm bài tiếp theo.
    """
    print(f"[Thread-{flow_type}] 🔍 Đang lướt xuống tìm bài viết đầu tiên...")

    commented_post_ids = load_commented_post_ids()
    if commented_post_ids:
        print(f"[Thread-{flow_type}] 📋 Đã tải {len(commented_post_ids)} ID bài viết đã comment trong lịch sử.")

    js_find_first_post = """
    const vHeight = window.innerHeight || document.documentElement.clientHeight || 750;
    const divs = document.querySelectorAll('div[aria-label]');

    for (const d of divs) {
        if (d.getAttribute('data-scanned') === 'true') continue;

        const rect = d.getBoundingClientRect();
        if (rect.top < 20 || rect.top > vHeight + 200) {
            continue;
        }

        const aria = (d.getAttribute('aria-label') || '').trim();
        if (!aria) continue;
        const lower = aria.toLowerCase();

        const isOld = lower.includes('ngày') || lower.includes('hôm qua') || lower.includes('tháng') || 
                      lower.includes('năm') || lower.includes('day') || lower.includes('yesterday') || 
                      lower.includes('month') || lower.includes('year') || /\\b\\d+\\s*d\\b/.test(lower);
        if (isOld) continue;

        const hasTime = lower.includes('phút') || lower.includes('giờ') || lower.includes('vừa xong') || 
                        lower.includes('min') || lower.includes('hour') || lower.includes('hr') || lower.includes('just now');
        const isTimeFmt = lower.includes('trước') || lower.includes('ago') || lower.includes('vừa xong') || 
                          lower.includes('just now') || aria.startsWith(',');
        if (!hasTime || !isTimeFmt) continue;

        let postCard = d;
        while (postCard && postCard.parentElement && postCard.parentElement.getAttribute('data-type') !== 'vscroller') {
            if (postCard.classList.contains('displayed') || 
               (postCard.getAttribute('data-mcomponent') === 'MContainer' && postCard.getAttribute('data-type') === 'container' && parseInt(postCard.getAttribute('data-actual-height') || '0') > 150)) {
                break;
            }
            postCard = postCard.parentElement;
        }

        if (postCard && postCard.getAttribute('data-scanned') === 'true') continue;

        let candidatePostId = '';
        if (postCard) {
            const links = postCard.querySelectorAll('a[href]');
            for (const a of links) {
                const href = a.getAttribute('href') || '';
                const m1 = href.match(/[?&](?:story_fbid|fbid)=(\\d+)/);
                if (m1) { candidatePostId = m1[1]; break; }
                const m2 = href.match(/\\/(?:posts|permalink)\\/(\\d+)/);
                if (m2) { candidatePostId = m2[1]; break; }
                const m3 = href.match(/\\/groups\\/\\d+\\/(\\d+)/);
                if (m3) { candidatePostId = m3[1]; break; }
            }
        }

        let clickTarget = null;
        if (postCard) {
            const children = Array.from(postCard.children);
            if (children.length > 2 && children[2].classList.contains('bg-s2')) {
                const innerAction = children[2].querySelector('[data-action-id], [data-focusable="true"]') || children[2];
                clickTarget = innerAction;
            } else {
                const candidates = postCard.querySelectorAll('[data-action-id], [data-focusable="true"]');
                for (const c of candidates) {
                    const cAria = (c.getAttribute('aria-label') || '').toLowerCase();
                    const isExcluded = cAria.includes('ảnh đại diện') || cAria.includes('tin đã xem') || 
                                       cAria.includes('lựa chọn khác') || cAria.includes('like') || 
                                       cAria.includes('share') || cAria.includes('chia sẻ');
                    if (!isExcluded && c !== d) {
                        clickTarget = c;
                        break;
                    }
                }
            }
        }

        if (!clickTarget) {
            clickTarget = d;
        }

        return {
            raw_time: aria,
            text_time: (d.innerText || '').trim(),
            click_target: clickTarget,
            candidate_post_id: candidatePostId
        };
    }
    return null;
    """

    js_single_click = """
        var el = arguments[0];
        if (!el) return;
        var rect = el.getBoundingClientRect();
        var cx = Math.round(rect.left + rect.width / 2);
        var cy = Math.round(rect.top + rect.height / 2);
        var opts = {bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy};
        ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'].forEach(function(evt) {
            try { el.dispatchEvent(new MouseEvent(evt, opts)); } catch(e) {}
        });
        if (typeof el.click === 'function') {
            try { el.click(); } catch(e) {}
        }
    """

    max_scrolls = 30
    for scroll_idx in range(max_scrolls):
        try:
            res = driver.execute_script(js_find_first_post)
        except Exception:
            res = None

        if res and res.get("click_target"):
            raw_time = res.get("raw_time", "")
            text_time = res.get("text_time", "")
            post_time = clean_post_time(raw_time) or clean_post_time(text_time) or "Vừa xong"
            target_el = res.get("click_target")
            candidate_post_id = str(res.get("candidate_post_id", "") or "").strip()

            if not is_fresh_post_time(post_time):
                print(f"[Thread-{flow_type}] ⏳ Bỏ qua bài đăng cũ (Thời gian: {post_time}), tiếp tục tìm bài mới hơn...")
                try:
                    driver.execute_script("arguments[0].setAttribute('data-scanned', 'true');", target_el)
                except Exception:
                    pass
                slow_scroll_down(driver, total_pixels=180, step=40, delay=0.6)
                time.sleep(1.2)
                continue

            # Kiểm tra nhanh post ID từ thẻ bài viết (nếu trích xuất được)
            if candidate_post_id and candidate_post_id in commented_post_ids:
                print(f"[Thread-{flow_type}] ⏩ Bỏ qua bài viết ID {candidate_post_id} (đã comment trước đó theo link bài)...")
                try:
                    driver.execute_script("arguments[0].setAttribute('data-scanned', 'true');", target_el)
                except Exception:
                    pass
                slow_scroll_down(driver, total_pixels=200, step=40, delay=0.6)
                time.sleep(1.2)
                continue

            print(f"[Thread-{flow_type}] 🎯 ĐÃ TÌM THẤY BÀI VIẾT ĐẦU TIÊN (MỚI ĐĂNG)!")
            print(f"[Thread-{flow_type}] ⏱ Thời gian đăng: {post_time}")

            try:
                driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center', behavior: 'smooth'});", target_el)
            except Exception:
                pass
            time.sleep(1.5)

            # Đánh dấu đã quét trước khi click
            try:
                driver.execute_script("arguments[0].setAttribute('data-scanned', 'true');", target_el)
            except Exception:
                pass

            print(f"[Thread-{flow_type}] 👆 Đang nhấn vào bài viết đầu tiên...")
            try:
                driver.execute_script(js_single_click, target_el)
            except Exception:
                try:
                    target_el.click()
                except Exception:
                    pass

            time.sleep(3.5)
            current_url = driver.current_url
            print(f"[Thread-{flow_type}] ✅ ĐÃ NHẤN VÀO BÀI VIẾT ĐẦU TIÊN THÀNH CÔNG!")
            print(f"[Thread-{flow_type}] 🌐 URL hiện tại: {current_url}")

            # Kiểm tra ID bài viết sau khi mở trang bài viết
            clicked_post_id = extract_post_id_from_url(current_url) or candidate_post_id
            if clicked_post_id and clicked_post_id in commented_post_ids:
                print(f"[Thread-{flow_type}] ⚠️ Bài viết ID {clicked_post_id} đã được comment trước đó! Đang quay lại nhóm để tìm bài khác...")
                driver.back()
                time.sleep(3.0)
                slow_scroll_down(driver, total_pixels=250, step=50, delay=0.6)
                time.sleep(1.5)
                continue

            return True

        slow_scroll_down(driver, total_pixels=180, step=40, delay=0.6)
        time.sleep(1.2)

    print(f"[Thread-{flow_type}] ⚠️ Không tìm thấy bài viết mới nào (phút/giờ/vừa xong) sau {max_scrolls} lần cuộn.")
    return False

def extract_post_id_from_url(url):
    """
    Trích xuất ID bài viết từ URL Facebook
    """
    if not url:
        return ""
    m = re.search(r'[?&](?:story_fbid|fbid)=(\d+)', url)
    if m:
        return m.group(1)
    m = re.search(r'/(?:posts|permalink)/(\d+)', url)
    if m:
        return m.group(1)
    m = re.search(r'/groups/[^/?#]+/(?:posts|permalink)/(\d+)', url)
    if m:
        return m.group(1)
    m = re.search(r'/groups/\d+/(\d+)', url)
    if m:
        return m.group(1)
    m = re.search(r'[?&]multi_permalinks=(\d+)', url)
    if m:
        return m.group(1)
    return ""
