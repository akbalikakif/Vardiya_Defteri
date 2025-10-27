from flask_wtf import FlaskForm
from wtforms import (
    StringField, TextAreaField, SelectField, DateField, TimeField,
    FloatField, IntegerField, HiddenField, SubmitField
)
from wtforms.validators import (
    DataRequired, Length, Optional, NumberRange, ValidationError
)
from wtforms.widgets import TextArea
from datetime import datetime, date, time
from app.models import Unit, Location, Device, ShiftInfo, User


class StoppingForm(FlaskForm):
    """Duruş ekleme formu"""

    # Temel bilgiler
    stop_type = SelectField(
        'Duruş Türü',
        choices=[('Bakım', 'Bakım'), ('Arıza', 'Arıza')],
        validators=[DataRequired('Duruş türü seçilmelidir.')]
    )

    date = DateField(
        'Tarih',
        validators=[DataRequired('Tarih seçilmelidir.')],
        default=date.today
    )

    start_time = TimeField(
        'Başlangıç Saati',
        validators=[DataRequired('Başlangıç saati girilmelidir.')]
    )

    end_time = TimeField(
        'Bitiş Saati',
        validators=[DataRequired('Bitiş saati girilmelidir.')]
    )

    # İlişkili veriler - AJAX için coerce=int ve validate_choice=False
    unit_id = SelectField(
        'Birim',
        coerce=int,
        validators=[Optional()],
        validate_choice=False  # ✅ AJAX için gerekli
    )

    location_id = SelectField(
        'Lokasyon',
        coerce=int,
        validators=[Optional()],
        validate_choice=False  # ✅ AJAX için gerekli
    )

    device_id = SelectField(
        'Cihaz',
        coerce=int,
        validators=[Optional()],
        validate_choice=False  # ✅ AJAX için gerekli
    )

    # Açıklamalar
    description = TextAreaField(
        'Duruş Açıklaması',
        validators=[Optional(), Length(max=500)],
        render_kw={'rows': 3, 'placeholder': 'Duruşun nedenini açıklayın...'}
    )

    work_done = TextAreaField(
        'Yapılan İş',
        validators=[Optional(), Length(max=500)],
        render_kw={'rows': 3, 'placeholder': 'Ne yapıldığını açıklayın...'}
    )

    priority = SelectField(
        'Öncelik',
        choices=[
            ('low', 'Düşük'),
            ('normal', 'Normal'),
            ('high', 'Yüksek'),
            ('critical', 'Kritik')
        ],
        default='normal',
        validators=[DataRequired()]
    )

    submit = SubmitField('Duruş Kaydet')

    def __init__(self, *args, **kwargs):
        super(StoppingForm, self).__init__(*args, **kwargs)
        # Dinamik seçenekleri yükle
        self.unit_id.choices = [(0, 'Seçiniz...')] + [
            (unit.id, f"{unit.code} - {unit.name}")
            for unit in Unit.query.filter_by(is_active=True).all()
        ]
        self.location_id.choices = [(0, 'Seçiniz...')]
        self.device_id.choices = [(0, 'Seçiniz...')]

    def validate_end_time(self, field):
        """Bitiş saati başlangıçtan sonra olmalı"""
        if self.start_time.data and field.data:
            if field.data <= self.start_time.data:
                raise ValidationError('Bitiş saati, başlangıç saatinden sonra olmalıdır.')

    def validate_date(self, field):
        """Gelecek tarih seçilemez"""
        if field.data and field.data > date.today():
            raise ValidationError('Gelecek tarih seçilemez.')

    # ✅ CUSTOM VALIDATION - AJAX seçenekleri için
    def validate_location_id(self, field):
        """Location validation - AJAX ile yüklenen değerler için"""
        if field.data and field.data != 0:
            location = Location.query.filter_by(id=field.data, is_active=True).first()
            if not location:
                raise ValidationError('Geçersiz lokasyon seçimi.')

    def validate_device_id(self, field):
        """Device validation - AJAX ile yüklenen değerler için"""
        if field.data and field.data != 0:
            device = Device.query.filter_by(id=field.data, is_active=True).first()
            if not device:
                raise ValidationError('Geçersiz cihaz seçimi.')


