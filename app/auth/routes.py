# app/auth/routes.py - Original working version with fixed import
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, current_user, login_required
from urllib.parse import urlparse  # Fixed import for newer Werkzeug
from datetime import datetime
from app import db
from app.auth import bp
from app.models import User


@bp.route('/login', methods=['GET', 'POST'])
def login():
    """Kullanıcı giriş sayfası"""

    # Zaten giriş yapmışsa dashboard'a yönlendir
    if current_user.is_authenticated:
        if current_user.role == 'operator':
            return redirect(url_for('main.show_stoppings'))
        return redirect(url_for('main.dashboard'))

    # POST request - Form gönderildi
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember_me = bool(request.form.get('remember_me'))

        # Validation
        if not username or not password:
            flash('Kullanıcı adı ve şifre gerekli!', 'error')
            return render_template('auth/login.html', title='Giriş Yap')

        # Kullanıcıyı bul
        user = User.query.filter_by(username=username).first()

        # Kullanıcı kontrolü ve şifre doğrulama
        if user and user.check_password(password):
            # Başarılı giriş
            login_user(user, remember=remember_me)

            # Last login tarihini güncelle
            user.last_login = datetime.utcnow()
            db.session.commit()

            # Success message
            flash(f'Hoş geldin {user.full_name}!', 'success')

            # Next parameter kontrolü (redirect after login)
            next_page = request.args.get('next')
            if not next_page or urlparse(next_page).netloc != '':
                # Role'e göre yönlendirme
                if user.role == 'operator':
                    next_page = url_for('main.show_stoppings')
                else:
                    next_page = url_for('main.dashboard')

            return redirect(next_page)

        else:
            # Hatalı giriş
            flash('Kullanıcı adı veya şifre hatalı!', 'error')

    # GET request - Login sayfasını göster
    return render_template('auth/login.html', title='Giriş Yap')


@bp.route('/logout')
@login_required
def logout():
    """Kullanıcı çıkış işlemi"""

    user_name = current_user.full_name
    logout_user()

    flash(f'Güle güle {user_name}! Başarıyla çıkış yaptın.', 'info')
    return redirect(url_for('auth.login'))


@bp.route('/profile')
@login_required
def profile():
    """Kullanıcı profil sayfası"""
    return render_template('auth/profile.html',
                           title='Profil',
                           user=current_user)


# Utility functions
@bp.app_template_global()
def get_user_role_display(role):
    """Role'ü Türkçe göster"""
    roles = {
        'admin': 'Sistem Yöneticisi',
        'vardiya_mühendisi': 'Vardiya Mühendisi',
        'operator': 'Operatör'
    }
    return roles.get(role, role)


@bp.app_template_filter()
def datetime_format(value, format='%d.%m.%Y %H:%M'):
    """Datetime'ı formatla"""
    if value is None:
        return ""
    return value.strftime(format)