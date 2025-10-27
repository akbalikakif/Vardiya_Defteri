from flask import render_template, redirect, url_for, flash, request, jsonify, send_file
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from app import db
from app.admin import bp
from app.services.ml_analytics_service import MLAnalyticsService, format_duration
from app.models import Unit, Location, Device, ShiftInfo, Stopping,User
from app.forms import UnitForm, LocationForm, DeviceForm, ShiftForm, StoppingForm
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.lib.formatters import DecimalFormatter
import matplotlib
matplotlib.use('Agg')  # Backend for server environment
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import base64
import tempfile
import os
from app.services.pdf_service import PDFReportService
from datetime import datetime, timedelta, date
from sqlalchemy import and_, or_
from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.admin import bp
from app import db
from app.models import EmailNotification, NotificationSettings, User, Stopping
from app.services.email_service import email_service



# Excel operations
import io
import openpyxl
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils.dataframe import dataframe_to_rows
import pandas as pd


@bp.before_request
def require_admin():
    """Admin blueprint'e sadece admin ve mühendisler erişebilir"""
    if not current_user.is_authenticated or not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.show_stoppings'))


# ====================
# DURUŞ YÖNETİMİ
# ====================

@bp.route('/add-stopping', methods=['GET', 'POST'])
@login_required
def add_stopping():
    """Duruş ekleme sayfası"""
    form = StoppingForm()

    if form.validate_on_submit():
        try:
            # Vardiya bilgisini bul veya oluştur
            shift_time = get_shift_for_time(form.start_time.data)
            shift_info = ShiftInfo.query.filter_by(
                date=form.date.data,
                shift=shift_time
            ).first()

            if not shift_info:
                # Eğer vardiya yoksa varsayılan oluştur
                shift_info = ShiftInfo(
                    date=form.date.data,
                    shift=shift_time,
                    tonnage=0.0
                )
                db.session.add(shift_info)
                db.session.flush()  # ID'yi almak için

            # Duruş kaydı oluştur
            stopping = Stopping(
                stop_type=form.stop_type.data,
                date=form.date.data,
                start_time=form.start_time.data,
                end_time=form.end_time.data,
                shift_id=shift_info.id,
                unit_id=form.unit_id.data if form.unit_id.data else None,
                location_id=form.location_id.data if form.location_id.data else None,
                device_id=form.device_id.data if form.device_id.data else None,
                description=form.description.data,
                work_done=form.work_done.data,
                priority=form.priority.data,
                entered_by=current_user.id
            )

            db.session.add(stopping)
            db.session.commit()

            flash(f'{form.stop_type.data} duruşu başarıyla kaydedildi!', 'success')
            return redirect(url_for('main.show_stoppings'))

        except Exception as e:
            db.session.rollback()
            flash(f'Duruş kaydedilirken hata oluştu: {str(e)}', 'error')

    return render_template('admin/add_stopping.html',
                           title='Duruş Ekle',
                           form=form)


# ====================
# BİRİM YÖNETİMİ
# ====================

@bp.route('/add-unit', methods=['GET', 'POST'])
@login_required
def add_unit():
    """Birim ekleme sayfası"""
    form = UnitForm()

    if form.validate_on_submit():
        try:
            unit = Unit(
                code=form.code.data.upper(),
                name=form.name.data,
                task=form.task.data
            )

            db.session.add(unit)
            db.session.commit()

            flash(f'Birim "{unit.code} - {unit.name}" başarıyla eklendi!', 'success')
            return redirect(url_for('main.dashboard'))

        except Exception as e:
            db.session.rollback()
            flash(f'Birim eklenirken hata oluştu: {str(e)}', 'error')

    return render_template('admin/add_unit.html',
                           title='Birim Ekle',
                           form=form)


@bp.route('/list-units')
@login_required
def list_units():
    """Birim listesi"""
    page = request.args.get('page', 1, type=int)
    per_page = 20  # Sayfa başına 20 kayıt
    units = Unit.query.order_by(Unit.code).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return render_template('admin/list_units.html',
                           title='Birim Listesi',
                           units=units)


