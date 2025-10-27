#!/usr/bin/env python3
"""
14. GÜN: Data Analytics & Machine Learning
Veri üretici script - 1000'er örnek veri oluşturucu
"""

import os
import sys
from datetime import datetime, date, time, timedelta
import random
from app import create_app, db
from app.models import User, Unit, Location, Device, ShiftInfo, Stopping

# Türkçe isim listeleri
FIRST_NAMES = [
    'Ahmet', 'Mehmet', 'Ali', 'Mustafa', 'Hasan', 'Hüseyin', 'İbrahim', 'Osman', 'Yusuf', 'Murat',
    'Fatma', 'Ayşe', 'Emine', 'Hatice', 'Zeynep', 'Elif', 'Merve', 'Büşra', 'Esra', 'Selin',
    'Emre', 'Burak', 'Onur', 'Kerem', 'Berkay', 'Arda', 'Kaan', 'Deniz', 'Enes', 'Furkan',
    'Cansu', 'İrem', 'Gizem', 'Duygu', 'Pınar', 'Burcu', 'Neslihan', 'Sibel', 'Özlem', 'Didem'
]

LAST_NAMES = [
    'Yılmaz', 'Kaya', 'Demir', 'Çelik', 'Şahin', 'Yıldız', 'Yıldırım', 'Öztürk', 'Aydın', 'Özdemir',
    'Arslan', 'Doğan', 'Kılıç', 'Aslan', 'Çetin', 'Kara', 'Koç', 'Kurt', 'Özkan', 'Şimşek',
    'Polat', 'Erdoğan', 'Güneş', 'Koyuncu', 'Akın', 'Karaca', 'Korkmaz', 'Tekin', 'Uysal', 'Aktaş'
]

# Endüstriyel ünitler ve cihazları
INDUSTRIAL_UNITS = [
    {
        'code': 'KRE01', 'name': 'Kırma Eleme Ünitesi', 'task': 'Hammadde kırma ve eleme işlemleri',
        'locations': [
            'Birincil Kırıcı', 'İkincil Kırıcı', 'Tersiyer Kırıcı', 'Titreşimli Elek',
            'Bant Konveyör', 'Yıkama Ünitesi', 'Depolama Alanı'
        ]
    },
    {
        'code': 'KNC01', 'name': 'Konkasör Ünitesi', 'task': 'Taş ve agrega üretimi',
        'locations': [
            'Ana Konkasör', 'Yardımcı Konkasör', 'Eleme Sistemi', 'Yıkama Havuzu',
            'Stok Sahası', 'Yükleme İstasyonu'
        ]
    },
    {
        'code': 'TRN01', 'name': 'Taşıma Sistemi', 'task': 'Malzeme taşıma ve transfer',
        'locations': [
            'Ana Bant', 'Transfer Noktası 1', 'Transfer Noktası 2', 'Dağıtıcı Bant',
            'Yükleme Bandı', 'Boşaltma Bandı'
        ]
    },
    {
        'code': 'STO01', 'name': 'Stok Sahası', 'task': 'Hammadde ve ürün depolama',
        'locations': [
            'Hammadde Stok', 'Ürün Stok A', 'Ürün Stok B', 'Sevkiyat Alanı',
            'Kalite Kontrol', 'Numune Alma'
        ]
    },
    {
        'code': 'ENJ01', 'name': 'Enerji Ünitesi', 'task': 'Güç üretimi ve dağıtımı',
        'locations': [
            'Ana Jeneratör', 'Yedek Jeneratör', 'Dağıtım Panosu', 'UPS Sistemi',
            'Akü Odası', 'Kontrol Odası'
        ]
    }
]

DEVICE_TYPES = {
    'Kırıcı': ['Çeneli Kırıcı', 'Konik Kırıcı', 'Darbeli Kırıcı', 'VSI Kırıcı'],
    'Elek': ['Titreşimli Elek', 'Döner Elek', 'Sabit Elek', 'Yıkanmış Elek'],
    'Konveyör': ['Bant Konveyör', 'Zincirli Konveyör', 'Vidalı Konveyör', 'Pnömatik Konveyör'],
    'Pompa': ['Santrifüj Pompa', 'Dalgıç Pompa', 'Dişli Pompa', 'Pistonlu Pompa'],
    'Motor': ['AC Motor', 'DC Motor', 'Servo Motor', 'Step Motor'],
    'Kompresör': ['Vidalı Kompresör', 'Pistonlu Kompresör', 'Santrifüj Kompresör'],
    'Jeneratör': ['Dizel Jeneratör', 'Gaz Jeneratör', 'Benzinli Jeneratör']
}