class UnitForm(FlaskForm):
    """Birim ekleme/düzenleme formu"""

    code = StringField(
        'Birim Kodu',
        validators=[
            DataRequired('Birim kodu girilmelidir.'),
            Length(min=2, max=20, message='Birim kodu 2-20 karakter arası olmalıdır.')
        ],
        render_kw={'placeholder': 'Örn: UN01, KE02'}
    )

    name = StringField(
        'Birim Adı',
        validators=[
            DataRequired('Birim adı girilmelidir.'),
            Length(min=3, max=100, message='Birim adı 3-100 karakter arası olmalıdır.')
        ],
        render_kw={'placeholder': 'Örn: Kırma Eleme Birimi'}
    )

    task = TextAreaField(
        'Görev Tanımı',
        validators=[Optional(), Length(max=200)],
        render_kw={'rows': 2, 'placeholder': 'Bu birimin görevlerini açıklayın...'}
    )

    submit = SubmitField('Birim Kaydet')

    def __init__(self, unit=None, *args, **kwargs):
        super(UnitForm, self).__init__(*args, **kwargs)
        self.unit = unit

    def validate_code(self, field):
        """Birim kodu benzersiz olmalı"""
        existing_unit = Unit.query.filter_by(code=field.data.upper()).first()
        if existing_unit and existing_unit != self.unit:
            raise ValidationError('Bu birim kodu zaten kullanılmaktadır.')


class LocationForm(FlaskForm):
    """Lokasyon ekleme/düzenleme formu"""

    unit_id = SelectField(
        'Bağlı Birim',
        coerce=int,
        validators=[DataRequired('Birim seçilmelidir.')]
    )

    name = StringField(
        'Lokasyon Adı',
        validators=[
            DataRequired('Lokasyon adı girilmelidir.'),
            Length(min=3, max=100, message='Lokasyon adı 3-100 karakter arası olmalıdır.')
        ],
        render_kw={'placeholder': 'Örn: Birincil Kırıcı, Konveyör Bandı 1'}
    )

    description = TextAreaField(
        'Açıklama',
        validators=[Optional(), Length(max=200)],
        render_kw={'rows': 2, 'placeholder': 'Lokasyon hakkında detay...'}
    )

    submit = SubmitField('Lokasyon Kaydet')

    def __init__(self, *args, **kwargs):
        super(LocationForm, self).__init__(*args, **kwargs)
        self.unit_id.choices = [
            (unit.id, f"{unit.code} - {unit.name}")
            for unit in Unit.query.filter_by(is_active=True).all()
        ]


