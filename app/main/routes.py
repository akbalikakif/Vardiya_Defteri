from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import date, datetime, timedelta
from sqlalchemy import and_, or_, func
from app import db
from app.main import bp
from app.models import User, Unit, Location, Device, ShiftInfo, Stopping
from app.models import NotificationSettings, EmailNotification
from app.services.email_service import email_service
from app.models import User, EmailNotification, NotificationSettings

@bp.route('/')
@bp.route('/index')
def index():
    """Ana sayfa - Login kontrolü ile"""
    if not current_user.is_authenticated:
        return redirect(url_for('auth.login'))

    if current_user.role == 'operator':
        return redirect(url_for('main.show_stoppings'))
    else:
        return redirect(url_for('main.dashboard'))


@bp.route('/dashboard')
@login_required
def dashboard():
    """Admin/Mühendis dashboard"""
    if not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.show_stoppings'))

    # Dashboard istatistikleri
    stats = {
        'total_users': User.query.count(),
        'total_units': Unit.query.count(),
        'total_devices': Device.query.count(),
        'today_stoppings': Stopping.query.filter_by(date=date.today()).count(),
        'active_units': Unit.query.filter_by(is_active=True).count()
    }

    # Son eklenen duruşlar
    recent_stoppings = Stopping.query.order_by(Stopping.created_at.desc()).limit(5).all()

    return render_template('main/dashboard.html',
                           title='Dashboard',
                           stats=stats,
                           recent_stoppings=recent_stoppings)


@bp.route('/show-stoppings')
@login_required
def show_stoppings():
    """Vardiya defteri görüntüleme"""
    today_stoppings = Stopping.query.filter_by(date=date.today()).all()
    today_shifts = ShiftInfo.query.filter_by(date=date.today()).all()

    return render_template('main/show_stoppings.html',
                           title='Vardiya Defteri',
                           stoppings=today_stoppings,
                           shifts=today_shifts)


@bp.route('/reports')
@login_required
def reports():
    """Gelişmiş raporlar sayfası - Advanced Filtering ile"""

    # Base query
    query = Stopping.query.join(ShiftInfo).join(User, Stopping.entered_by == User.id)

    # Filter parametreleri
    filters = {
        'start_date': request.args.get('start_date'),
        'end_date': request.args.get('end_date'),
        'stop_type': request.args.get('stop_type'),
        'shift': request.args.get('shift'),
        'unit_ids': request.args.getlist('unit_ids'),  # Multiple selection
        'location_ids': request.args.getlist('location_ids'),
        'device_ids': request.args.getlist('device_ids'),
        'priority': request.args.get('priority'),
        'entered_by': request.args.get('entered_by'),
        'min_duration': request.args.get('min_duration'),
        'max_duration': request.args.get('max_duration'),
        'keyword': request.args.get('keyword', '').strip()
    }

    # Apply filters
    filter_conditions = []

    # Date range filter
    if filters['start_date']:
        try:
            start_date = datetime.strptime(filters['start_date'], '%Y-%m-%d').date()
            filter_conditions.append(Stopping.date >= start_date)
        except ValueError:
            flash('Geçersiz başlangıç tarihi formatı', 'error')

    if filters['end_date']:
        try:
            end_date = datetime.strptime(filters['end_date'], '%Y-%m-%d').date()
            filter_conditions.append(Stopping.date <= end_date)
        except ValueError:
            flash('Geçersiz bitiş tarihi formatı', 'error')

    # Stop type filter
    if filters['stop_type']:
        filter_conditions.append(Stopping.stop_type == filters['stop_type'])

    # Shift filter
    if filters['shift']:
        filter_conditions.append(ShiftInfo.shift == filters['shift'])

    # Multiple unit selection
    if filters['unit_ids']:
        unit_ids = [int(uid) for uid in filters['unit_ids'] if uid.isdigit()]
        if unit_ids:
            filter_conditions.append(Stopping.unit_id.in_(unit_ids))

    # Multiple location selection
    if filters['location_ids']:
        location_ids = [int(lid) for lid in filters['location_ids'] if lid.isdigit()]
        if location_ids:
            filter_conditions.append(Stopping.location_id.in_(location_ids))

    # Multiple device selection
    if filters['device_ids']:
        device_ids = [int(did) for did in filters['device_ids'] if did.isdigit()]
        if device_ids:
            filter_conditions.append(Stopping.device_id.in_(device_ids))

    # Priority filter
    if filters['priority']:
        filter_conditions.append(Stopping.priority == filters['priority'])

    # User filter
    if filters['entered_by']:
        try:
            user_id = int(filters['entered_by'])
            filter_conditions.append(Stopping.entered_by == user_id)
        except (ValueError, TypeError):
            pass

    # Duration filters
    if filters['min_duration']:
        try:
            min_duration = int(filters['min_duration'])
            filter_conditions.append(Stopping.duration >= min_duration)
        except (ValueError, TypeError):
            pass

    if filters['max_duration']:
        try:
            max_duration = int(filters['max_duration'])
            filter_conditions.append(Stopping.duration <= max_duration)
        except (ValueError, TypeError):
            pass

    # Keyword search - description ve work_done alanlarında
    if filters['keyword']:
        keyword = f"%{filters['keyword']}%"
        keyword_condition = or_(
            Stopping.description.ilike(keyword),
            Stopping.work_done.ilike(keyword),
            Device.name.ilike(keyword),
            Location.name.ilike(keyword),
            Unit.name.ilike(keyword)
        )
        query = query.outerjoin(Device).outerjoin(Location).outerjoin(Unit)
        filter_conditions.append(keyword_condition)

    # Apply all filters
    if filter_conditions:
        query = query.filter(and_(*filter_conditions))

    # Sorting
    sort_by = request.args.get('sort_by', 'date')
    sort_order = request.args.get('sort_order', 'desc')

    if sort_by == 'date':
        if sort_order == 'asc':
            query = query.order_by(Stopping.date.asc(), Stopping.start_time.asc())
        else:
            query = query.order_by(Stopping.date.desc(), Stopping.start_time.desc())
    elif sort_by == 'duration':
        if sort_order == 'asc':
            query = query.order_by(Stopping.duration.asc())
        else:
            query = query.order_by(Stopping.duration.desc())
    elif sort_by == 'created':
        if sort_order == 'asc':
            query = query.order_by(Stopping.created_at.asc())
        else:
            query = query.order_by(Stopping.created_at.desc())

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    stoppings_paginated = query.paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    # Filter options için data
    filter_options = {
        'units': Unit.query.filter_by(is_active=True).order_by(Unit.code).all(),
        'locations': Location.query.filter_by(is_active=True).order_by(Location.name).all(),
        'devices': Device.query.filter_by(is_active=True).order_by(Device.name).all(),
        'users': User.query.order_by(User.full_name).all(),
        'priorities': [
            ('low', 'Düşük'),
            ('normal', 'Normal'),
            ('high', 'Yüksek'),
            ('critical', 'Kritik')
        ],
        'shifts': [
            ('00:00-08:00', 'Gece (00:00-08:00)'),
            ('08:00-16:00', 'Gündüz (08:00-16:00)'),
            ('16:00-00:00', 'Akşam (16:00-00:00)')
        ]
    }

    # Summary statistics
    summary = calculate_filter_summary(query.all()) if stoppings_paginated.items else {}

    return render_template('main/reports.html',
                           title='Duruş Raporları',
                           stoppings=stoppings_paginated.items,
                           pagination=stoppings_paginated,
                           filters=filters,
                           filter_options=filter_options,
                           summary=summary,
                           current_sort=f"{sort_by}_{sort_order}")


