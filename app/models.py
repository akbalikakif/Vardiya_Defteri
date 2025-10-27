# app/models.py - Original working version before 13th day changes
from datetime import datetime, time, date
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager


class User(UserMixin, db.Model):
    """Kullanıcı modeli - Authentication için"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin, engineer, operator
    full_name = db.Column(db.String(128), nullable=False)
    email = db.Column(db.String(128), unique=True, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)

    # Relationships - Bu kullanıcının girdiği duruşlar
    stoppings = db.relationship('Stopping', backref='entered_by_user', lazy='dynamic')

    def set_password(self, password):
        """Şifreyi hash'leyerek kaydet"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Şifre kontrolü"""
        return check_password_hash(self.password_hash, password)

    def is_admin_or_engineer(self):
        """Admin veya engineer mi kontrol et"""
        return self.role in ['admin', 'engineer']

    def can_edit(self):
        """Düzenleme yetkisi var mı"""
        return self.role != 'operator'

    def __repr__(self):
        return f'<User {self.username}>'


@login_manager.user_loader
def load_user(user_id):
    """Flask-Login için user loader"""
    return User.query.get(int(user_id))


class Unit(db.Model):
    """Birim modeli - Üretim birimleri"""
    __tablename__ = 'units'

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    task = db.Column(db.String(200))  # Görev tanımı
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    locations = db.relationship('Location', backref='unit', lazy='dynamic',
                                cascade='all, delete-orphan')
    devices = db.relationship('Device', backref='unit', lazy='dynamic')
    stoppings = db.relationship('Stopping', backref='unit', lazy='dynamic')

    def __repr__(self):
        return f'<Unit {self.code}: {self.name}>'


