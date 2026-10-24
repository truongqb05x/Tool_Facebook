"""
Facebook Login Package Modularization
Cung cấp toàn bộ các hàm kiểm tra, xác thực và đăng nhập m.facebook.com:
- clicker: click_bloks_button, click_dismiss_button_reliably
- email_otp: find_email_otp_modal_elements, handle_email_otp_flow
- other_device: find_check_other_device_modal, find_choose_confirm_way_modal, handle_check_other_device_flow
- automated_modal: find_suspect_automated_behavior_modal, handle_save_device_flow
- detector: check_is_wrong_credentials_modal, check_is_logged_in
- core: ensure_m_facebook_logged_in
"""

from actions.m_facebook.login.clicker import (
    click_bloks_button,
    click_dismiss_button_reliably,
)
from actions.m_facebook.login.email_otp import (
    find_email_otp_modal_elements,
    handle_email_otp_flow,
)
from actions.m_facebook.login.other_device import (
    find_check_other_device_modal,
    find_choose_confirm_way_modal,
    handle_check_other_device_flow,
)
from actions.m_facebook.login.automated_modal import (
    find_suspect_automated_behavior_modal,
    handle_save_device_flow,
    is_automated_or_checkpoint_url,
    is_save_device_url,
)
from actions.m_facebook.login.detector import (
    check_is_wrong_credentials_modal,
    check_is_logged_in,
    check_has_login_form,
)
from actions.m_facebook.login.core import (
    ensure_m_facebook_logged_in,
    relogin_via_desktop_www,
)

__all__ = [
    "click_bloks_button",
    "click_dismiss_button_reliably",
    "find_email_otp_modal_elements",
    "handle_email_otp_flow",
    "find_check_other_device_modal",
    "find_choose_confirm_way_modal",
    "handle_check_other_device_flow",
    "find_suspect_automated_behavior_modal",
    "handle_save_device_flow",
    "is_automated_or_checkpoint_url",
    "is_save_device_url",
    "check_is_wrong_credentials_modal",
    "check_is_logged_in",
    "check_has_login_form",
    "ensure_m_facebook_logged_in",
    "relogin_via_desktop_www",
]