def calculate_filter_summary(stoppings):
    """Filtrelenen sonuçlar için özet istatistikler"""
    if not stoppings:
        return {}

    total_count = len(stoppings)
    bakim_count = len([s for s in stoppings if s.stop_type == 'Bakım'])
    ariza_count = len([s for s in stoppings if s.stop_type == 'Arıza'])

    total_duration = sum([s.duration or 0 for s in stoppings])
    avg_duration = total_duration / total_count if total_count > 0 else 0

    # Öncelik dağılımı
    priority_counts = {}
    for stopping in stoppings:
        priority = stopping.priority
        priority_counts[priority] = priority_counts.get(priority, 0) + 1

    # En uzun duruş
    longest_stopping = max(stoppings, key=lambda x: x.duration or 0, default=None)

    # En aktif birim
    unit_counts = {}
    for stopping in stoppings:
        if stopping.unit:
            unit_name = stopping.unit.name
            unit_counts[unit_name] = unit_counts.get(unit_name, 0) + 1

    most_active_unit = max(unit_counts.items(), key=lambda x: x[1]) if unit_counts else None

    return {
        'total_count': total_count,
        'bakim_count': bakim_count,
        'ariza_count': ariza_count,
        'total_duration': total_duration,
        'avg_duration': avg_duration,
        'total_duration_formatted': f"{total_duration // 60}:{total_duration % 60:02d}",
        'avg_duration_formatted': f"{int(avg_duration // 60)}:{int(avg_duration % 60):02d}",
        'priority_counts': priority_counts,
        'longest_stopping': longest_stopping,
        'most_active_unit': most_active_unit
    }


# AJAX endpoints for dynamic filtering
@bp.route('/api/filter-locations/<int:unit_id>')
@login_required
def api_filter_locations(unit_id):
    """Unit seçilince ilgili lokasyonları getir"""
    locations = Location.query.filter_by(
        unit_id=unit_id,
        is_active=True
    ).order_by(Location.name).all()

    return jsonify([{
        'id': loc.id,
        'name': loc.name
    } for loc in locations])


@bp.route('/api/filter-devices/<int:location_id>')
@login_required
def api_filter_devices(location_id):
    """Lokasyon seçilince ilgili cihazları getir"""
    devices = Device.query.filter_by(
        location_id=location_id,
        is_active=True
    ).order_by(Device.name).all()

    return jsonify([{
        'id': device.id,
        'name': device.name,
        'serial': device.serial_number
    } for device in devices])


