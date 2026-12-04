import secrets
from datetime import timedelta
from django.shortcuts import render, redirect
from django.core.mail import send_mail
from django.utils import timezone
from .models import CustomUser, EmailVerification
from django.contrib.auth import login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

def register(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        if CustomUser.objects.filter(email=email).exists():
            return render(request, 'users/register.html', {
                'error': 'Пользователь с таким Email уже существует!'
            })
        code = str(secrets.randbelow(900000) + 100000)
        EmailVerification.objects.filter(email=email).delete()
        EmailVerification.objects.create(
            email=email,
            code=code
        )
        try:
            send_mail(
                'LALAFO — подтверждение Email',
                f'Ваш код подтверждения: {code}',
                None,
                [email],
                fail_silently=False,
            )
            request.session['pending_email'] = email
            return redirect('verify_code')
        except Exception:
            EmailVerification.objects.filter(email=email).delete()
            return render(request, 'users/register.html', {
                'error': 'Ошибка отправки письма. Попробуйте позже.'
            })
    return render(request, 'users/register.html')

def verify_code(request):
    email = request.session.get('pending_email')
    if not email:
        return redirect('register')
    verification = EmailVerification.objects.filter(
        email=email,
        is_verified=False
    ).last()
    if not verification:
        return redirect('register')
    if request.method == 'POST':
        code = request.POST.get('code', '').strip()
        if timezone.now() - verification.created_at > timedelta(minutes=10):
            verification.delete()
            return render(request, 'users/verify_code.html', {
                'email': email,
                'error': 'Код истёк. Запросите новый код.'
            })
        if code != verification.code:
            return render(request, 'users/verify_code.html', {
                'email': email,
                'error': 'Неверный код подтверждения!'
            })
        verification.is_verified = True
        verification.save()

        request.session['email_verified'] = True

        return redirect('create_password')
    return render(request, 'users/verify_code.html', {
        'email': email
    })


def create_password(request):
    email = request.session.get('pending_email')
    email_verified = request.session.get('email_verified')
    if not email or not email_verified:
        return redirect('register')
    if request.method == 'POST':
        password = request.POST.get('password')
        password2 = request.POST.get('password2')
        if password != password2:
            return render(request, 'users/create_password.html', {
                'email': email,
                'error': 'Пароли не совпадают!'
            })
        try:
            validate_password(password)
        except ValidationError as error:
            return render(request, 'users/create_password.html', {
                'email': email,
                'error': ' '.join(error.messages)
            })
        user = CustomUser.objects.create_user(
            email=email,
            password=password
        )
        login(request, user)
        request.session.pop('pending_email', None)
        request.session.pop('email_verified', None)
        return redirect('/')
    return render(request, 'users/create_password.html', {
        'email': email
    })