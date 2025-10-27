#!/usr/bin/env python3
"""
Vardiya Defteri Yönetim Sistemi
Uygulama başlatıcı dosyası
"""
import os
import sys
from flask_migrate import Migrate
from app import create_app, db
from app.models import User, Unit, Location, Device, ShiftInfo, Stopping

# Uygulamayı oluştur
app = create_app(os.getenv('FLASK_CONFIG') or 'default')
migrate = Migrate(app, db)


@app.shell_context_processor
def make_shell_context():
    """Flask shell için context - Modellerimizi shell'de kullanabilmek için"""
    return {
        'db': db,
        'User': User,
        'Unit': Unit,
        'Location': Location,
        'Device': Device,
        'ShiftInfo': ShiftInfo,
        'Stopping': Stopping
    }


def init_database():
    """Veritabanını initialize et"""
    with app.app_context():
        db.create_all()
        print("✅ Veritabanı tabloları oluşturuldu!")
        print(f"📁 Database konumu: {app.instance_path}/Vardiya.db")


def create_admin():
    """İlk admin kullanıcısını oluştur"""
    with app.app_context():
        # Zaten admin var mı kontrol et
        if User.query.filter_by(role='admin').first():
            print("⚠️  Admin kullanıcı zaten mevcut!")
            return

        admin = User(
            username='admin',
            role='admin',
            full_name='Sistem Yöneticisi',
            email='admin@example.com'
        )
        admin.set_password('admin123')

        db.session.add(admin)
        db.session.commit()

        print("✅ Admin kullanıcı oluşturuldu!")
        print("   Username: admin")
        print("   Password: admin123")


def seed_database():
    """Test verileri ekle"""
    with app.app_context():
        # Örnek birim
        unit1 = Unit(code='UN01', name='Kırma Eleme', task='Hammadde işleme')
        db.session.add(unit1)

        # Örnek lokasyon
        location1 = Location(unit=unit1, name='Birincil Kırıcı', description='Ana kırma ünitesi')
        db.session.add(location1)

        # Örnek cihaz
        device1 = Device(
            serial_number='DEV001',
            name='Çeneli Kırıcı #1',
            unit=unit1,
            location=location1,
            manufacturer='ABC Makina'
        )
        db.session.add(device1)

        # Örnek kullanıcılar
        engineer = User(
            username='engineer1',
            role='vardiya_mühendisi',
            full_name='Mehmet Yılmaz',
            email='mehmet@example.com'
        )
        engineer.set_password('123456')
        db.session.add(engineer)

        operator = User(
            username='operator1',
            role='operator',
            full_name='Ayşe Demir',
            email='ayse@example.com'
        )
        operator.set_password('123456')
        db.session.add(operator)

        db.session.commit()
        print("✅ Test verileri eklendi!")

        # Kontrol
        print(f"👥 Toplam kullanıcı: {User.query.count()}")
        print(f"🏭 Toplam birim: {Unit.query.count()}")
        print(f"📍 Toplam lokasyon: {Location.query.count()}")
        print(f"⚙️ Toplam cihaz: {Device.query.count()}")


def show_users():
    """Kullanıcıları listele"""
    with app.app_context():
        users = User.query.all()
        print("👥 Kullanıcı Listesi:")
        for user in users:
            print(f"  - {user.username} | {user.full_name} | {user.role}")


# Flask CLI commands (Flask komutu ile kullanım için)
@app.cli.command()
def init_db():
    """Veritabanını initialize et"""
    init_database()


@app.cli.command()
def create_admin_user():
    """İlk admin kullanıcısını oluştur"""
    create_admin()


@app.cli.command()
def seed_data():
    """Test verileri ekle"""
    seed_database()


@app.cli.command()
def list_users():
    """Kullanıcıları listele"""
    show_users()


if __name__ == '__main__':
    # Komut satırı argümanlarını kontrol et
    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == 'init-db':
            init_database()
        elif command == 'create-admin':
            create_admin()
        elif command == 'seed-data':
            seed_database()
        elif command == 'list-users':
            show_users()
        elif command == 'setup':
            # Tam kurulum
            print("🚀 Sistem kurulumu başlıyor...")
            init_database()
            create_admin()
            seed_database()
            print("🎉 Kurulum tamamlandı! Artık uygulamayı başlatabilirsiniz.")
        else:
            print("❌ Bilinmeyen komut!")
            print("Kullanılabilir komutlar:")
            print("  python run.py init-db")
            print("  python run.py create-admin")
            print("  python run.py seed-data")
            print("  python run.py list-users")
            print("  python run.py setup  (tüm kurulum)")
    else:
        # Web uygulamasını başlat
        app.run(debug=True, host='0.0.0.0', port=5000)