@bp.route('/api/filter-suggestions')
@login_required
def api_filter_suggestions():
    """Keyword arama için öneriler"""
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return jsonify([])

    suggestions = []

    # Device names
    devices = Device.query.filter(
        Device.name.ilike(f"%{query}%"),
        Device.is_active == True
    ).limit(5).all()

    for device in devices:
        suggestions.append({
            'type': 'device',
            'value': device.name,
            'label': f"Cihaz: {device.name}"
        })

    # Location names
    locations = Location.query.filter(
        Location.name.ilike(f"%{query}%"),
        Location.is_active == True
    ).limit(5).all()

    for location in locations:
        suggestions.append({
            'type': 'location',
            'value': location.name,
            'label': f"Lokasyon: {location.name}"
        })

    return jsonify(suggestions[:10])  # Max 10 suggestions


@bp.route('/statistics')
@login_required
def statistics():
    """İstatistikler sayfası - Chart.js ile görselleştirme"""

    # Temel istatistikleri hazırla
    today = date.today()

    # Default time range - son 30 gün
    end_date = today
    start_date = today - timedelta(days=30)

    # Query parameters'dan date range al
    if request.args.get('start_date'):
        try:
            start_date = datetime.strptime(request.args.get('start_date'), '%Y-%m-%d').date()
        except ValueError:
            pass

    if request.args.get('end_date'):
        try:
            end_date = datetime.strptime(request.args.get('end_date'), '%Y-%m-%d').date()
        except ValueError:
            pass

    # Unit filter
    selected_units = request.args.getlist('units')
    selected_units = [int(u) for u in selected_units if u.isdigit()]

    # Base statistics
    base_query = Stopping.query.filter(
        Stopping.date >= start_date,
        Stopping.date <= end_date
    )

    if selected_units:
        base_query = base_query.filter(Stopping.unit_id.in_(selected_units))

    total_stoppings = base_query.count()

    # Chart data'yı template'e gönder, AJAX'la chart oluşturacağız
    chart_config = {
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'selected_units': selected_units
    }

    # Filter options
    filter_options = {
        'units': Unit.query.filter_by(is_active=True).order_by(Unit.code).all(),
        'date_ranges': [
            ('7', 'Son 7 Gün'),
            ('30', 'Son 30 Gün'),
            ('90', 'Son 3 Ay'),
            ('custom', 'Özel Tarih Aralığı')
        ]
    }

    return render_template('main/statistics.html',
                           title='İstatistikler',
                           chart_config=chart_config,
                           filter_options=filter_options,
                           total_stoppings=total_stoppings)


# Chart data API endpoints
@bp.route('/api/statistics/daily-trend')
@login_required
def api_daily_trend():
    """Günlük duruş trend verisi"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    unit_ids = request.args.getlist('units')

    try:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid date format'}), 400

    # Query oluştur
    query = Stopping.query.filter(
        Stopping.date >= start_date,
        Stopping.date <= end_date
    )

    if unit_ids:
        unit_ids = [int(uid) for uid in unit_ids if uid.isdigit()]
        if unit_ids:
            query = query.filter(Stopping.unit_id.in_(unit_ids))

    stoppings = query.all()

    # Günlük sayıları hesapla
    daily_counts = {}
    current_date = start_date

    # Tüm günleri 0 ile initialize et
    while current_date <= end_date:
        daily_counts[current_date.strftime('%Y-%m-%d')] = 0
        current_date += timedelta(days=1)

    # Gerçek verileri ekle
    for stopping in stoppings:
        date_key = stopping.date.strftime('%Y-%m-%d')
        daily_counts[date_key] += 1

    # Chart.js formatına çevir
    chart_data = {
        'labels': list(daily_counts.keys()),
        'datasets': [{
            'label': 'Günlük Duruş Sayısı',
            'data': list(daily_counts.values()),
            'borderColor': 'rgb(52, 152, 219)',
            'backgroundColor': 'rgba(52, 152, 219, 0.2)',
            'borderWidth': 2,
            'fill': True,
            'tension': 0.4
        }]
    }

    return jsonify(chart_data)


@bp.route('/api/statistics/stop-type-distribution')
@login_required
def api_stop_type_distribution():
    """Duruş türü dağılımı"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    unit_ids = request.args.getlist('units')

    try:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid date format'}), 400

    # Query
    query = Stopping.query.filter(
        Stopping.date >= start_date,
        Stopping.date <= end_date
    )

    if unit_ids:
        unit_ids = [int(uid) for uid in unit_ids if uid.isdigit()]
        if unit_ids:
            query = query.filter(Stopping.unit_id.in_(unit_ids))

    stoppings = query.all()

    # Duruş türü sayıları
    stop_counts = {'Bakım': 0, 'Arıza': 0}
    for stopping in stoppings:
        if stopping.stop_type in stop_counts:
            stop_counts[stopping.stop_type] += 1

    # Chart.js pie chart formatı
    chart_data = {
        'labels': ['Bakım', 'Arıza'],
        'datasets': [{
            'data': [stop_counts['Bakım'], stop_counts['Arıza']],
            'backgroundColor': [
                'rgba(52, 152, 219, 0.8)',  # Bakım - Mavi
                'rgba(231, 76, 60, 0.8)'  # Arıza - Kırmızı
            ],
            'borderColor': [
                'rgb(52, 152, 219)',
                'rgb(231, 76, 60)'
            ],
            'borderWidth': 2
        }]
    }

    return jsonify(chart_data)


