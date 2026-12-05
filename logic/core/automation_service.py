# -*- coding: utf-8 -*-
"""
Facade for automation_service.
Các hàm đã được tách ra các file nhỏ (comment_group)
"""

from actions.comment_group import process_group_cycle

__all__ = [
    'process_group_cycle'
]
