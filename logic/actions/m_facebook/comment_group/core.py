# -*- coding: utf-8 -*-
import time
import re
from .sorting import select_new_posts_sorting
from .post_finder import find_and_click_first_post
from .commenter import post_comment

def process_group_cycle_m(driver, uid, group_id, is_edit_comment="yes", task_config=None, comment_index=0, flow_type="0"):
    """
    Quy trình comment group trên giao diện m.facebook:
    1. Truy cập https://m.facebook.com/groups/{group_id}/#
    2. Chọn sắp xếp 'Bài viết mới'
    3. Tìm và nhấn bài viết đầu tiên (mới đăng)
    4. Gửi nội dung bình luận từ cấu hình UI (CustomGroupCommentsList)
    """
    try:
        # Chuẩn hóa group ID / URL
        group_str = str(group_id).strip()
        if group_str.startswith("http"):
            m = re.search(r'groups/([^/?#]+)', group_str)
            if m:
                g_id = m.group(1)
            else:
                g_id = group_str.split("/")[-1]
        else:
            g_id = group_str

        group_url = f"https://m.facebook.com/groups/{g_id}/#"
        driver.get(group_url)
        time.sleep(3.0)

        # Kiểm tra xem có bị chuyển hướng về login không
        current_url = driver.current_url.lower()
        if "login" in current_url or "checkpoint" in current_url:
            #Bị redirect về trang login/checkpoint
            return "LOGGED_OUT"

        # Nếu phát hiện nút 'Tham gia nhóm' thì ấn tham gia như logic join_group.py
        try:
            from actions.m_facebook.join_group import check_and_join_if_needed_m
            check_and_join_if_needed_m(driver, uid=uid, flow_type=flow_type, group_id=g_id)
        except Exception:
            pass

        # Lấy nội dung comment cho group này từ task_config
        # Đặc điểm trên m.facebook: Bỏ qua những group mang nội dung là comment ảnh
        comment_content = "Tương tác chéo bài viết uy tín nhé ạ!"
        if task_config:
            custom_list = task_config.get("CustomGroupCommentsList", [])
            for c_item in custom_list:
                cid = str(c_item.get("GroupId", "")).strip()
                if cid and (cid == g_id or cid == group_str or cid in group_str):
                    c_type = str(c_item.get("CommentType", "Text")).strip()
                    img_path = str(c_item.get("ImagePath", "")).strip()
                    if c_type.lower() == "image" or img_path:
                        #Bỏ qua nhóm {g_id} vì mang nội dung comment ảnh (m.facebook chỉ chạy text).
                        return "SKIP_IMAGE"
                    c_text = c_item.get("Content", "").strip()
                    if c_text:
                        comment_content = c_text
                    break

        # Bước 1: Sắp xếp bài viết mới
        select_new_posts_sorting(driver, flow_type=flow_type)

        # Bước 2: Tìm và click bài viết đầu tiên (chỉ lấy bài mới đăng)
        clicked = find_and_click_first_post(driver, flow_type=flow_type)
        if not clicked:
           # Không tìm thấy bài viết mới phù hợp trong nhóm
            return False

        # Bước 3: Đăng bình luận
        res_comment = post_comment(driver, content=comment_content, flow_type=flow_type, uid=uid, group_id=g_id)
        if res_comment:
            # Đặc điểm trên m.facebook: Bỏ qua logic check phê duyệt (kể cả khi bật config IsCheckApproval)
            if task_config and task_config.get("IsCheckApproval"):
                #Bỏ qua kiểm tra phê duyệt bình luận theo cấu hình.
                return True
        else:
            return False

    except Exception as e:
        #Lỗi xử lý comment group m.facebook
        return False