@bp.route('/api/statistics/unit-comparison')
@login_required
def api_unit_comparison():
    """Birim karşılaştırma grafiği"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    try:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid date format'}), 400

    # Aktif birimler ve duruş sayıları
    units = Unit.query.filter_by(is_active=True).all()
    unit_data = {}

    for unit in units:
        stopping_count = Stopping.query.filter(
            Stopping.unit_id == unit.id,
            Stopping.date >= start_date,
            Stopping.date <= end_date
        ).count()

        unit_data[unit.name] = stopping_count

    # Chart.js bar chart formatı
    chart_data = {
        'labels': list(unit_data.keys()),
        'datasets': [{
            'label': 'Duruş Sayısı',
            'data': list(unit_data.values()),
            'backgroundColor': [
                                   'rgba(52, 152, 219, 0.8)',
                                   'rgba(46, 204, 113, 0.8)',
                                   'rgba(155, 89, 182, 0.8)',
                                   'rgba(241, 196, 15, 0.8)',
                                   'rgba(231, 76, 60, 0.8)'
                               ][:len(unit_data)],
            'borderColor': [
                               'rgb(52, 152, 219)',
                               'rgb(46, 204, 113)',
                               'rgb(155, 89, 182)',
                               'rgb(241, 196, 15)',
                               'rgb(231, 76, 60)'
                           ][:len(unit_data)],
            'borderWidth': 2
        }]
    }

    return jsonify(chart_data)


@bp.route('/api/statistics/priority-distribution')
@login_required
def api_priority_distribution():
    """Öncelik dağılımı"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    unit_ids = request.args.getlist('units')

    try:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid date format'}), 400

    # Query
    query = Stopping.query.filter(
        Stopping.date >= start_date,
        Stopping.date <= end_date
    )

    if unit_ids:
        unit_ids = [int(uid) for uid in unit_ids if uid.isdigit()]
        if unit_ids:
            query = query.filter(Stopping.unit_id.in_(unit_ids))

    stoppings = query.all()

    # Öncelik sayıları
    priority_counts = {'low': 0, 'normal': 0, 'high': 0, 'critical': 0}
    priority_labels = {'low': 'Düşük', 'normal': 'Normal', 'high': 'Yüksek', 'critical': 'Kritik'}

    for stopping in stoppings:
        if stopping.priority in priority_counts:
            priority_counts[stopping.priority] += 1

    # Chart.js doughnut chart formatı
    chart_data = {
        'labels': [priority_labels[p] for p in priority_counts.keys()],
        'datasets': [{
            'data': list(priority_counts.values()),
            'backgroundColor': [
                'rgba(39, 174, 96, 0.8)',  # Düşük - Yeşil
                'rgba(52, 152, 219, 0.8)',  # Normal - Mavi
                'rgba(243, 156, 18, 0.8)',  # Yüksek - Turuncu
                'rgba(231, 76, 60, 0.8)'  # Kritik - Kırmızı
            ],
            'borderColor': [
                'rgb(39, 174, 96)',
                'rgb(52, 152, 219)',
                'rgb(243, 156, 18)',
                'rgb(231, 76, 60)'
            ],
            'borderWidth': 2
        }]
    }

    return jsonify(chart_data)