@bp.route('/edit-unit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_unit(id):
    """Birim düzenleme"""
    unit = Unit.query.get_or_404(id)
    form = UnitForm(unit=unit, obj=unit)

    if form.validate_on_submit():
        try:
            unit.code = form.code.data.upper()
            unit.name = form.name.data
            unit.task = form.task.data

            db.session.commit()

            flash(f'Birim "{unit.code}" başarıyla güncellendi!', 'success')
            return redirect(url_for('admin.list_units'))

        except Exception as e:
            db.session.rollback()
            flash(f'Birim güncellenirken hata oluştu: {str(e)}', 'error')

    return render_template('admin/edit_unit.html',
                           title='Birim Düzenle',
                           form=form,
                           unit=unit)


@bp.route('/delete-unit/<int:id>', methods=['POST'])
@login_required
def delete_unit(id):
    """Birim silme (soft delete)"""
    unit = Unit.query.get_or_404(id)

    try:
        unit.is_active = False
        db.session.commit()

        flash(f'Birim "{unit.code}" başarıyla deaktive edildi!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Birim silinirken hata oluştu: {str(e)}', 'error')

    return redirect(url_for('admin.list_units'))


# ====================
# LOKASYON YÖNETİMİ
# ====================

@bp.route('/add-location', methods=['GET', 'POST'])
@login_required
def add_location():
    """Lokasyon ekleme sayfası"""
    form = LocationForm()

    if form.validate_on_submit():
        try:
            location = Location(
                unit_id=form.unit_id.data,
                name=form.name.data,
                description=form.description.data
            )

            db.session.add(location)
            db.session.commit()

            flash(f'Lokasyon "{location.name}" başarıyla eklendi!', 'success')
            return redirect(url_for('admin.list_locations'))

        except Exception as e:
            db.session.rollback()
            flash(f'Lokasyon eklenirken hata oluştu: {str(e)}', 'error')

    return render_template('admin/add_location.html',
                           title='Lokasyon Ekle',
                           form=form)


@bp.route('/list-locations')
@login_required
def list_locations():
    """Lokasyon listesi"""
    page = request.args.get('page', 1, type=int)
    per_page = 20  # Sayfa başına 20 kayıt
    locations = Location.query.join(Unit).filter(Location.is_active == True).order_by(Unit.code, Location.name).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return render_template('admin/list_locations.html',
                           title='Lokasyon Listesi',
                           locations=locations)


# ====================
# CİHAZ YÖNETİMİ
# ====================

@bp.route('/add-device', methods=['GET', 'POST'])
@login_required
def add_device():
    """Cihaz ekleme sayfası"""
    form = DeviceForm()

    if form.validate_on_submit():
        try:
            device = Device(
                serial_number=form.serial_number.data.upper(),
                name=form.name.data,
                unit_id=form.unit_id.data,
                location_id=form.location_id.data,
                model=form.model.data,
                manufacturer=form.manufacturer.data,
                installation_date=form.installation_date.data
            )

            db.session.add(device)
            db.session.commit()

            flash(f'Cihaz "{device.name}" başarıyla eklendi!', 'success')
            return redirect(url_for('admin.list_devices'))

        except Exception as e:
            db.session.rollback()
            flash(f'Cihaz eklenirken hata oluştu: {str(e)}', 'error')

    return render_template('admin/add_device.html',
                           title='Cihaz Ekle',
                           form=form)


@bp.route('/list-devices')
@login_required
def list_devices():
    """Cihaz listesi"""
    page = request.args.get('page', 1, type=int)
    per_page = 20  # Sayfa başına 20 kayıt
    devices = Device.query.join(Unit).order_by(Unit.code, Device.name).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return render_template('admin/list_devices.html',
                           title='Cihaz Listesi',
                           devices=devices)


# ====================
# VARDİYA YÖNETİMİ
# ====================

@bp.route('/add-shift', methods=['GET', 'POST'])
@login_required
def add_shift():
    """Vardiya ekleme sayfası"""
    form = ShiftForm()

    if form.validate_on_submit():
        try:
            shift = ShiftInfo(
                date=form.date.data,
                shift=form.shift.data,
                tonnage=form.tonnage.data,
                target_tonnage=form.target_tonnage.data,
                shift_supervisor=form.shift_supervisor.data,
                notes=form.notes.data
            )

            db.session.add(shift)
            db.session.commit()

            flash(f'Vardiya bilgisi başarıyla kaydedildi!', 'success')
            return redirect(url_for('main.show_stoppings'))

        except Exception as e:
            db.session.rollback()
            flash(f'Vardiya kaydedilirken hata oluştu: {str(e)}', 'error')

    return render_template('admin/add_shift.html',
                           title='Vardiya Ekle',
                           form=form)


# ====================
# EXCEL EXPORT/IMPORT
# ====================

@bp.route('/export/stoppings')
@login_required
def export_stoppings():
    """Duruş kayıtlarını Excel'e export et"""
    try:
        # Query parameters'ları al
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        stop_type = request.args.get('stop_type')
        shift = request.args.get('shift')

        # Base query
        query = Stopping.query

        # Filters uygula
        if start_date:
            query = query.filter(Stopping.date >= datetime.strptime(start_date, '%Y-%m-%d').date())
        if end_date:
            query = query.filter(Stopping.date <= datetime.strptime(end_date, '%Y-%m-%d').date())
        if stop_type:
            query = query.filter(Stopping.stop_type == stop_type)
        if shift:
            query = query.join(ShiftInfo).filter(ShiftInfo.shift == shift)

        # Order by date desc
        stoppings = query.order_by(Stopping.date.desc()).all()

        # Excel workbook oluştur
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Duruş Kayıtları"

        # Header styling
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")

        # Headers
        headers = [
            "Tarih", "Vardiya", "Duruş Türü", "Başlangıç", "Bitiş", "Süre (dk)",
            "Birim", "Lokasyon", "Cihaz", "Açıklama", "Yapılan İş",
            "Öncelik", "Kaydeden", "Kayıt Tarihi"
        ]

        # Header row'u ekle
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment

        # Data rows
        for row, stopping in enumerate(stoppings, 2):
            ws.cell(row=row, column=1, value=stopping.date.strftime('%d.%m.%Y'))
            ws.cell(row=row, column=2, value=stopping.shift_info.shift if stopping.shift_info else '-')
            ws.cell(row=row, column=3, value=stopping.stop_type)
            ws.cell(row=row, column=4, value=stopping.start_time.strftime('%H:%M'))
            ws.cell(row=row, column=5, value=stopping.end_time.strftime('%H:%M'))
            ws.cell(row=row, column=6, value=stopping.duration or 0)
            ws.cell(row=row, column=7, value=stopping.unit.name if stopping.unit else '-')
            ws.cell(row=row, column=8, value=stopping.location.name if stopping.location else '-')
            ws.cell(row=row, column=9, value=stopping.device.name if stopping.device else '-')
            ws.cell(row=row, column=10, value=stopping.description or '-')
            ws.cell(row=row, column=11, value=stopping.work_done or '-')
            ws.cell(row=row, column=12, value=stopping.priority)
            ws.cell(row=row, column=13, value=stopping.entered_by_user.full_name)
            ws.cell(row=row, column=14, value=stopping.created_at.strftime('%d.%m.%Y %H:%M'))

        # Column width auto-adjust
        for col in ws.columns:
            max_length = 0
            column = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)  # Max 50 characters
            ws.column_dimensions[column].width = adjusted_width

        # Summary sheet ekle
        summary_ws = wb.create_sheet("Özet")

        # Summary data hazırla
        total_stoppings = len(stoppings)
        bakim_count = len([s for s in stoppings if s.stop_type == 'Bakım'])
        ariza_count = len([s for s in stoppings if s.stop_type == 'Arıza'])
        total_duration = sum([s.duration or 0 for s in stoppings])

        summary_data = [
            ["Rapor Bilgileri", ""],
            ["Rapor Tarihi", datetime.now().strftime('%d.%m.%Y %H:%M')],
            ["Rapor Oluşturan", current_user.full_name],
            ["", ""],
            ["İstatistikler", ""],
            ["Toplam Duruş", total_stoppings],
            ["Bakım Duruşları", bakim_count],
            ["Arıza Duruşları", ariza_count],
            ["Toplam Süre (dk)", total_duration],
            ["Toplam Süre (saat)", f"{total_duration // 60}:{total_duration % 60:02d}"],
        ]

        # Summary data'yı yaz
        for row, (label, value) in enumerate(summary_data, 1):
            summary_ws.cell(row=row, column=1, value=label).font = Font(bold=True)
            summary_ws.cell(row=row, column=2, value=value)

        # Column widths
        summary_ws.column_dimensions['A'].width = 20
        summary_ws.column_dimensions['B'].width = 20

        # Memory'de Excel dosyasını oluştur
        excel_file = io.BytesIO()
        wb.save(excel_file)
        excel_file.seek(0)

        # Filename oluştur
        today = datetime.now().strftime('%Y%m%d_%H%M')
        filename = f"durus_kayitlari_{today}.xlsx"

        return send_file(
            excel_file,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        flash(f'Excel export hatası: {str(e)}', 'error')
        return redirect(url_for('main.reports'))


@bp.route('/export/template')
@login_required
def export_template():
    """Duruş import template Excel dosyası"""
    try:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Import Template"

        # Header styling
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="27AE60", end_color="27AE60", fill_type="solid")

        # Template headers
        headers = [
            "tarih", "durus_turu", "baslangic_saati", "bitis_saati",
            "birim_kodu", "lokasyon_adi", "cihaz_seri", "aciklama", "yapilan_is", "oncelik"
        ]

        # Header row
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill

        # Example row
        example_data = [
            "2024-08-25", "Bakım", "10:00", "12:30",
            "UN01", "Birincil Kırıcı", "DEV001", "Rutin bakım", "Yağ değişimi", "normal"
        ]

        for col, value in enumerate(example_data, 1):
            ws.cell(row=2, column=col, value=value)

        # Instructions sheet
        instr_ws = wb.create_sheet("Talimatlar")
        instructions = [
            ["Excel Import Talimatları", ""],
            ["", ""],
            ["Tarih Formatı:", "YYYY-MM-DD (örn: 2024-08-25)"],
            ["Saat Formatı:", "HH:MM (örn: 10:30)"],
            ["Duruş Türü:", "Bakım veya Arıza"],
            ["Öncelik:", "low, normal, high, critical"],
            ["", ""],
            ["Dikkat Edilecekler:", ""],
            ["- Birim kodu sistemde kayıtlı olmalı", ""],
            ["- Lokasyon adı birime ait olmalı", ""],
            ["- Cihaz seri numarası sistemde kayıtlı olmalı", ""],
            ["- Bitiş saati başlangıçtan sonra olmalı", ""],
        ]

        for row, (instruction, detail) in enumerate(instructions, 1):
            instr_ws.cell(row=row, column=1, value=instruction).font = Font(bold=True)
            instr_ws.cell(row=row, column=2, value=detail)

        # Column widths
        for ws_sheet in wb.worksheets:
            for col in ws_sheet.columns:
                max_length = 0
                column = col[0].column_letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 30)
                ws_sheet.column_dimensions[column].width = adjusted_width

        # Memory'de dosyayı oluştur
        excel_file = io.BytesIO()
        wb.save(excel_file)
        excel_file.seek(0)

        return send_file(
            excel_file,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name="durus_import_template.xlsx"
        )

    except Exception as e:
        flash(f'Template oluşturma hatası: {str(e)}', 'error')
        return redirect(url_for('main.dashboard'))


