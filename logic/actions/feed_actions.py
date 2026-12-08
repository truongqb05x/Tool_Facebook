# -*- coding: utf-8 -*-
import time
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from actions.utils.like_actions import random_like_post
from actions.warmup_tasks import execute_warmup_task


def _has_no_more_posts_card(driver):
    """Kiểm tra khối div 'Không còn bài viết nào' khi lướt hết Bảng feed trang chủ."""
    try:
        return bool(driver.execute_script("""
            const articles = document.querySelectorAll('div[role="article"]');
            for (const el of articles) {
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 && rect.height === 0) continue;
                const h3 = el.querySelector('h3');
                const heading = (h3 ? h3.innerText : '').trim().toLowerCase();
                const text = (el.innerText || '').toLowerCase();
                const hasFriendsLink = !!el.querySelector('a[role="link"][href*="/friends/"]');
                if (
                    heading.includes('không còn bài viết nào') ||
                    heading.includes('no more posts') ||
                    (hasFriendsLink && (
                        text.includes('không còn bài viết nào') ||
                        text.includes('thêm bạn bè để xem nhiều bài viết hơn') ||
                        text.includes('no more posts')
                    ))
                ) {
                    return true;
                }
            }
            return false;
        """))
    except Exception:
        return False


def warm_up_account(driver, uid, warmup_time=None, cfg=None):
    if warmup_time is None:
        warmup_time = random.randint(120, 240) # 2-4 phút
    start_time = time.time()
    
    # Parse cfg
    is_like_post = False
    allowed_reactions = []
    reaction_delay_min = 5
    reaction_delay_max = 15
    if cfg:
        is_like_post = cfg.get("IsLikePost", False)
        if cfg.get("IsReactionLike"): allowed_reactions.extend(["Thích", "Like"])
        if cfg.get("IsReactionLove"): allowed_reactions.extend(["Yêu thích", "Love"])
        if cfg.get("IsReactionCare"): allowed_reactions.extend(["Thương thương", "Care"])
        if cfg.get("IsReactionHaha"): allowed_reactions.extend(["Haha"])
        if cfg.get("IsReactionWow"): allowed_reactions.extend(["Wow"])
        if cfg.get("IsReactionSad"): allowed_reactions.extend(["Buồn", "Sad"])
        if cfg.get("IsReactionAngry"): allowed_reactions.extend(["Phẫn nộ", "Angry"])
        reaction_delay_min = cfg.get("ReactionDelayMin", 5)
        reaction_delay_max = cfg.get("ReactionDelayMax", 15)
        is_read_noti = cfg.get("IsReadNoti", False)
        read_noti_count = cfg.get("ReadNotiCount", 5)
        is_chat = cfg.get("IsChat", False)
    else:
        is_read_noti = False
        read_noti_count = 5
        is_chat = False

    pending_tasks = []
    if is_read_noti:
        for _ in range(read_noti_count):
            pending_tasks.append("read_noti")
    if is_chat:
        pending_tasks.append("chat")
    if cfg:
        if cfg.get("IsAcceptFriend", False):
            count = int(cfg.get("AcceptFriendCount", 5))
            for _ in range(count):
                pending_tasks.append("accept_friend")
        if cfg.get("IsAddFriendSuggested", False):
            pending_tasks.append("add_friend_suggested")
        if cfg.get("IsUpStory", False):
            pending_tasks.append("up_story")
        if cfg.get("IsViewStory", False):
            pending_tasks.append("view_story")
        if cfg.get("IsWatchReel", False):
            pending_tasks.append("watch_reel")
        if cfg.get("IsPost", False):
            pending_tasks.append("post")
            
    random.shuffle(pending_tasks)
    
    # Tạo các mốc thời gian ngẫu nhiên để thực hiện task
    task_times = []
    if pending_tasks:
        for _ in range(len(pending_tasks)):
            # Chọn một thời điểm ngẫu nhiên trong khoảng từ giây thứ 10 đến sát giờ kết thúc
            trigger = start_time + random.uniform(10, max(11, warmup_time - 10))
            task_times.append(trigger)
        task_times.sort(reverse=True) # Sắp xếp giảm dần để dùng pop() lấy mốc thời gian gần nhất

    # Ưu tiên News Feed để có nhiều link tương tác
    url = "https://www.facebook.com/"
    try:
        driver.get(url)
    except Exception as e:
        err_msg = str(e).split('\n')[0] if str(e) else "Lỗi không xác định"
        print(f"[{uid}] [-] Lỗi tải trang chủ: {err_msg}")
    
    last_feed_reload_time = 0
    while (time.time() - start_time) < warmup_time:
        if task_times and time.time() > task_times[-1]:
            task_to_run = pending_tasks.pop()
            task_times.pop()
            execute_warmup_task(task_to_run, driver, uid, cfg)
            
            # Quay lại Feed để tiếp tục lướt sau khi thực hiện xong task
            try:
                driver.get(url)
                time.sleep(3)
            except: pass

        # Nếu gặp khối "Không còn bài viết nào" khi lướt trang chủ thì reload lại trang
        if (time.time() - last_feed_reload_time) >= 20 and _has_no_more_posts_card(driver):
            print(f"[{uid}] 🔄 Gặp thông báo 'Không còn bài viết nào' trên trang chủ -> Reload lại trang...")
            try:
                driver.get(url)
                time.sleep(3)
                driver.execute_script("window.scrollTo(0, 0);")
            except Exception:
                pass
            last_feed_reload_time = time.time()
            continue

        scroll_amount = random.randint(400, 800)
        try:
            driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
        except Exception:
            pass
        time.sleep(random.uniform(4, 9))
        

        
        # Logic like bài viết
        if is_like_post and 'next_like_time' not in locals():
            next_like_time = time.time() + random.uniform(reaction_delay_min, reaction_delay_max)
            
        if is_like_post and time.time() > next_like_time:
            random_like_post(driver, uid, allowed_reactions=allowed_reactions)
            next_like_time = time.time() + random.uniform(reaction_delay_min, reaction_delay_max)

    print(f"[{uid}] ✅ Hoàn thành warm-up.")