@bp.route('/api/statistics/summary')
@login_required
def api_statistics_summary():
    """İstatistikler özet verisi"""
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    unit_ids = request.args.getlist('units')

    try:
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid date format'}), 400

    # Query
    query = Stopping.query.filter(
        Stopping.date >= start_date,
        Stopping.date <= end_date
    )

    if unit_ids:
        unit_ids = [int(uid) for uid in unit_ids if uid.isdigit()]
        if unit_ids:
            query = query.filter(Stopping.unit_id.in_(unit_ids))

    stoppings = query.all()

    # Calculate statistics
    total_count = len(stoppings)
    bakim_count = len([s for s in stoppings if s.stop_type == 'Bakım'])
    ariza_count = len([s for s in stoppings if s.stop_type == 'Arıza'])

    # Duration calculations
    total_duration = sum([s.duration or 0 for s in stoppings])
    avg_duration = total_duration / total_count if total_count > 0 else 0

    # Daily average
    date_range = (end_date - start_date).days + 1
    avg_daily = total_count / date_range if date_range > 0 else 0

    # Format durations
    def format_duration(minutes):
        if minutes == 0:
            return "00:00"
        hours = int(minutes // 60)
        mins = int(minutes % 60)
        return f"{hours:02d}:{mins:02d}"

    summary = {
        'total_count': total_count,
        'bakim_count': bakim_count,
        'ariza_count': ariza_count,
        'total_duration': total_duration,
        'avg_duration': avg_duration,
        'avg_daily': f"{avg_daily:.1f}",
        'total_duration_formatted': format_duration(total_duration),
        'avg_duration_formatted': format_duration(avg_duration),
        'date_range_days': date_range
    }

    return jsonify(summary)


# app/main/routes.py - Email Integration (add to existing routes)

from app.services.email_service import email_service
from app.models import NotificationSettings


# Modify existing stopping creation route to trigger emails
@bp.route('/add-stopping', methods=['GET', 'POST'])
@login_required
def add_stopping():
    """Duruş ekleme - Email trigger ile"""
    if not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.dashboard'))

    form = StoppingForm()

    if form.validate_on_submit():
        try:
            stopping = Stopping(
                unit_id=form.unit_id.data,
                device_id=form.device_id.data,
                location_id=form.location_id.data,
                date=form.date.data,
                shift=form.shift.data,
                start_time=form.start_time.data,
                end_time=form.end_time.data,
                reason=form.reason.data,
                description=form.description.data,
                created_by_id=current_user.id
            )

            # Calculate duration
            if stopping.start_time and stopping.end_time:
                start_datetime = datetime.combine(stopping.date, stopping.start_time)
                end_datetime = datetime.combine(stopping.date, stopping.end_time)

                if end_datetime < start_datetime:
                    end_datetime += timedelta(days=1)

                duration = end_datetime - start_datetime
                stopping.duration = int(duration.total_seconds() / 60)

            db.session.add(stopping)
            db.session.commit()

            flash('Duruş kaydı başarıyla eklendi!', 'success')

            # 🚨 EMAIL TRIGGER - Send stopping alert if conditions met
            try:
                # Check if this stopping should trigger an alert
                should_send_alert = False

                # Conditions for sending alert:
                # 1. Duration is significant (> 30 minutes)
                # 2. It's a breakdown/failure
                # 3. It's during working hours

                current_hour = datetime.now().hour
                is_working_hours = 6 <= current_hour <= 22  # 06:00 to 22:00

                if stopping.duration and stopping.duration > 30:
                    should_send_alert = True
                elif stopping.reason and any(word in stopping.reason.lower()
                                             for word in ['arıza', 'breakdown', 'failure', 'kritik']):
                    should_send_alert = True

                if should_send_alert and is_working_hours:
                    # Send alert asynchronously
                    email_service.send_stopping_alert(stopping.id)
                    print(f"📧 Stopping alert sent for {stopping.unit.name}")

            except Exception as email_error:
                # Don't let email failure affect the main operation
                print(f"❌ Email alert failed: {str(email_error)}")

            return redirect(url_for('main.show_stoppings'))

        except Exception as e:
            db.session.rollback()
            flash(f'Duruş kaydı eklenirken hata oluştu: {str(e)}', 'error')

    return render_template('main/add_stopping.html',
                           title='Duruş Ekle',
                           form=form)


# Add new route for email preferences
@bp.route('/notification-preferences', methods=['GET', 'POST'])
@login_required
def notification_preferences():
    """Kullanıcı bildirim tercihleri"""
    settings = NotificationSettings.query.filter_by(user_id=current_user.id).first()

    if not settings:
        settings = NotificationSettings(user_id=current_user.id)
        db.session.add(settings)
        db.session.commit()

    if request.method == 'POST':
        try:
            # Update settings from form
            settings.email_enabled = 'email_enabled' in request.form
            settings.daily_report = 'daily_report' in request.form
            settings.weekly_report = 'weekly_report' in request.form
            settings.stopping_alerts = 'stopping_alerts' in request.form
            settings.system_alerts = 'system_alerts' in request.form
            settings.maintenance_reminders = 'maintenance_reminders' in request.form

            settings.stopping_duration_threshold = int(request.form.get('duration_threshold', 60))
            settings.alert_frequency = request.form.get('alert_frequency', 'immediate')

            settings.quiet_start_hour = int(request.form.get('quiet_start_hour', 22))
            settings.quiet_end_hour = int(request.form.get('quiet_end_hour', 7))
            settings.weekend_notifications = 'weekend_notifications' in request.form

            settings.updated_at = datetime.utcnow()

            db.session.commit()

            flash('Bildirim tercihleri güncellendi!', 'success')

            # Send confirmation email
            try:
                email_service.send_system_alert(
                    alert_type='Bildirim Ayarları Güncellendi',
                    message='Bildirim tercihleriniz başarıyla güncellendi.',
                    severity='low'
                )
            except:
                pass  # Don't fail if confirmation email fails

        except Exception as e:
            db.session.rollback()
            flash(f'Ayarlar güncellenirken hata oluştu: {str(e)}', 'error')

    return render_template('main/notification_preferences.html',
                           title='Bildirim Tercihleri',
                           settings=settings)


@bp.route('/support')
@login_required
def support():
    """Destek sayfası"""
    # FAQ verilerini hazırla
    faqs = [
        {
            'question': 'Vardiya defterine nasıl duruş kaydı eklerim?',
            'answer': 'Ana menüden "Duruş Ekle" seçeneğini kullanarak yeni duruş kayıtları ekleyebilirsiniz. Gerekli alanları doldurarak kaydedin.'
        },
        {
            'question': 'Rapor nasıl oluşturulur?',
            'answer': '"Raporlar" bölümünden tarih aralığı seçerek detaylı raporlar oluşturabilirsiniz. PDF olarak indirme özelliği mevcuttur.'
        },
        {
            'question': 'Email bildirimleri nasıl ayarlanır?',
            'answer': '"Ayarlar" > "Bildirim Tercihleri" bölümünden email bildirimlerinizi özelleştirebilirsiniz.'
        },
        {
            'question': 'Şifremi nasıl değiştiririm?',
            'answer': 'Profil sayfasından şifre değiştirme seçeneğini kullanabilirsiniz.'
        },
        {
            'question': 'Sistem nasıl yedeklenir?',
            'answer': 'Admin kullanıcıları veri yedekleme işlemini yönetim panelinden gerçekleştirebilir.'
        }
    ]

    # Sistem istatistikleri
    system_stats = {
        'total_users': User.query.filter_by(is_active=True).count(),
        'total_stoppings': Stopping.query.count(),
        'today_stoppings': Stopping.query.filter_by(date=date.today()).count(),
        'system_uptime': '99.5%',  # Örnek değer
        'last_backup': '2024-08-30',  # Örnek değer
    }

    return render_template('main/support.html',
                           title='Teknik Destek',
                           faqs=faqs,
                           system_stats=system_stats)


@bp.route('/documentation')
@login_required
def documentation():
    """Döküman ve kullanım kılavuzu sayfası"""
    # Döküman kategorileri
    doc_categories = [
        {
            'title': 'Başlangıç Rehberi',
            'icon': 'bi-play-circle',
            'description': 'Sisteme giriş ve temel işlemler',
            'docs': [
                {'title': 'İlk Giriş ve Hesap Ayarları', 'url': '#getting-started'},
                {'title': 'Ana Menü Tanıtımı', 'url': '#main-menu'},
                {'title': 'Vardiya Defteri Kullanımı', 'url': '#shift-log'},
            ]
        },
        {
            'title': 'Duruş Yönetimi',
            'icon': 'bi-stop-circle',
            'description': 'Duruş kayıtları ve yönetimi',
            'docs': [
                {'title': 'Duruş Kaydı Ekleme', 'url': '#add-stopping'},
                {'title': 'Duruş Türleri ve Öncelikler', 'url': '#stopping-types'},
                {'title': 'Cihaz ve Lokasyon Seçimi', 'url': '#device-location'},
            ]
        },
        {
            'title': 'Raporlar ve Analiz',
            'icon': 'bi-graph-up',
            'description': 'Rapor oluşturma ve analiz araçları',
            'docs': [
                {'title': 'Günlük/Haftalık Raporlar', 'url': '#daily-reports'},
                {'title': 'İstatistik Grafikleri', 'url': '#statistics'},
                {'title': 'PDF Rapor İndirme', 'url': '#pdf-reports'},
            ]
        },
        {
            'title': 'Yönetim Paneli',
            'icon': 'bi-gear-fill',
            'description': 'Admin işlemleri ve sistem yönetimi',
            'docs': [
                {'title': 'Kullanıcı Yönetimi', 'url': '#user-management'},
                {'title': 'Birim ve Cihaz Tanımlama', 'url': '#unit-device'},
                {'title': 'Email Ayarları', 'url': '#email-settings'},
            ]
        }
    ]

    return render_template('main/documentation.html',
                           title='Döküman ve Kılavuz',
                           doc_categories=doc_categories)


@bp.route('/user-settings')
@login_required
def user_settings():
    """Kullanıcı ayarları sayfası"""
    # Kullanıcı bildirim ayarları
    notification_settings = NotificationSettings.query.filter_by(user_id=current_user.id).first()
    if not notification_settings:
        notification_settings = NotificationSettings(user_id=current_user.id)
        db.session.add(notification_settings)
        db.session.commit()

    # Son giriş bilgileri (örnek)
    login_history = [
        {'date': '2024-08-31 09:15', 'ip': '192.168.1.100', 'browser': 'Chrome 127.0'},
        {'date': '2024-08-30 08:45', 'ip': '192.168.1.100', 'browser': 'Chrome 127.0'},
        {'date': '2024-08-29 09:30', 'ip': '192.168.1.100', 'browser': 'Chrome 127.0'},
    ]

    return render_template('main/user_settings.html',
                           title='Kullanıcı Ayarları',
                           notification_settings=notification_settings,
                           login_history=login_history)


@bp.route('/submit-support-request', methods=['POST'])
@login_required
def submit_support_request():
    """Destek talebi gönderme"""
    try:
        data = request.json

        # Support ticket oluştur (örnek - veritabanında tutulabilir)
        ticket_data = {
            'user_id': current_user.id,
            'user_name': current_user.username,
            'user_email': current_user.email or data.get('email'),
            'category': data.get('category'),
            'priority': data.get('priority'),
            'subject': data.get('subject'),
            'message': data.get('message'),
            'created_at': datetime.utcnow(),
            'status': 'open'
        }

        # Email ile bildirim gönder (admins'e)
        try:
            admin_users = User.query.filter_by(role='admin', is_active=True).all()
            admin_emails = [u.email for u in admin_users if u.email]

            if admin_emails:
                from app.services.email_service import email_service
                email_service.send_support_ticket_notification(ticket_data, admin_emails)
        except Exception as email_error:
            print(f"Support ticket email failed: {email_error}")

        # Kullanıcıya onay maili gönder
        if ticket_data['user_email']:
            try:
                from app.services.email_service import email_service
                email_service.send_support_confirmation(ticket_data)
            except Exception as email_error:
                print(f"Support confirmation email failed: {email_error}")

        return jsonify({
            'success': True,
            'message': 'Destek talebiniz başarıyla gönderildi. En kısa sürede size dönüş yapacağız.',
            'ticket_id': f"TICKET-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Destek talebi gönderilirken hata oluştu: {str(e)}'
        })


@bp.route('/update-user-profile', methods=['POST'])
@login_required
def update_user_profile():
    """Kullanıcı profil güncelleme"""
    try:
        data = request.form

        # Email güncelleme
        if data.get('email') and data.get('email') != current_user.email:
            # Email benzersizlik kontrolü
            existing_user = User.query.filter_by(email=data.get('email')).first()
            if existing_user and existing_user.id != current_user.id:
                flash('Bu email adresi başka bir kullanıcı tarafından kullanılmaktadır.', 'error')
                return redirect(url_for('main.user_settings'))

            current_user.email = data.get('email')

        # Şifre güncelleme
        if data.get('current_password') and data.get('new_password'):
            if current_user.check_password(data.get('current_password')):
                if len(data.get('new_password')) >= 6:
                    current_user.set_password(data.get('new_password'))
                    flash('Şifreniz başarıyla güncellendi.', 'success')
                else:
                    flash('Yeni şifre en az 6 karakter olmalıdır.', 'error')
                    return redirect(url_for('main.user_settings'))
            else:
                flash('Mevcut şifreniz hatalı.', 'error')
                return redirect(url_for('main.user_settings'))

        # Bildirim ayarları güncelleme
        settings = NotificationSettings.query.filter_by(user_id=current_user.id).first()
        if not settings:
            settings = NotificationSettings(user_id=current_user.id)
            db.session.add(settings)

        settings.email_enabled = 'email_enabled' in data
        settings.daily_report = 'daily_report' in data
        settings.weekly_report = 'weekly_report' in data
        settings.stopping_alerts = 'stopping_alerts' in data
        settings.system_alerts = 'system_alerts' in data

        if data.get('stopping_duration_threshold'):
            settings.stopping_duration_threshold = int(data.get('stopping_duration_threshold'))

        settings.updated_at = datetime.utcnow()

        db.session.commit()
        flash('Ayarlarınız başarıyla güncellendi.', 'success')

    except Exception as e:
        db.session.rollback()
        flash(f'Güncelleme sırasında hata oluştu: {str(e)}', 'error')

    return redirect(url_for('main.user_settings'))


@bp.route('/api/system-status')
@login_required
def system_status():
    """Sistem durumu API - Settings sayfası için"""
    try:
        # Temel sistem bilgileri
        status = {
            'database_status': 'online',
            'email_service': 'online',
            'last_backup': '2024-08-30T18:00:00Z',
            'system_version': '1.1.0',
            'uptime': '15 gün',
            'active_users': User.query.filter_by(is_active=True).count(),
            'total_records': Stopping.query.count(),
            'disk_usage': '45%',
            'memory_usage': '62%'
        }

        return jsonify({
            'success': True,
            'data': status
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Sistem durumu alınamadı: {str(e)}'
        })


# Email status check route
@bp.route('/email-status')
@login_required
def email_status():
    """User email status and recent notifications"""
    if not current_user.email:
        flash('Email adresiniz kayıtlı değil. Profile sayfasından ekleyebilirsiniz.', 'warning')
        return redirect(url_for('main.dashboard'))

    # Get user's recent notifications
    recent_notifications = EmailNotification.query.filter(
        EmailNotification.recipient_email == current_user.email
    ).order_by(
        EmailNotification.created_at.desc()
    ).limit(10).all()

    # Get notification settings
    settings = NotificationSettings.query.filter_by(user_id=current_user.id).first()
    if not settings:
        settings = NotificationSettings(user_id=current_user.id)
        db.session.add(settings)
        db.session.commit()

    # Statistics
    stats = {
        'total_sent': EmailNotification.query.filter(
            EmailNotification.recipient_email == current_user.email,
            EmailNotification.status == 'sent'
        ).count(),
        'total_failed': EmailNotification.query.filter(
            EmailNotification.recipient_email == current_user.email,
            EmailNotification.status == 'failed'
        ).count(),
        'last_email': EmailNotification.query.filter(
            EmailNotification.recipient_email == current_user.email,
            EmailNotification.status == 'sent'
        ).order_by(EmailNotification.sent_at.desc()).first()
    }

    return render_template('main/email_status.html',
                           title='Email Durumu',
                           recent_notifications=recent_notifications,
                           settings=settings,
                           stats=stats)


# Manual email sending route (for testing)
@bp.route('/send-test-notification')
@login_required
def send_test_notification():
    """Send test notification to current user"""
    if not current_user.email:
        flash('Email adresiniz kayıtlı değil.', 'error')
        return redirect(url_for('main.dashboard'))

    try:
        success = email_service.send_system_alert(
            alert_type='Test Bildirimi',
            message=f'Merhaba {current_user.username}, bu bir test bildirimidir. Email sistemi düzgün çalışıyor!',
            severity='low'
        )

        if success:
            flash('Test bildirimi gönderildi! Email kontrol edin.', 'success')
        else:
            flash('Test bildirimi gönderilemedi. Email ayarlarını kontrol edin.', 'error')

    except Exception as e:
        flash(f'Test bildirimi gönderme hatası: {str(e)}', 'error')

    return redirect(url_for('main.email_status'))


# CLI Commands for scheduled tasks
from flask.cli import with_appcontext
import click

# EKSIK ROUTE 1: User Profile
@bp.route('/profile')
@login_required
def user_profile():
    """Kullanıcı profil sayfası"""
    return render_template('main/user_profile.html',
                         title='Profil Bilgileri')

# EKSIK ROUTE 2: Email Status
@bp.route('/my-email-status')
@login_required
def my_email_status():
    """User email status and recent notifications"""
    if not current_user.email:
        flash('Email adresiniz kayıtlı değil. Profil sayfasından ekleyebilirsiniz.', 'warning')
        return redirect(url_for('main.dashboard'))

    try:
        from app.models import EmailNotification, NotificationSettings

        # Get user's recent notifications
        recent_notifications = EmailNotification.query.filter(
            EmailNotification.recipient_email == current_user.email
        ).order_by(
            EmailNotification.created_at.desc()
        ).limit(10).all()

        # Get notification settings
        settings = NotificationSettings.query.filter_by(user_id=current_user.id).first()
        if not settings:
            settings = NotificationSettings(user_id=current_user.id)
            db.session.add(settings)
            db.session.commit()

        # Statistics
        stats = {
            'total_sent': EmailNotification.query.filter(
                EmailNotification.recipient_email == current_user.email,
                EmailNotification.status == 'sent'
            ).count(),
            'total_failed': EmailNotification.query.filter(
                EmailNotification.recipient_email == current_user.email,
                EmailNotification.status == 'failed'
            ).count(),
            'last_email': EmailNotification.query.filter(
                EmailNotification.recipient_email == current_user.email,
                EmailNotification.status == 'sent'
            ).order_by(EmailNotification.sent_at.desc()).first()
        }

    except ImportError:
        # EmailNotification modeli yoksa basit versiyon
        recent_notifications = []
        settings = None
        stats = {
            'total_sent': 0,
            'total_failed': 0,
            'last_email': None
        }

    return render_template('main/email_status.html',
                           title='Email Durumu',
                           recent_notifications=recent_notifications,
                           settings=settings,
                           stats=stats)


@click.command()
@with_appcontext
def send_daily_reports():
    """Send daily reports to all subscribed users"""
    try:
        # Get users who want daily reports and are not in quiet hours
        from sqlalchemy import and_
        current_hour = datetime.now().hour

        eligible_users = User.query.join(NotificationSettings).filter(
            and_(
                NotificationSettings.daily_report == True,
                NotificationSettings.email_enabled == True,
                User.is_active == True,
                User.email.isnot(None)
            )
        ).all()

        # Filter out users in quiet hours
        recipients = []
        for user in eligible_users:
            settings = user.notification_settings
            if not settings.is_quiet_time:
                recipients.append(user.email)

        if recipients:
            success = email_service.send_daily_report(recipients=recipients)
            if success:
                print(f"✅ Daily reports sent to {len(recipients)} users")

                # Log the send
                for email in recipients:
                    notification = EmailNotification(
                        recipient_email=email,
                        subject='Günlük Rapor',
                        template_name='daily_report',
                        notification_type='daily_report',
                        status='sent',
                        sent_at=datetime.utcnow()
                    )
                    db.session.add(notification)

                db.session.commit()
            else:
                print("❌ Daily report sending failed")
        else:
            print("⚠️ No eligible users for daily reports")

    except Exception as e:
        print(f"❌ Daily report command failed: {str(e)}")


@click.command()
@with_appcontext
def cleanup_email_logs():
    """Clean up old email logs"""
    try:
        # Delete email logs older than 90 days
        cutoff = datetime.utcnow() - timedelta(days=90)

        old_logs = EmailNotification.query.filter(
            EmailNotification.created_at < cutoff
        ).all()

        count = len(old_logs)

        for log in old_logs:
            db.session.delete(log)

        db.session.commit()
        print(f"✅ Cleaned up {count} old email logs")

    except Exception as e:
        db.session.rollback()
        print(f"❌ Email cleanup failed: {str(e)}")


# Register CLI commands
def register_email_commands(app):
    """Register email-related CLI commands"""
    app.cli.add_command(send_daily_reports)
    app.cli.add_command(cleanup_email_logs)


# Background task for checking and sending maintenance reminders
def check_maintenance_reminders():
    """Check for upcoming maintenance and send reminders"""
    try:
        from app.models import Device
        from datetime import date

        # Get devices that need maintenance (example logic)
        devices = Device.query.filter(Device.is_active == True).all()

        for device in devices:
            # Simple logic: if device installed > 6 months ago, needs maintenance
            if (device.installation_date and
                    (date.today() - device.installation_date).days > 180):

                # Check if we already sent a reminder recently
                recent_reminder = EmailNotification.query.filter(
                    EmailNotification.notification_type == 'maintenance_reminder',
                    EmailNotification.related_stopping_id == device.id,  # Misuse this field for device ID
                    EmailNotification.created_at >= datetime.utcnow() - timedelta(days=30)
                ).first()

                if not recent_reminder:
                    email_service.send_maintenance_reminder(device.id, 'routine')
                    print(f"📧 Maintenance reminder sent for {device.name}")

    except Exception as e:
        print(f"❌ Maintenance reminder check failed: {str(e)}")