@bp.route('/import/stoppings', methods=['POST'])
@login_required
def import_stoppings():
    """Excel'den duruş kayıtlarını import et"""
    try:
        # File upload kontrolü
        if 'file' not in request.files:
            return jsonify({'success': False, 'error': 'Dosya seçilmedi'})

        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'error': 'Dosya seçilmedi'})

        if not file.filename.lower().endswith(('.xlsx', '.xls')):
            return jsonify({'success': False, 'error': 'Sadece Excel dosyaları (.xlsx, .xls) kabul edilir'})

        # Excel dosyasını oku
        try:
            df = pd.read_excel(file)
        except Exception as e:
            return jsonify({'success': False, 'error': f'Excel dosyası okunamadı: {str(e)}'})

        # Required columns kontrolü
        required_columns = ['tarih', 'durus_turu', 'baslangic_saati', 'bitis_saati']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            return jsonify({
                'success': False,
                'error': f'Eksik sütunlar: {", ".join(missing_columns)}'
            })

        # Import statistics
        success_count = 0
        error_count = 0
        errors = []

        # Her satırı işle
        for index, row in df.iterrows():
            try:
                # Validate required fields
                if pd.isna(row['tarih']) or pd.isna(row['durus_turu']):
                    errors.append(f'Satır {index + 2}: Tarih ve duruş türü zorunlu')
                    error_count += 1
                    continue

                # Date parsing
                if isinstance(row['tarih'], str):
                    import_date = datetime.strptime(row['tarih'], '%Y-%m-%d').date()
                else:
                    import_date = row['tarih'].date()

                # Time parsing
                def parse_time(time_value):
                    if pd.isna(time_value):
                        return None
                    if isinstance(time_value, str):
                        return datetime.strptime(time_value, '%H:%M').time()
                    elif hasattr(time_value, 'time'):
                        return time_value.time()
                    return time_value

                start_time = parse_time(row['baslangic_saati'])
                end_time = parse_time(row['bitis_saati'])

                if not start_time or not end_time:
                    errors.append(f'Satır {index + 2}: Geçersiz saat formatı')
                    error_count += 1
                    continue

                # Duruş türü validation
                stop_type = str(row['durus_turu']).strip()
                if stop_type not in ['Bakım', 'Arıza']:
                    errors.append(f'Satır {index + 2}: Duruş türü "Bakım" veya "Arıza" olmalı')
                    error_count += 1
                    continue

                # Unit, Location, Device lookup (optional)
                unit_id = None
                location_id = None
                device_id = None

                # Birim kodu varsa bul
                if not pd.isna(row.get('birim_kodu')):
                    unit = Unit.query.filter_by(code=str(row['birim_kodu']).strip().upper()).first()
                    if unit:
                        unit_id = unit.id
                    else:
                        errors.append(f'Satır {index + 2}: Birim kodu "{row["birim_kodu"]}" bulunamadı')

                # Lokasyon adı varsa bul
                if not pd.isna(row.get('lokasyon_adi')) and unit_id:
                    location = Location.query.filter_by(
                        name=str(row['lokasyon_adi']).strip(),
                        unit_id=unit_id
                    ).first()
                    if location:
                        location_id = location.id

                # Cihaz seri varsa bul
                if not pd.isna(row.get('cihaz_seri')):
                    device = Device.query.filter_by(
                        serial_number=str(row['cihaz_seri']).strip().upper()
                    ).first()
                    if device:
                        device_id = device.id

                # Vardiya bilgisi oluştur/bul
                shift_time = get_shift_for_time(start_time)
                shift_info = ShiftInfo.query.filter_by(
                    date=import_date,
                    shift=shift_time
                ).first()

                if not shift_info:
                    shift_info = ShiftInfo(
                        date=import_date,
                        shift=shift_time,
                        tonnage=0.0
                    )
                    db.session.add(shift_info)
                    db.session.flush()

                # Öncelik değeri
                priority = 'normal'
                if not pd.isna(row.get('oncelik')):
                    priority_val = str(row['oncelik']).strip().lower()
                    if priority_val in ['low', 'normal', 'high', 'critical']:
                        priority = priority_val

                # Duruş kaydı oluştur
                stopping = Stopping(
                    stop_type=stop_type,
                    date=import_date,
                    start_time=start_time,
                    end_time=end_time,
                    shift_id=shift_info.id,
                    unit_id=unit_id,
                    location_id=location_id,
                    device_id=device_id,
                    description=str(row.get('aciklama', '')).strip() or None,
                    work_done=str(row.get('yapilan_is', '')).strip() or None,
                    priority=priority,
                    entered_by=current_user.id
                )

                db.session.add(stopping)
                success_count += 1

            except Exception as e:
                errors.append(f'Satır {index + 2}: {str(e)}')
                error_count += 1

        # Database'e kaydet
        if success_count > 0:
            try:
                db.session.commit()
                message = f'{success_count} kayıt başarıyla içe aktarıldı.'
                if error_count > 0:
                    message += f' {error_count} kayıt hatalı.'

                return jsonify({
                    'success': True,
                    'message': message,
                    'details': {
                        'success_count': success_count,
                        'error_count': error_count,
                        'errors': errors[:10]  # İlk 10 hatayı göster
                    }
                })
            except Exception as e:
                db.session.rollback()
                return jsonify({'success': False, 'error': f'Veritabanı hatası: {str(e)}'})
        else:
            db.session.rollback()
            return jsonify({
                'success': False,
                'error': 'Hiçbir kayıt içe aktarılamadı',
                'details': {'errors': errors}
            })

    except Exception as e:
        return jsonify({'success': False, 'error': f'Import hatası: {str(e)}'})


