from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def admin_required(view_func):
    """仅管理员可访问，未登录时跳转登录页。"""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if request.user.role != "admin":
            raise PermissionDenied("需要管理员权限")
        return view_func(request, *args, **kwargs)

    return wrapper


def not_banned_required(view_func):
    """封禁账号禁止执行写操作，可继续查看历史记录。"""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if request.user.status == "banned":
            raise PermissionDenied("账号已被封禁，不能执行该操作")
        return view_func(request, *args, **kwargs)

    return wrapper


def can_publish_required(view_func):
    """限制发布或封禁的账号不能新建、编辑发布内容。"""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if request.user.status in ("banned", "restricted"):
            raise PermissionDenied("账号当前被限制发布内容")
        return view_func(request, *args, **kwargs)

    return wrapper
