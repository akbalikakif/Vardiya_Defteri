#!/usr/bin/env python3
"""
14. GÜN: Örnek Veri Üreticisi
1000'er örnek veri oluşturur
"""

import os
import sys
from datetime import datetime, date, time, timedelta
import random

# Flask app context için
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def generate_sample_data():
    """1000'er örnek veri üret"""
    from app import create_app, db
    from app.models import User, Unit, Location, Device, ShiftInfo, Stopping

    app = create_app()
    with app.app_context():
        print("🚀 Örnek veri üretimi başlıyor...")

        # Admin kullanıcı kontrolü
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            print("❌ Admin kullanıcısı bulunamadı! Önce 'python run.py' ile admin oluşturun.")
            return

        # Örnek veri sayıları
        units_count = 5
        locations_per_unit = 4
        devices_per_location = 10
        shifts_count = 200
        stoppings_count = 1000

        print(f"📊 Oluşturulacak veriler:")
        print(f"   🏭 Üniteler: {units_count}")
        print(f"   📍 Lokasyonlar: {units_count * locations_per_unit}")
        print(f"   ⚙️  Cihazlar: {units_count * locations_per_unit * devices_per_location}")
        print(f"   📅 Vardiyalar: {shifts_count}")
        print(f"   ⏱️  Durdurmalar: {stoppings_count}")

        # 1. Üniteler
        print("🏭 Üniteler oluşturuluyor...")
        units = []
        for i in range(units_count):
            unit = Unit(
                code=f'UN{i+1:02d}',
                name=f'Üretim Ünitesi {i+1}',
                task=f'Üretim görevi {i+1}'
            )
            db.session.add(unit)
            units.append(unit)

        db.session.flush()

        # 2. Lokasyonlar
        print("📍 Lokasyonlar oluşturuluyor...")
        locations = []
        for unit in units:
            for j in range(locations_per_unit):
                location = Location(
                    unit_id=unit.id,
                    name=f'Lokasyon {unit.code}-{j+1}',
                    description=f'{unit.name} içindeki lokasyon {j+1}'
                )
                db.session.add(location)
                locations.append(location)

        db.session.flush()

        # 3. Cihazlar
        print("⚙️ Cihazlar oluşturuluyor...")
        devices = []
        device_types = ['Kırıcı', 'Elek', 'Konveyör', 'Pompa', 'Motor']
        manufacturers = ['Siemens', 'ABB', 'Schneider', 'WEG', 'Grundfos']

        for i, location in enumerate(locations):
            for k in range(devices_per_location):
                device = Device(
                    serial_number=f'DEV{i*devices_per_location+k+1:04d}',
                    name=f'{random.choice(device_types)} #{k+1}',
                    unit_id=location.unit_id,
                    location_id=location.id,
                    manufacturer=random.choice(manufacturers),
                    installation_date=date(2020, 1, 1) + timedelta(days=random.randint(0, 1000))
                )
                db.session.add(device)
                devices.append(device)

        db.session.flush()

        # 4. Vardiya bilgileri
        print("📅 Vardiya bilgileri oluşturuluyor...")
        shifts = ['00:00-08:00', '08:00-16:00', '16:00-00:00']
        shift_infos = []

        for i in range(shifts_count):
            shift_date = date.today() - timedelta(days=random.randint(1, 90))
            shift_time = random.choice(shifts)

            # Tekrar kontrolü (basit)
            existing = ShiftInfo.query.filter_by(date=shift_date, shift=shift_time).first()
            if existing:
                shift_infos.append(existing)
                continue

            shift_info = ShiftInfo(
                date=shift_date,
                shift=shift_time,
                tonnage=random.uniform(800, 1200),
                target_tonnage=random.uniform(900, 1300),
                shift_supervisor=f'Vardiya Amiri {random.randint(1, 10)}'
            )
            db.session.add(shift_info)
            shift_infos.append(shift_info)

        db.session.flush()

        # 5. Durdurmalar
        print("⏱️ Durdurmalar oluşturuluyor...")
        stop_types = ['Bakım', 'Arıza']
        priorities = ['low', 'normal', 'high', 'critical']

        for i in range(stoppings_count):
            # Rastgele tarih ve saat
            stop_date = date.today() - timedelta(days=random.randint(1, 90))
            start_hour = random.randint(6, 22)
            start_minute = random.randint(0, 59)
            duration_minutes = random.randint(15, 240)

            start_time_obj = time(start_hour, start_minute)
            end_hour = (start_hour + duration_minutes // 60) % 24
            end_minute = (start_minute + duration_minutes) % 60
            end_time_obj = time(end_hour, end_minute)

            # Rastgele cihaz ve vardiya
            device = random.choice(devices)
            shift_info = random.choice(shift_infos)

            stopping = Stopping(
                stop_type=random.choice(stop_types),
                date=stop_date,
                start_time=start_time_obj,
                end_time=end_time_obj,
                shift_id=shift_info.id,
                unit_id=device.unit_id,
                location_id=device.location_id,
                device_id=device.id,
                description=f'{"Rutin bakım" if random.random() > 0.5 else "Sistem arızası"}',
                work_done='İşlem tamamlandı',
                priority=random.choice(priorities),
                entered_by=admin.id
            )
            db.session.add(stopping)

        # Verileri kaydet
        try:
            db.session.commit()
            print("\n✅ Örnek veriler başarıyla oluşturuldu!")
            print(f"   🏭 Üniteler: {len(units)}")
            print(f"   📍 Lokasyonlar: {len(locations)}")
            print(f"   ⚙️  Cihazlar: {len(devices)}")
            print(f"   📅 Vardiyalar: {len(shift_infos)}")
            print(f"   ⏱️  Durdurmalar: {stoppings_count}")
            print("\n🎯 Artık ML modellerini eğitebilirsiniz!")

        except Exception as e:
            db.session.rollback()
            print(f"❌ Hata oluştu: {e}")


if __name__ == '__main__':
    generate_sample_data()