# ====================
# AJAX ENDPOİNTLERİ
# ====================

@bp.route('/api/locations-by-unit/<int:unit_id>')
@login_required
def api_locations_by_unit(unit_id):
    """AJAX: Birime göre lokasyonları getir"""
    locations = Location.query.filter_by(
        unit_id=unit_id,
        is_active=True
    ).order_by(Location.name).all()

    return jsonify([{
        'id': location.id,
        'name': location.name
    } for location in locations])


@bp.route('/api/devices-by-location/<int:location_id>')
@login_required
def api_devices_by_location(location_id):
    """AJAX: Lokasyona göre cihazları getir"""
    devices = Device.query.filter_by(
        location_id=location_id,
        is_active=True
    ).order_by(Device.name).all()

    return jsonify([{
        'id': device.id,
        'name': device.name
    } for device in devices])


@bp.route('/api/unit-details/<int:unit_id>')
@login_required
def api_unit_details(unit_id):
    """AJAX: Birim detaylarını getir"""
    unit = Unit.query.get_or_404(unit_id)

    # Son duruş bilgisi
    last_stopping = Stopping.query.filter_by(unit_id=unit_id).order_by(Stopping.created_at.desc()).first()

    # Lokasyonlar ve cihaz sayıları
    locations_data = []
    for location in unit.locations.filter_by(is_active=True):
        locations_data.append({
            'name': location.name,
            'device_count': location.devices.filter_by(is_active=True).count()
        })

    return jsonify({
        'code': unit.code,
        'name': unit.name,
        'task': unit.task,
        'is_active': unit.is_active,
        'created_at': unit.created_at.strftime('%d.%m.%Y'),
        'location_count': unit.locations.filter_by(is_active=True).count(),
        'device_count': unit.devices.filter_by(is_active=True).count(),
        'stopping_count': unit.stoppings.count(),
        'last_stopping': last_stopping.date.strftime('%d.%m.%Y') if last_stopping else None,
        'locations': locations_data
    })


@bp.route('/api/device-details/<int:device_id>')
@login_required
def api_device_details(device_id):
    """AJAX: Cihaz detaylarını getir"""
    device = Device.query.get_or_404(device_id)

    # Duruş istatistikleri
    total_stoppings = device.stoppings.count()
    maintenance_count = device.stoppings.filter_by(stop_type='Bakım').count()
    failure_count = device.stoppings.filter_by(stop_type='Arıza').count()

    # Toplam süre hesapla
    total_duration_minutes = sum([s.duration or 0 for s in device.stoppings])
    total_duration = f"{total_duration_minutes // 60}:{total_duration_minutes % 60:02d}"

    # Son duruşlar
    recent_stoppings = device.stoppings.order_by(Stopping.date.desc()).limit(5).all()
    recent_data = [{
        'date': s.date.strftime('%d.%m.%Y'),
        'type': s.stop_type,
        'duration': s.duration_formatted,
        'description': s.description
    } for s in recent_stoppings]

    return jsonify({
        'serial_number': device.serial_number,
        'name': device.name,
        'model': device.model,
        'manufacturer': device.manufacturer,
        'is_active': device.is_active,
        'unit_code': device.unit.code,
        'unit_name': device.unit.name,
        'location_name': device.location.name if device.location else None,
        'installation_date': device.installation_date.strftime('%d.%m.%Y') if device.installation_date else None,
        'created_at': device.created_at.strftime('%d.%m.%Y'),
        'total_stoppings': total_stoppings,
        'maintenance_count': maintenance_count,
        'failure_count': failure_count,
        'total_duration': total_duration,
        'recent_stoppings': recent_data
    })