class DeviceForm(FlaskForm):
    """Cihaz ekleme/düzenleme formu"""

    serial_number = StringField(
        'Seri Numarası',
        validators=[
            DataRequired('Seri numarası girilmelidir.'),
            Length(min=3, max=50, message='Seri numarası 3-50 karakter arası olmalıdır.')
        ],
        render_kw={'placeholder': 'Örn: DEV001, KR-2023-01'}
    )

    name = StringField(
        'Cihaz Adı',
        validators=[
            DataRequired('Cihaz adı girilmelidir.'),
            Length(min=3, max=100, message='Cihaz adı 3-100 karakter arası olmalıdır.')
        ],
        render_kw={'placeholder': 'Örn: Çeneli Kırıcı #1, Konveyör Motor A'}
    )

    unit_id = SelectField(
        'Bağlı Birim',
        coerce=int,
        validators=[DataRequired('Birim seçilmelidir.')]
    )

    location_id = SelectField(
        'Lokasyon',
        coerce=int,
        validators=[DataRequired('Lokasyon seçilmelidir.')],
        validate_choice=False  # ✅ AJAX için gerekli
    )

    model = StringField(
        'Model',
        validators=[Optional(), Length(max=100)],
        render_kw={'placeholder': 'Örn: XCR-500, Conveyor-A1'}
    )

    manufacturer = StringField(
        'Üretici',
        validators=[Optional(), Length(max=100)],
        render_kw={'placeholder': 'Örn: Sandvik, Metso'}
    )

    installation_date = DateField(
        'Kurulum Tarihi',
        validators=[Optional()]
    )

    submit = SubmitField('Cihaz Kaydet')

    def __init__(self, device=None, *args, **kwargs):
        super(DeviceForm, self).__init__(*args, **kwargs)
        self.device = device

        # Birim seçeneklerini yükle
        self.unit_id.choices = [
            (unit.id, f"{unit.code} - {unit.name}")
            for unit in Unit.query.filter_by(is_active=True).all()
        ]

        # Lokasyon seçenekleri başlangıçta boş (AJAX ile yüklenecek)
        self.location_id.choices = []

    def validate_serial_number(self, field):
        """Seri numarası benzersiz olmalı"""
        existing_device = Device.query.filter_by(serial_number=field.data.upper()).first()
        if existing_device and existing_device != self.device:
            raise ValidationError('Bu seri numarası zaten kullanılmaktadır.')

    def validate_installation_date(self, field):
        """Kurulum tarihi gelecekte olamaz"""
        if field.data and field.data > date.today():
            raise ValidationError('Kurulum tarihi gelecekte olamaz.')

    # ✅ CUSTOM VALIDATION - AJAX seçenekleri için
    def validate_location_id(self, field):
        """Location validation - AJAX ile yüklenen değerler için"""
        if field.data:
            location = Location.query.filter_by(id=field.data, is_active=True).first()
            if not location:
                raise ValidationError('Geçersiz lokasyon seçimi.')


class ShiftForm(FlaskForm):
    """Vardiya ekleme formu"""

    date = DateField(
        'Vardiya Tarihi',
        validators=[DataRequired('Tarih seçilmelidir.')],
        default=date.today
    )

    shift = SelectField(
        'Vardiya',
        choices=[
            ('00:00-08:00', 'Gece Vardiyası (00:00-08:00)'),
            ('08:00-16:00', 'Gündüz Vardiyası (08:00-16:00)'),
            ('16:00-00:00', 'Akşam Vardiyası (16:00-00:00)')
        ],
        validators=[DataRequired('Vardiya seçilmelidir.')]
    )

    tonnage = FloatField(
        'Üretim Tonajı',
        validators=[
            DataRequired('Tonaj girilmelidir.'),
            NumberRange(min=0, max=10000, message='Tonaj 0-10000 arasında olmalıdır.')
        ],
        render_kw={'placeholder': '0.00', 'step': '0.01', 'min': '0'}
    )

    target_tonnage = FloatField(
        'Hedef Tonaj',
        validators=[
            Optional(),
            NumberRange(min=0, max=10000, message='Hedef tonaj 0-10000 arasında olmalıdır.')
        ],
        render_kw={'placeholder': '0.00', 'step': '0.01', 'min': '0'}
    )

    shift_supervisor = StringField(
        'Vardiya Amiri',
        validators=[Optional(), Length(max=100)],
        render_kw={'placeholder': 'Vardiya amiri adı'}
    )

    notes = TextAreaField(
        'Vardiya Notları',
        validators=[Optional(), Length(max=500)],
        render_kw={'rows': 3, 'placeholder': 'Vardiya ile ilgili notlar...'}
    )

    submit = SubmitField('Vardiya Kaydet')

    def __init__(self, shift_info=None, *args, **kwargs):
        super(ShiftForm, self).__init__(*args, **kwargs)
        self.shift_info = shift_info

    def validate_date(self, field):
        """Aynı tarih ve vardiya için tekrar kayıt olmamalı"""
        if field.data and self.shift.data:
            existing_shift = ShiftInfo.query.filter_by(
                date=field.data,
                shift=self.shift.data
            ).first()
            if existing_shift and existing_shift != self.shift_info:
                raise ValidationError('Bu tarih ve vardiya için zaten kayıt bulunmaktadır.')


# AJAX için yardımcı fonksiyonlar
class AjaxSelectForm(FlaskForm):
    """AJAX ile dinamik seçenekler için"""
    pass