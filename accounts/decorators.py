from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def admin_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_admin:
            return view_func(request, *args, **kwargs)
        messages.error(request, "Access denied. Administrator privileges required.")
        return redirect('valuation:examiner_dashboard')
    return _wrapped_view


def examiner_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_examiner or request.user.is_admin:
            return view_func(request, *args, **kwargs)
        messages.error(request, "Access denied. Examiner account required.")
        return redirect('accounts:login')
    return _wrapped_view