@bp.route('/api/toggle-device/<int:device_id>', methods=['POST'])
@login_required
def api_toggle_device(device_id):
    """AJAX: Cihaz durumunu değiştir"""
    try:
        device = Device.query.get_or_404(device_id)
        device.is_active = not device.is_active
        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'Cihaz "{device.name}" {"aktifleştirildi" if device.is_active else "pasifleştirildi"}.',
            'new_status': device.is_active
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        })

@bp.route('/api/delete-location/<int:location_id>', methods=['POST'])
@login_required
def api_delete_location(location_id):
    """AJAX: Lokasyon silme (soft delete)"""
    try:
        location = Location.query.get_or_404(location_id)
        location.is_active = False
        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'Lokasyon "{location.name}" başarıyla silindi.'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        })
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

@bp.route('/pdf/stopping-report')
@login_required
def pdf_stopping_report():
    """PDF duruş raporu oluştur - filtered"""
    try:
        # Query parameters'ları al (reports sayfasından)
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        stop_type = request.args.get('stop_type')
        shift = request.args.get('shift')
        unit_ids = request.args.getlist('unit_ids')
        keyword = request.args.get('keyword', '').strip()

        # Base query
        from sqlalchemy import and_, or_
        query = Stopping.query.join(ShiftInfo).join(User, Stopping.entered_by == User.id)

        # Apply same filters as reports page
        filter_conditions = []

        if start_date:
            try:
                start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
                filter_conditions.append(Stopping.date >= start_date_obj)
            except ValueError:
                pass

        if end_date:
            try:
                end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()
                filter_conditions.append(Stopping.date <= end_date_obj)
            except ValueError:
                pass

        if stop_type:
            filter_conditions.append(Stopping.stop_type == stop_type)

        if shift:
            filter_conditions.append(ShiftInfo.shift == shift)

        if unit_ids:
            unit_ids = [int(uid) for uid in unit_ids if uid.isdigit()]
            if unit_ids:
                filter_conditions.append(Stopping.unit_id.in_(unit_ids))

        if keyword:
            keyword_pattern = f"%{keyword}%"
            keyword_condition = or_(
                Stopping.description.ilike(keyword_pattern),
                Stopping.work_done.ilike(keyword_pattern)
            )
            filter_conditions.append(keyword_condition)

        # Apply filters
        if filter_conditions:
            query = query.filter(and_(*filter_conditions))

        # Get data
        stoppings = query.order_by(Stopping.date.desc()).all()

        # Calculate summary
        summary = calculate_filter_summary(stoppings)

        # Prepare filters for PDF
        filters = {
            'start_date': start_date,
            'end_date': end_date,
            'stop_type': stop_type,
            'shift': shift,
            'unit_ids': unit_ids,
            'keyword': keyword
        }

        # Generate PDF
        pdf_service = PDFReportService()
        pdf_buffer = pdf_service.generate_stopping_report(stoppings, filters, summary)

        # Create filename
        today = datetime.now().strftime('%Y%m%d_%H%M')
        filename = f"durus_raporu_{today}.pdf"

        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        flash(f'PDF rapor oluşturma hatası: {str(e)}', 'error')
        return redirect(url_for('main.reports'))


