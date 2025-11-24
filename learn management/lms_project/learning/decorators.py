from django.shortcuts import redirect
from django.core.exceptions import PermissionDenied
from functools import wraps

def admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        profile = getattr(request.user, 'profile', None)
        if not request.user.is_authenticated or profile is None or profile.user_type != 'admin':
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return _wrapped

def student_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        profile = getattr(request.user, 'profile', None)
        if not request.user.is_authenticated or profile is None or profile.user_type != 'student':
            raise PermissionDenied
        return view_func(request, *args, **kwargs)
    return _wrapped
