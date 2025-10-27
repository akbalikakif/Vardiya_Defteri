# config.py - Original working version before 13th day changes
import os
from datetime import timedelta


class Config:
    """Temel konfigürasyon sınıfı"""

    # Flask temel ayarları
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-for-staj-projesi-2024'

    # Veritabanı ayarları
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///Vardiya.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session ayarları
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)  # 8 saatlik vardiya süresi

    # Mail ayarları - .env dosyasından okunacak
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.gmail.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USE_SSL = os.environ.get('MAIL_USE_SSL', 'false').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or os.environ.get('MAIL_USERNAME')

    # Email gönderim ayarları
    MAIL_SUPPRESS_SEND = os.environ.get('MAIL_SUPPRESS_SEND', 'false').lower() in ['true', 'on', '1']
    MAIL_DEBUG = os.environ.get('MAIL_DEBUG', 'false').lower() in ['true', 'on', '1']
    MAIL_ASCII_ATTACHMENTS = False

    # Upload ayarları
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    UPLOAD_FOLDER = 'uploads'

    # Backup ayarları
    BACKUP_FOLDER = 'backups'
    MAX_BACKUP_FILES = 10  # Son 10 backup'ı sakla

    # Performance monitoring
    SLOW_QUERY_THRESHOLD = 2.0  # 2 saniyeden uzun sorgular loglanır
    ENABLE_QUERY_LOGGING = os.environ.get('ENABLE_QUERY_LOGGING', 'false').lower() == 'true'

    # Sayfalama
    POSTS_PER_PAGE = 20

    # Timezone
    TIMEZONE = 'Europe/Istanbul'

    # Proje bilgileri
    PROJECT_NAME = "Vardiya Defteri Yönetim Sistemi"
    PROJECT_VERSION = "1.1.0"  # Email entegrasyonu eklendi
    DEVELOPER = "Stajyer Geliştirici"

    # PDF Reports ayarları
    PDF_LOGO_PATH = 'static/images/logo.png'  # Şirket logosu
    PDF_COMPANY_NAME = "Şirket Adı"
    PDF_COMPANY_ADDRESS = "Şirket Adresi"

    # Email Templates
    EMAIL_TEMPLATES_FOLDER = 'templates/email'


class DevelopmentConfig(Config):
    """Geliştirme ortamı konfigürasyonu"""
    DEBUG = True
    SQLALCHEMY_ECHO = False  # SQL sorgu logları
    MAIL_DEBUG = True
    ENABLE_QUERY_LOGGING = True


class ProductionConfig(Config):
    """Üretim ortamı konfigürasyonu"""
    DEBUG = False
    SQLALCHEMY_ECHO = False
    MAIL_DEBUG = False
    ENABLE_QUERY_LOGGING = False

    # Production güvenlik ayarları
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

    # Production database
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.abspath(os.path.dirname(__file__)), 'production.db')


class TestingConfig(Config):
    """Test ortamı konfigürasyonu"""
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'  # Memory database for tests
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAIL_SUPPRESS_SEND = True
    WTF_CSRF_ENABLED = False


# Konfigürasyon mapping
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}