@bp.route('/pdf/device-report/<int:device_id>')
@login_required
def pdf_device_report(device_id):
    """Tekil cihaz PDF raporu"""
    try:
        device = Device.query.get_or_404(device_id)

        # Generate PDF
        pdf_service = PDFReportService()
        pdf_buffer = pdf_service.generate_device_report(device)

        # Create filename
        today = datetime.now().strftime('%Y%m%d_%H%M')
        safe_device_name = "".join(c for c in device.name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename = f"cihaz_raporu_{safe_device_name}_{today}.pdf"

        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        flash(f'Cihaz raporu oluşturma hatası: {str(e)}', 'error')
        return redirect(url_for('admin.list_devices'))


@bp.route('/pdf/daily-report')
@login_required
def pdf_daily_report():
    """Günlük özet raporu"""
    try:
        report_date = request.args.get('date')
        if not report_date:
            report_date = date.today()
        else:
            report_date = datetime.strptime(report_date, '%Y-%m-%d').date()

        # Get daily data
        daily_stoppings = Stopping.query.filter_by(date=report_date).all()
        daily_shifts = ShiftInfo.query.filter_by(date=report_date).all()

        # Calculate summary
        summary = calculate_filter_summary(daily_stoppings)

        # Prepare filters for PDF
        filters = {
            'start_date': report_date.strftime('%Y-%m-%d'),
            'end_date': report_date.strftime('%Y-%m-%d'),
            'daily_report': True
        }

        # Add shift summary to summary data
        shift_summary = {}
        for shift in daily_shifts:
            shift_summary[shift.shift] = {
                'tonnage': shift.tonnage,
                'target_tonnage': shift.target_tonnage,
                'efficiency': shift.efficiency,
                'supervisor': shift.shift_supervisor
            }
        summary['shift_data'] = shift_summary

        # Generate PDF
        pdf_service = PDFReportService()
        pdf_buffer = pdf_service.generate_stopping_report(daily_stoppings, filters, summary)

        # Create filename
        date_str = report_date.strftime('%Y%m%d')
        filename = f"gunluk_rapor_{date_str}.pdf"

        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        flash(f'Günlük rapor oluşturma hatası: {str(e)}', 'error')
        return redirect(url_for('main.show_stoppings'))


@bp.route('/pdf/unit-summary/<int:unit_id>')
@login_required
def pdf_unit_summary(unit_id):
    """Birim özet raporu"""
    try:
        unit = Unit.query.get_or_404(unit_id)

        # Get unit's stoppings for last 30 days
        thirty_days_ago = date.today() - timedelta(days=30)
        unit_stoppings = Stopping.query.filter(
            Stopping.unit_id == unit_id,
            Stopping.date >= thirty_days_ago
        ).order_by(Stopping.date.desc()).all()

        # Calculate summary
        summary = calculate_filter_summary(unit_stoppings)
        summary['unit_info'] = {
            'code': unit.code,
            'name': unit.name,
            'task': unit.task,
            'total_locations': unit.locations.filter_by(is_active=True).count(),
            'total_devices': unit.devices.filter_by(is_active=True).count()
        }

        # Prepare filters
        filters = {
            'unit_name': unit.name,
            'start_date': thirty_days_ago.strftime('%Y-%m-%d'),
            'end_date': date.today().strftime('%Y-%m-%d'),
            'unit_report': True
        }

        # Generate PDF
        pdf_service = PDFReportService()
        pdf_buffer = pdf_service.generate_stopping_report(unit_stoppings, filters, summary)

        # Create filename
        today = datetime.now().strftime('%Y%m%d_%H%M')
        safe_unit_name = "".join(c for c in unit.name if c.isalnum() or c in (' ', '-', '_')).rstrip()
        filename = f"birim_raporu_{safe_unit_name}_{today}.pdf"

        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        flash(f'Birim raporu oluşturma hatası: {str(e)}', 'error')
        return redirect(url_for('admin.list_units'))


@bp.route('/pdf/monthly-summary')
@login_required
def pdf_monthly_summary():
    """Aylık özet raporu"""
    try:
        year = request.args.get('year', datetime.now().year, type=int)
        month = request.args.get('month', datetime.now().month, type=int)

        # Calculate month start and end
        from calendar import monthrange
        start_date = date(year, month, 1)
        end_date = date(year, month, monthrange(year, month)[1])

        # Get monthly data
        monthly_stoppings = Stopping.query.filter(
            Stopping.date >= start_date,
            Stopping.date <= end_date
        ).all()

        monthly_shifts = ShiftInfo.query.filter(
            ShiftInfo.date >= start_date,
            ShiftInfo.date <= end_date
        ).all()

        # Calculate summary
        summary = calculate_filter_summary(monthly_stoppings)

        # Add monthly statistics
        summary['monthly_stats'] = {
            'total_tonnage': sum([shift.tonnage for shift in monthly_shifts]),
            'total_target': sum([shift.target_tonnage or 0 for shift in monthly_shifts]),
            'working_days': len(set([shift.date for shift in monthly_shifts])),
            'avg_daily_stoppings': len(monthly_stoppings) / max(1, len(set([s.date for s in monthly_stoppings]))),
            'month_name': start_date.strftime('%B %Y')
        }

        if summary['monthly_stats']['total_target'] > 0:
            summary['monthly_stats']['monthly_efficiency'] = (
                    summary['monthly_stats']['total_tonnage'] /
                    summary['monthly_stats']['total_target'] * 100
            )

        # Prepare filters
        filters = {
            'start_date': start_date.strftime('%Y-%m-%d'),
            'end_date': end_date.strftime('%Y-%m-%d'),
            'monthly_report': True,
            'month_year': start_date.strftime('%B %Y')
        }

        # Generate PDF
        pdf_service = PDFReportService()
        pdf_buffer = pdf_service.generate_stopping_report(monthly_stoppings, filters, summary)

        # Create filename
        month_str = start_date.strftime('%Y_%m')
        filename = f"aylik_rapor_{month_str}.pdf"

        return send_file(
            pdf_buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=filename
        )

    except Exception as e:
        flash(f'Aylık rapor oluşturma hatası: {str(e)}', 'error')
        return redirect(url_for('main.reports'))


# Template'lerde kullanılacak PDF link'leri için yardımcı endpoint
@bp.route('/api/pdf-export-options')
@login_required
def api_pdf_export_options():
    """PDF export seçeneklerini JSON olarak döndür"""
    return jsonify({
        'stopping_report': url_for('admin.pdf_stopping_report'),
        'daily_report': url_for('admin.pdf_daily_report'),
        'monthly_report': url_for('admin.pdf_monthly_summary'),
        'available_months': [
            {'value': f'{year}-{month:02d}', 'label': f'{month:02d}/{year}'}
            for year in range(2024, datetime.now().year + 1)
            for month in range(1, 13)
        ]
    })


@bp.route('/email-notifications')
@login_required
def email_notifications():
    """Email bildirimleri yönetimi"""
    if not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.dashboard'))

    page = request.args.get('page', 1, type=int)
    per_page = 20

    # Filter options
    status_filter = request.args.get('status', 'all')
    type_filter = request.args.get('type', 'all')

    # Base query
    query = EmailNotification.query

    # Apply filters
    if status_filter != 'all':
        query = query.filter(EmailNotification.status == status_filter)

    if type_filter != 'all':
        query = query.filter(EmailNotification.notification_type == type_filter)

    # Paginate results
    notifications = query.order_by(
        EmailNotification.created_at.desc()
    ).paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    # Statistics
    stats = {
        'total': EmailNotification.query.count(),
        'sent': EmailNotification.query.filter_by(status='sent').count(),
        'failed': EmailNotification.query.filter_by(status='failed').count(),
        'pending': EmailNotification.query.filter_by(status='pending').count(),
    }

    # Recent activity (last 7 days)
    week_ago = datetime.utcnow() - timedelta(days=7)
    recent_activity = EmailNotification.query.filter(
        EmailNotification.created_at >= week_ago
    ).count()

    return render_template('admin/email_notifications.html',
                           title='Email Bildirimleri',
                           notifications=notifications,
                           stats=stats,
                           recent_activity=recent_activity,
                           status_filter=status_filter,
                           type_filter=type_filter)


@bp.route('/notification-settings')
@login_required
def notification_settings_list():
    """Kullanıcı bildirim ayarları listesi"""
    if not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.dashboard'))

    users = User.query.filter(User.is_active == True).all()

    # Get or create settings for each user
    settings_data = []
    for user in users:
        settings = NotificationSettings.query.filter_by(user_id=user.id).first()
        if not settings:
            settings = NotificationSettings(user_id=user.id)
            db.session.add(settings)

        settings_data.append({
            'user': user,
            'settings': settings
        })

    db.session.commit()

    return render_template('admin/notification_settings.html',
                           title='Bildirim Ayarları',
                           settings_data=settings_data)


@bp.route('/send-test-email', methods=['GET', 'POST'])
@login_required
def send_test_email():
    """Test email gönderme"""
    if not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        email_type = request.form.get('email_type')
        recipient = request.form.get('recipient', current_user.email)

        try:
            success = False

            if email_type == 'stopping_alert':
                # Get a recent stopping for test
                recent_stopping = Stopping.query.order_by(Stopping.created_at.desc()).first()
                if recent_stopping:
                    success = email_service.send_stopping_alert(recent_stopping.id)
                else:
                    flash('Test için duruş kaydı bulunamadı.', 'warning')
                    return redirect(url_for('admin.send_test_email'))

            elif email_type == 'daily_report':
                success = email_service.send_daily_report(recipients=[recipient])

            elif email_type == 'system_alert':
                success = email_service.send_system_alert(
                    alert_type='Test Uyarısı',
                    message='Bu bir test mesajıdır. Sistem normal çalışmaktadır.',
                    severity='low'
                )

            if success:
                flash(f'Test email başarıyla gönderildi: {recipient}', 'success')
            else:
                flash('Test email gönderilemedi. Lütfen ayarları kontrol edin.', 'error')

        except Exception as e:
            flash(f'Email gönderimi sırasında hata: {str(e)}', 'error')

    return render_template('admin/send_test_email.html',
                           title='Test Email Gönder')


@bp.route('/email-templates')
@login_required
def email_templates():
    """Email template listesi ve önizleme"""
    if not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.dashboard'))

    templates = [
        {
            'name': 'stopping_alert',
            'title': 'Duruş Uyarısı',
            'description': 'Duruş olayları için otomatik uyarı emaili',
            'usage': 'Duruş kaydedildiğinde otomatik gönderilir'
        },
        {
            'name': 'daily_report',
            'title': 'Günlük Rapor',
            'description': 'Günlük performans özet raporu',
            'usage': 'Her gün saat 18:00\'da otomatik gönderilir'
        },
        {
            'name': 'weekly_report',
            'title': 'Haftalık Rapor',
            'description': 'Haftalık analiz ve trend raporu',
            'usage': 'Her pazartesi saat 08:00\'da gönderilir'
        },
        {
            'name': 'maintenance_reminder',
            'title': 'Bakım Hatırlatması',
            'description': 'Planlı bakım hatırlatma emaili',
            'usage': 'Bakım tarihinden 1 hafta önce gönderilir'
        },
        {
            'name': 'system_alert',
            'title': 'Sistem Uyarısı',
            'description': 'Sistem seviyesi uyarı ve bildirimler',
            'usage': 'Kritik sistem olaylarında gönderilir'
        }
    ]

    return render_template('admin/email_templates.html',
                           title='Email Şablonları',
                           templates=templates)


# API Endpoints for Email Management
@bp.route('/api/email/retry/<int:notification_id>', methods=['POST'])
@login_required
def retry_email(notification_id):
    """Failed email'i tekrar gönderme"""
    if not current_user.can_edit():
        return jsonify({'success': False, 'message': 'Yetki yok'})

    try:
        notification = EmailNotification.query.get_or_404(notification_id)

        if not notification.can_retry:
            return jsonify({
                'success': False,
                'message': 'Bu email tekrar gönderilemez'
            })

        # Reset notification for retry
        notification.status = 'pending'
        notification.error_message = None
        notification.retry_count += 1

        # Try to resend based on notification type
        success = False

        if notification.notification_type == 'stopping_alert' and notification.related_stopping:
            success = email_service.send_stopping_alert(notification.related_stopping.id)
        elif notification.notification_type == 'daily_report':
            success = email_service.send_daily_report(recipients=[notification.recipient_email])
        elif notification.notification_type == 'system_alert':
            success = email_service.send_system_alert(
                alert_type='Tekrar Gönderim',
                message='Bu email tekrar gönderildi.',
                severity='low'
            )

        if success:
            notification.status = 'sent'
            notification.sent_at = datetime.utcnow()
            db.session.commit()

            return jsonify({
                'success': True,
                'message': 'Email başarıyla tekrar gönderildi'
            })
        else:
            notification.status = 'failed'
            notification.failed_at = datetime.utcnow()
            db.session.commit()

            return jsonify({
                'success': False,
                'message': 'Email tekrar gönderilemedi'
            })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        })