MANUFACTURERS = [
    'Metso', 'Sandvik', 'Terex', 'Kleemann', 'Powerscreen', 'McCloskey',
    'ABB', 'Siemens', 'Schneider', 'TECO', 'WEG', 'Grundfos',
    'Atlas Copco', 'Ingersoll Rand', 'Gardner Denver', 'Kaeser'
]


def generate_sample_data():
    """1000'er örnek veri üret"""

    # Uygulama context'ini oluştur
    app = create_app()
    with app.app_context():
        print("🚀 Örnek veri üretimi başlıyor...")

        # Mevcut verileri temizle (isteğe bağlı)
        response = input("Mevcut verileri temizleyip yeniden oluşturmak ister misiniz? (y/N): ")
        if response.lower() == 'y':
            print("🧹 Mevcut veriler temizleniyor...")
            Stopping.query.delete()
            ShiftInfo.query.delete()
            Device.query.delete()
            Location.query.delete()
            Unit.query.delete()
            User.query.filter(User.username != 'admin').delete()
            db.session.commit()

        # 1. Kullanıcılar (50 adet)
        print("👥 Kullanıcılar oluşturuluyor...")
        users = []
        roles = ['operator', 'vardiya_mühendisi', 'admin']

        for i in range(50):
            first_name = random.choice(FIRST_NAMES)
            last_name = random.choice(LAST_NAMES)
            username = f"{first_name.lower()}.{last_name.lower()}{i}"

            user = User(
                username=username,
                role=random.choice(roles) if i > 5 else 'operator',  # İlk 5 admin/mühendis
                full_name=f"{first_name} {last_name}",
                email=f"{username}@company.com"
            )
            user.set_password('123456')
            db.session.add(user)
            users.append(user)

        db.session.flush()

        # 2. Üniteler (5 adet)
        print("🏭 Üniteler oluşturuluyor...")
        units = []
        for unit_data in INDUSTRIAL_UNITS:
            unit = Unit(
                code=unit_data['code'],
                name=unit_data['name'],
                task=unit_data['task']
            )
            db.session.add(unit)
            units.append((unit, unit_data['locations']))

        db.session.flush()

        # 3. Lokasyonlar (30+ adet)
        print("📍 Lokasyonlar oluşturuluyor...")
        all_locations = []
        for unit, location_names in units:
            for loc_name in location_names:
                location = Location(
                    unit_id=unit.id,
                    name=loc_name,
                    description=f"{unit.name} bünyesindeki {loc_name} lokasyonu"
                )
                db.session.add(location)
                all_locations.append((location, unit))

        db.session.flush()

        # 4. Cihazlar (200 adet)
        print("⚙️ Cihazlar oluşturuluyor...")
        devices = []
        for i in range(200):
            location, unit = random.choice(all_locations)
            device_category = random.choice(list(DEVICE_TYPES.keys()))
            device_type = random.choice(DEVICE_TYPES[device_category])

            device = Device(
                serial_number=f"DEV{i + 1:04d}",
                name=f"{device_type} #{i + 1}",
                unit_id=unit.id,
                location_id=location.id,
                model=f"Model-{random.randint(100, 999)}",
                manufacturer=random.choice(MANUFACTURERS),
                installation_date=date(2020, 1, 1) + timedelta(days=random.randint(0, 1400))
            )
            db.session.add(device)
            devices.append(device)

        db.session.flush()

        # 5. Vardiya Bilgileri (1000 adet - son 3 ay)
        print("📅 Vardiya bilgileri oluşturuluyor...")
        shifts = ['00:00-08:00', '08:00-16:00', '16:00-00:00']
        shift_infos = []

        start_date = date.today() - timedelta(days=90)
        supervisors = [f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}" for _ in range(20)]

        for i in range(1000):
            shift_date = start_date + timedelta(days=random.randint(0, 89))
            shift_time = random.choice(shifts)

            # Günde max 3 vardiya olabilir, tekrar kontrolü
            existing = ShiftInfo.query.filter_by(date=shift_date, shift=shift_time).first()
            if existing:
                continue

            tonnage = random.uniform(800, 1200)  # Günlük üretim
            target = tonnage + random.uniform(-100, 200)  # Hedef biraz farklı

            shift_info = ShiftInfo(
                date=shift_date,
                shift=shift_time,
                tonnage=tonnage,
                target_tonnage=target,
                shift_supervisor=random.choice(supervisors),
                notes=f"Vardiya {i + 1} - {'Normal üretim' if random.random() > 0.3 else 'Planlı bakım'}"
            )
            db.session.add(shift_info)
            shift_infos.append(shift_info)

        db.session.flush()

        # 6. Durdurmalar (2000 adet)
        print("⏱️ Durdurmalar oluşturuluyor...")
        stop_types = ['Bakım', 'Arıza']
        priorities = ['low', 'normal', 'high', 'critical']
        maintenance_reasons = [
            'Rutin bakım', 'Yağ değişimi', 'Filtre değişimi', 'Kalibrasyon',
            'Temizlik', 'İnceleme', 'Test çalışması', 'Ayar'
        ]
        breakdown_reasons = [
            'Motor arızası', 'Kayış kopması', 'Rulman hasarı', 'Elektrik kesintisi',
            'Hidrolik arıza', 'Titreşim', 'Aşırı ısınma', 'Tıkanma'
        ]

        stoppings = []
        for i in range(2000):
            # Tarih seçimi
            stop_date = start_date + timedelta(days=random.randint(0, 89))

            # Zaman aralığı
            start_hour = random.randint(6, 22)
            start_minute = random.randint(0, 59)
            duration_minutes = random.randint(15, 240)  # 15 dakika - 4 saat

            start_time_obj = time(start_hour, start_minute)
            end_time_obj = time((start_hour + duration_minutes // 60) % 24,
                                (start_minute + duration_minutes) % 60)

            stop_type = random.choice(stop_types)
            device = random.choice(devices)
            user = random.choice(users)

            # Vardiya bilgisi bul
            shift_time = get_shift_for_time(start_time_obj)
            shift_info = None
            for si in shift_infos:
                if si.date == stop_date and si.shift == shift_time:
                    shift_info = si
                    break

            # Yoksa oluştur
            if not shift_info:
                shift_info = ShiftInfo(
                    date=stop_date,
                    shift=shift_time,
                    tonnage=random.uniform(700, 1100)
                )
                db.session.add(shift_info)
                db.session.flush()
                shift_infos.append(shift_info)

            # Açıklama
            if stop_type == 'Bakım':
                description = random.choice(maintenance_reasons)
                work_done = f"{description} işlemi tamamlandı"
            else:
                description = random.choice(breakdown_reasons)
                work_done = f"{description} giderildi, sistem normale döndü"

            stopping = Stopping(
                stop_type=stop_type,
                date=stop_date,
                start_time=start_time_obj,
                end_time=end_time_obj,
                shift_id=shift_info.id,
                unit_id=device.unit_id,
                location_id=device.location_id,
                device_id=device.id,
                description=description,
                work_done=work_done,
                priority=random.choice(priorities),
                entered_by=user.id
            )
            db.session.add(stopping)
            stoppings.append(stopping)

        # Verileri kaydet
        try:
            db.session.commit()
            print("✅ Örnek veriler başarıyla oluşturuldu!")
            print(f"   👥 Kullanıcılar: {len(users)}")
            print(f"   🏭 Üniteler: {len(units)}")
            print(f"   📍 Lokasyonlar: {len(all_locations)}")
            print(f"   ⚙️ Cihazlar: {len(devices)}")
            print(f"   📅 Vardiya Bilgileri: {len(shift_infos)}")
            print(f"   ⏱️ Durdurmalar: {len(stoppings)}")

        except Exception as e:
            db.session.rollback()
            print(f"❌ Hata oluştu: {e}")


def get_shift_for_time(time_obj):
    """Saate göre vardiya belirle"""
    hour = time_obj.hour

    if 0 <= hour < 8:
        return '00:00-08:00'
    elif 8 <= hour < 16:
        return '08:00-16:00'
    else:
        return '16:00-00:00'


if __name__ == '__main__':
    generate_sample_data()