class Location(db.Model):
    """Lokasyon modeli - Birimlerdeki konumlar"""
    __tablename__ = 'locations'

    id = db.Column(db.Integer, primary_key=True)
    unit_id = db.Column(db.Integer, db.ForeignKey('units.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    devices = db.relationship('Device', backref='location', lazy='dynamic')
    stoppings = db.relationship('Stopping', backref='location', lazy='dynamic')

    def __repr__(self):
        return f'<Location {self.name} in {self.unit.name}>'


class Device(db.Model):
    """Cihaz modeli - Makineler ve ekipmanlar"""
    __tablename__ = 'devices'

    id = db.Column(db.Integer, primary_key=True)
    serial_number = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    unit_id = db.Column(db.Integer, db.ForeignKey('units.id'), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'), nullable=False)
    model = db.Column(db.String(100))
    manufacturer = db.Column(db.String(100))
    installation_date = db.Column(db.Date)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    stoppings = db.relationship('Stopping', backref='device', lazy='dynamic')

    def __repr__(self):
        return f'<Device {self.name} ({self.serial_number})>'


class ShiftInfo(db.Model):
    """Vardiya bilgi modeli - Tonaj ve vardiya detayları"""
    __tablename__ = 'shift_info'

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    shift = db.Column(db.String(20), nullable=False)  # 00:00-08:00, 08:00-16:00, 16:00-00:00
    tonnage = db.Column(db.Float, nullable=False, default=0.0)
    target_tonnage = db.Column(db.Float, default=0.0)  # Hedef tonaj
    shift_supervisor = db.Column(db.String(100))  # Vardiya amiri
    notes = db.Column(db.Text)  # Vardiya notları
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    stoppings = db.relationship('Stopping', backref='shift_info', lazy='dynamic')

    @property
    def shift_name(self):
        """Vardiya adını döndür"""
        shifts = {
            '00:00-08:00': 'Gece Vardiyası',
            '08:00-16:00': 'Gündüz Vardiyası',
            '16:00-00:00': 'Akşam Vardiyası'
        }
        return shifts.get(self.shift, self.shift)

    @property
    def efficiency(self):
        """Verimlilik hesapla"""
        if self.target_tonnage > 0:
            return (self.tonnage / self.target_tonnage) * 100
        return 0

    def __repr__(self):
        return f'<ShiftInfo {self.date} {self.shift}>'


class Stopping(db.Model):
    """Duruş modeli - Ana iş mantığı"""
    __tablename__ = 'stoppings'

    id = db.Column(db.Integer, primary_key=True)
    stop_type = db.Column(db.String(20), nullable=False)  # Bakım, Arıza
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    duration = db.Column(db.Integer)  # Dakika cinsinden süre (otomatik hesaplanır)

    # Foreign Keys
    shift_id = db.Column(db.Integer, db.ForeignKey('shift_info.id'), nullable=False)
    unit_id = db.Column(db.Integer, db.ForeignKey('units.id'))
    location_id = db.Column(db.Integer, db.ForeignKey('locations.id'))
    device_id = db.Column(db.Integer, db.ForeignKey('devices.id'))
    entered_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    # Açıklamalar
    description = db.Column(db.Text)  # Duruş açıklaması
    work_done = db.Column(db.Text)  # Yapılan iş

    # Metadata
    priority = db.Column(db.String(10), default='normal')  # low, normal, high, critical
    status = db.Column(db.String(20), default='completed')  # ongoing, completed, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def calculate_duration(self):
        """Duruş süresini dakika cinsinden hesapla"""
        if self.start_time and self.end_time:
            start_minutes = self.start_time.hour * 60 + self.start_time.minute
            end_minutes = self.end_time.hour * 60 + self.end_time.minute

            # Gece yarısını geçen durumlar için
            if end_minutes < start_minutes:
                end_minutes += 24 * 60

            self.duration = end_minutes - start_minutes
        return self.duration

    @property
    def duration_formatted(self):
        """Süreyi saat:dakika formatında döndür"""
        if self.duration:
            hours = self.duration // 60
            minutes = self.duration % 60
            return f"{hours:02d}:{minutes:02d}"
        return "00:00"

    def __repr__(self):
        return f'<Stopping {self.stop_type} on {self.date}>'


class EmailNotification(db.Model):
    """Email bildirim kayıt tablosu"""
    __tablename__ = 'email_notifications'

    id = db.Column(db.Integer, primary_key=True)
    recipient_email = db.Column(db.String(120), nullable=False, index=True)
    subject = db.Column(db.String(200), nullable=False)
    template_name = db.Column(db.String(100), nullable=False)

    # Status tracking
    status = db.Column(db.String(20), default='pending', index=True)  # pending, sent, failed
    sent_at = db.Column(db.DateTime)
    failed_at = db.Column(db.DateTime)
    error_message = db.Column(db.Text)
    retry_count = db.Column(db.Integer, default=0)

    # Notification details
    notification_type = db.Column(db.String(50), index=True)
    priority = db.Column(db.String(10), default='medium')  # low, medium, high, critical

    # Related objects
    related_stopping_id = db.Column(db.Integer, db.ForeignKey('stoppings.id'))
    sent_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    related_stopping = db.relationship('Stopping', backref='email_notifications')
    sent_by = db.relationship('User', backref='sent_emails')

    def __repr__(self):
        return f'<EmailNotification {self.subject} to {self.recipient_email}>'

    @property
    def is_sent(self):
        return self.status == 'sent'

    @property
    def is_failed(self):
        return self.status == 'failed'

    @property
    def can_retry(self):
        return self.status in ['pending', 'failed'] and self.retry_count < 3


class NotificationSettings(db.Model):
    """Kullanıcı email bildirim ayarları"""
    __tablename__ = 'notification_settings'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)

    # Email preferences - Boolean flags
    email_enabled = db.Column(db.Boolean, default=True)
    daily_report = db.Column(db.Boolean, default=True)
    weekly_report = db.Column(db.Boolean, default=False)  # Default off for weekly
    stopping_alerts = db.Column(db.Boolean, default=True)
    system_alerts = db.Column(db.Boolean, default=True)
    maintenance_reminders = db.Column(db.Boolean, default=True)

    # Alert thresholds
    stopping_duration_threshold = db.Column(db.Integer, default=60)  # minutes
    alert_frequency = db.Column(db.String(20), default='immediate')  # immediate, hourly, daily

    # Quiet hours (24-hour format)
    quiet_start_hour = db.Column(db.Integer, default=22)  # 22:00
    quiet_end_hour = db.Column(db.Integer, default=7)  # 07:00
    weekend_notifications = db.Column(db.Boolean, default=False)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship
    user = db.relationship('User', backref=db.backref('notification_settings', uselist=False))

    def __repr__(self):
        return f'<NotificationSettings for {self.user.username if self.user else "Unknown"}>'

    @property
    def is_quiet_time(self):
        """Check if current time is in quiet hours"""
        current_hour = datetime.now().hour

        if self.quiet_start_hour <= self.quiet_end_hour:
            # Same day: 08:00 to 20:00
            return not (self.quiet_end_hour <= current_hour < self.quiet_start_hour)
        else:
            # Overnight: 22:00 to 07:00
            return self.quiet_start_hour <= current_hour or current_hour < self.quiet_end_hour

    @classmethod
    def get_or_create_for_user(cls, user_id):
        """Get existing settings or create default ones"""
        settings = cls.query.filter_by(user_id=user_id).first()
        if not settings:
            settings = cls(user_id=user_id)
            db.session.add(settings)
            db.session.commit()
        return settings


# Database events - Otomatik hesaplamalar
from sqlalchemy import event


@event.listens_for(Stopping, 'before_insert')
@event.listens_for(Stopping, 'before_update')
def calculate_stopping_duration(mapper, connection, target):
    """Duruş eklenmeden/güncellenmeden önce süreyi hesapla"""
    target.calculate_duration()