@bp.route('/api/email/bulk-action', methods=['POST'])
@login_required
def bulk_email_action():
    """Toplu email işlemleri"""
    if not current_user.can_edit():
        return jsonify({'success': False, 'message': 'Yetki yok'})

    try:
        action = request.json.get('action')
        notification_ids = request.json.get('notification_ids', [])

        if not notification_ids:
            return jsonify({'success': False, 'message': 'Hiçbir email seçilmedi'})

        notifications = EmailNotification.query.filter(
            EmailNotification.id.in_(notification_ids)
        ).all()

        success_count = 0

        if action == 'delete':
            for notification in notifications:
                db.session.delete(notification)
                success_count += 1

        elif action == 'mark_sent':
            for notification in notifications:
                if notification.status != 'sent':
                    notification.status = 'sent'
                    notification.sent_at = datetime.utcnow()
                    success_count += 1

        elif action == 'retry_failed':
            for notification in notifications:
                if notification.status == 'failed' and notification.can_retry:
                    notification.status = 'pending'
                    notification.error_message = None
                    success_count += 1

        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'{success_count} email üzerinde işlem gerçekleştirildi'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        })


@bp.route('/api/notification-settings/<int:user_id>', methods=['POST'])
@login_required
def update_notification_settings(user_id):
    """Kullanıcı bildirim ayarlarını güncelleme"""
    if not current_user.can_edit():
        return jsonify({'success': False, 'message': 'Yetki yok'})

    try:
        settings = NotificationSettings.query.filter_by(user_id=user_id).first()
        if not settings:
            settings = NotificationSettings(user_id=user_id)
            db.session.add(settings)

        # Update settings from JSON
        data = request.json

        settings.email_enabled = data.get('email_enabled', True)
        settings.daily_report = data.get('daily_report', True)
        settings.weekly_report = data.get('weekly_report', False)
        settings.stopping_alerts = data.get('stopping_alerts', True)
        settings.system_alerts = data.get('system_alerts', True)
        settings.maintenance_reminders = data.get('maintenance_reminders', True)

        settings.stopping_duration_threshold = data.get('stopping_duration_threshold', 60)
        settings.alert_frequency = data.get('alert_frequency', 'immediate')

        settings.quiet_start_hour = data.get('quiet_start_hour', 22)
        settings.quiet_end_hour = data.get('quiet_end_hour', 7)
        settings.weekend_notifications = data.get('weekend_notifications', False)

        settings.updated_at = datetime.utcnow()

        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Bildirim ayarları güncellendi'
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        })


