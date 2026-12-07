from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from .models import UserRole


def admin_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, "Please log in to access the admin portal.")
            return redirect('accounts:login')
        profile = getattr(request.user, 'profile', None)
        if request.user.is_superuser or (profile and profile.is_shop_admin):
            return view_func(request, *args, **kwargs)
        messages.error(request, "Access denied. Administrator privileges required.")
        return redirect('accounts:login')
    return _wrapped_view


def staff_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, "Please log in to access the staff portal.")
            return redirect('accounts:login')
        profile = getattr(request.user, 'profile', None)
        if request.user.is_superuser or request.user.is_staff or (profile and profile.is_staff_member):
            return view_func(request, *args, **kwargs)
        messages.error(request, "Access denied. Staff privileges required.")
        return redirect('accounts:login')
    return _wrapped_view


def customer_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, "Please log in to view your orders.")
            return redirect('accounts:login')
        return view_func(request, *args, **kwargs)
    return _wrapped_view
