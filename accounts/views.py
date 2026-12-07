from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib import messages
from .forms import UserLoginForm, UserRegistrationForm, UserProfileUpdateForm
from .models import UserProfile, UserRole
from customers.models import Customer


@ensure_csrf_cookie
def user_login(request):
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        if request.user.is_superuser or (profile and profile.is_shop_admin):
            return redirect('dashboard:index')
        elif profile and profile.role == UserRole.STAFF:
            return redirect('dashboard:print_queue')
        return redirect('customers:dashboard')

    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")

            # Redirection by role
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)

            profile = getattr(user, 'profile', None)
            if user.is_superuser or (profile and profile.is_shop_admin):
                return redirect('dashboard:index')
            elif profile and profile.role == UserRole.STAFF:
                return redirect('dashboard:print_queue')
            else:
                return redirect('customers:dashboard')
        else:
            messages.error(request, "Invalid username or password. Please try again.")
    else:
        form = UserLoginForm()

    return render(request, 'accounts/login.html', {'form': form})


def user_register(request):
    if request.user.is_authenticated:
        return redirect('customers:dashboard')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()

            # Profile and Customer link
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = UserRole.CUSTOMER
            profile.phone = form.cleaned_data['phone']
            profile.save()

            Customer.objects.create(
                user=user,
                full_name=f"{user.first_name} {user.last_name}".strip() or user.username,
                phone=profile.phone,
                email=user.email,
                is_registered=True
            )

            login(request, user)
            messages.success(request, f"Welcome to Smart Xerox Center, {user.first_name}! Your account has been created.")
            return redirect('customers:dashboard')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = UserRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def user_logout(request):
    logout(request)
    messages.info(request, "You have been logged out securely.")
    return redirect('accounts:login')


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = UserProfileUpdateForm(request.POST, request.FILES, instance=profile)
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')

        if form.is_valid():
            form.save()
            request.user.first_name = first_name
            request.user.last_name = last_name
            if email:
                request.user.email = email
            request.user.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('accounts:profile')
    else:
        form = UserProfileUpdateForm(instance=profile)

    return render(request, 'accounts/profile.html', {'form': form, 'profile': profile})