@bp.route('/api/email/send-manual', methods=['POST'])
@login_required
def send_manual_email():
    """Manuel email gönderme"""
    if not current_user.can_edit():
        return jsonify({'success': False, 'message': 'Yetki yok'})

    try:
        data = request.json

        email_type = data.get('type')
        recipients = data.get('recipients', [])

        if not recipients:
            return jsonify({'success': False, 'message': 'Alıcı seçilmedi'})

        success_count = 0

        if email_type == 'daily_report':
            date = data.get('date')
            target_date = datetime.strptime(date, '%Y-%m-%d').date() if date else None

            if email_service.send_daily_report(target_date=target_date, recipients=recipients):
                success_count = len(recipients)

        elif email_type == 'weekly_report':
            week_start = data.get('week_start')
            start_date = datetime.strptime(week_start, '%Y-%m-%d').date() if week_start else None

            if email_service.send_weekly_report(week_start=start_date, recipients=recipients):
                success_count = len(recipients)

        elif email_type == 'system_alert':
            alert_type = data.get('alert_type', 'Manuel Bildirim')
            message = data.get('message', 'Bu manuel olarak gönderilen bir bildirimdir.')
            severity = data.get('severity', 'medium')

            # Send to each recipient individually
            for recipient in recipients:
                if email_service.send_system_alert(alert_type, message, severity):
                    success_count += 1

        return jsonify({
            'success': True,
            'message': f'{success_count}/{len(recipients)} email başarıyla gönderildi'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Hata: {str(e)}'
        })


# Scheduled Tasks (run via CLI or cron)
@bp.cli.command('send-daily-reports')
def send_daily_reports_command():
    """Send daily reports to all subscribers"""
    with current_app.app_context():
        try:
            # Get users who want daily reports
            users_with_daily = User.query.join(NotificationSettings).filter(
                NotificationSettings.daily_report == True,
                NotificationSettings.email_enabled == True,
                User.is_active == True
            ).all()

            recipients = [user.email for user in users_with_daily if user.email]

            if recipients:
                success = email_service.send_daily_report(recipients=recipients)
                if success:
                    print(f"✅ Daily reports sent to {len(recipients)} users")
                else:
                    print("❌ Daily report sending failed")
            else:
                print("⚠️ No users subscribed to daily reports")

        except Exception as e:
            print(f"❌ Daily report command failed: {str(e)}")


@bp.cli.command('send-weekly-reports')
def send_weekly_reports_command():
    """Send weekly reports to all subscribers"""
    with current_app.app_context():
        try:
            # Get users who want weekly reports
            users_with_weekly = User.query.join(NotificationSettings).filter(
                NotificationSettings.weekly_report == True,
                NotificationSettings.email_enabled == True,
                User.is_active == True
            ).all()

            recipients = [user.email for user in users_with_weekly if user.email]

            if recipients:
                success = email_service.send_weekly_report(recipients=recipients)
                if success:
                    print(f"✅ Weekly reports sent to {len(recipients)} users")
                else:
                    print("❌ Weekly report sending failed")
            else:
                print("⚠️ No users subscribed to weekly reports")

        except Exception as e:
            print(f"❌ Weekly report command failed: {str(e)}")


@bp.cli.command('cleanup-old-notifications')
def cleanup_old_notifications():
    """Clean up old email notifications (older than 30 days)"""
    with current_app.app_context():
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=30)

            old_notifications = EmailNotification.query.filter(
                EmailNotification.created_at < cutoff_date
            ).all()

            count = len(old_notifications)

            for notification in old_notifications:
                db.session.delete(notification)

            db.session.commit()
            print(f"✅ Cleaned up {count} old email notifications")

        except Exception as e:
            db.session.rollback()
            print(f"❌ Cleanup failed: {str(e)}")


# Bu kodu app/admin/routes.py dosyasının EN SONUNA ekleyin:

def register_email_commands(app):
    """Email CLI komutlarını kaydet - şimdilik basit versiyon"""

    @app.cli.command('send-daily-reports')
    def send_daily_reports():
        """Send daily reports to all subscribers"""
        try:
            with app.app_context():
                users = User.query.filter(
                    User.role.in_(['admin', 'engineer']),
                    User.is_active == True,
                    User.email.isnot(None)
                ).all()

                recipients = [user.email for user in users if user.email]

                if recipients:
                    success = email_service.send_daily_report(recipients=recipients)
                    if success:
                        print(f"Daily reports sent to {len(recipients)} users")
                    else:
                        print("Daily report sending failed")
                else:
                    print("No users found for daily reports")
        except Exception as e:
            print(f"Daily report command failed: {str(e)}")

    @app.cli.command('cleanup-old-notifications')
    def cleanup_old_notifications():
        """Clean up old email notifications"""
        try:
            with app.app_context():
                cutoff_date = datetime.utcnow() - timedelta(days=30)
                old_notifications = EmailNotification.query.filter(
                    EmailNotification.created_at < cutoff_date
                ).all()

                count = len(old_notifications)
                for notification in old_notifications:
                    db.session.delete(notification)

                db.session.commit()
                print(f"Cleaned up {count} old email notifications")
        except Exception as e:
            print(f"Cleanup failed: {str(e)}")

    print("Email CLI commands registered successfully")


# ====================
# YARDIMCI FONKSİYONLAR
# ====================

def get_shift_for_time(time_obj):
    """Saat bilgisine göre vardiya döndür"""
    hour = time_obj.hour

    if 0 <= hour < 8:
        return '00:00-08:00'
    elif 8 <= hour < 16:
        return '08:00-16:00'
    else:
        return '16:00-00:00'