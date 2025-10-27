# app/__init__.py - Original working version before 13th day changes
from flask import Flask, render_template, g
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_mail import Mail
from config import config

# Extensions
db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
mail = Mail()


def create_app(config_name='default'):
    """Flask uygulaması oluştur (Application Factory Pattern)"""

    app = Flask(__name__, template_folder='../templates')
    app.config.from_object(config[config_name])

    # Extensions'ları initialize et
    db.init_app(app)
    migrate.init_app(app, db)
    mail.init_app(app)

    # Login manager ayarları
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Bu sayfaya erişmek için giriş yapmanız gerekiyor.'
    login_manager.login_message_category = 'info'

    # Email service initialize et
    try:
        from app.services.email_service import email_service
        email_service.init_app(app, mail)
    except ImportError:
        pass  # Email service optional

    # Performance monitoring setup
    if app.config.get('ENABLE_QUERY_LOGGING', False):
        try:
            from app.utils.performance import PerformanceMonitor
            PerformanceMonitor.setup_db_monitoring()

            @app.before_request
            def before_request():
                g.request_start_time = __import__('time').time()

            @app.after_request
            def after_request(response):
                # Calculate request time
                request_time = __import__('time').time() - g.request_start_time

                # Log slow requests
                if request_time > 2.0:  # 2 second threshold
                    app.logger.warning(f'Slow request: {request_time:.3f}s - {request.endpoint}')

                # Add performance headers (development only)
                if app.debug:
                    response.headers['X-Response-Time'] = f'{request_time:.3f}s'

                    # Add query count if available
                    slow_queries = getattr(g, 'slow_queries', [])
                    if slow_queries:
                        response.headers['X-Slow-Queries'] = str(len(slow_queries))

                return response
        except ImportError:
            pass  # Performance monitoring optional

    # Blueprints'leri kaydet
    from app.main import bp as main_bp
    app.register_blueprint(main_bp)

    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.admin import bp as admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    # Context processors ve template globals
    @app.context_processor
    def inject_config():
        return {
            'PROJECT_NAME': app.config.get('PROJECT_NAME', 'Vardiya Defteri'),
            'PROJECT_VERSION': app.config.get('PROJECT_VERSION', '1.0')
        }

    @app.template_global()
    def csrf_token():
        try:
            from flask_wtf.csrf import generate_csrf
            return generate_csrf()
        except ImportError:
            return ''

    return app

# Models'i import et
from app import models