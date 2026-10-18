# -*- coding: utf-8 -*-
"""
Facade module cho m_facebook comment group.
Các logic chi tiết đã được tách thành các module nhỏ:
- sorting.py: Sắp xếp bài viết mới
- post_finder.py: Tìm kiếm và lọc bài viết mới
- commenter.py: Nhập và gửi bình luận
- core.py: Hàm quy trình chính process_group_cycle_m
"""

from .sorting import select_new_posts_sorting
from .post_finder import (
    VALID_TIME_WORDS,
    INVALID_AUTHORS,
    clean_post_time,
    is_fresh_post_time,
    is_valid_author,
    slow_scroll_down,
    scan_group_posts,
    find_and_click_first_post,
    extract_post_id_from_url
)
from .commenter import post_comment, post_comment_with_image
from .core import process_group_cycle_m

# Alias tương thích ngược
scan_and_hover_group_posts = scan_group_posts
