# app/admin/ml_routes.py
"""
14. GÜN: Machine Learning & Analytics Routes
ML modelleri ve analitik için route'lar
"""

from flask import render_template, jsonify, request, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime, date, timedelta
from app.admin import bp
from app.services.ml_analytics_service import MLAnalyticsService, format_duration, get_severity_color
from app.models import Stopping, Device, Unit, Location
from app import db
import json
import pandas as pd

@bp.route('/analytics')
@login_required
def analytics_dashboard():
    """ML Analytics dashboard"""
    if not current_user.can_edit():
        flash('Bu sayfaya erişim yetkiniz bulunmamaktadır.', 'error')
        return redirect(url_for('main.index'))

    return render_template('admin/analytics_dashboard.html',
                           title='Data Analytics & ML Dashboard')


@bp.route('/analytics/train-model', methods=['POST'])
@login_required
def train_model():
    """Model eğitimi endpoint"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        ml_service = MLAnalyticsService()

        # Model eğitimi (arka planda)
        model_data = ml_service.train_duration_prediction_model()

        if model_data:
            return jsonify({
                'success': True,
                'message': 'Model başarıyla eğitildi',
                'metrics': model_data['metrics'],
                'feature_count': len(model_data['feature_columns'])
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Yeterli veri bulunamadı'
            })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Model eğitimi hatası: {str(e)}'
        }), 500


@bp.route('/analytics/predict-duration', methods=['POST'])
@login_required
def predict_duration():
    """Duruş süresi tahmini"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        data = request.get_json()

        # Gerekli alanları kontrol et
        required_fields = ['stop_type', 'device_id', 'priority']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'message': f'Eksik alan: {field}'
                }), 400

        # Cihaz bilgisini getir
        device = Device.query.get(data['device_id'])
        if not device:
            return jsonify({
                'success': False,
                'message': 'Cihaz bulunamadı'
            }), 404

        # ML servis ile tahmin
        ml_service = MLAnalyticsService()

        prediction_data = {
            'stop_type': data['stop_type'],
            'priority': data.get('priority', 'normal'),
            'start_hour': datetime.now().hour,
            'device_age_days': (date.today() - device.installation_date).days if device.installation_date else 0,
            'manufacturer': device.manufacturer or 'Unknown',
            'unit_name': device.unit.name if device.unit else 'Unknown',
            'location_name': device.location.name if device.location else 'Unknown',
            'shift': get_current_shift(),
            'weekday': date.today().weekday(),
            'month': date.today().month
        }

        predicted_duration = ml_service.predict_stopping_duration(prediction_data)

        return jsonify({
            'success': True,
            'predicted_duration': predicted_duration,
            'formatted_duration': format_duration(predicted_duration),
            'confidence': 'medium',  # Basit confidence level
            'input_data': prediction_data
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Tahmin hatası: {str(e)}'
        }), 500


@bp.route('/analytics/anomalies')
@login_required
def get_anomalies():
    """Anomali tespiti"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        ml_service = MLAnalyticsService()
        anomalies = ml_service.detect_anomalies()

        # Anomalileri formatla
        formatted_anomalies = []
        for anomaly in anomalies:
            formatted_anomalies.append({
                **anomaly,
                'formatted_duration': format_duration(anomaly['duration']),
                'severity': get_anomaly_severity(anomaly['duration']),
                'date_str': anomaly['date'].strftime('%d.%m.%Y') if isinstance(anomaly['date'], date) else str(
                    anomaly['date'])
            })

        return jsonify({
            'success': True,
            'anomalies': formatted_anomalies,
            'count': len(formatted_anomalies)
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Anomali tespiti hatası: {str(e)}'
        }), 500


@bp.route('/analytics/trends')
@login_required
def get_trends():
    """Trend analizi"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        days_back = request.args.get('days', 30, type=int)
        ml_service = MLAnalyticsService()
        trends = ml_service.analyze_trends(days_back=days_back)

        if not trends:
            return jsonify({
                'success': False,
                'message': 'Trend analizi için yeterli veri bulunamadı'
            })

        # Grafik verileri hazırla
        chart_data = prepare_chart_data(trends)

        return jsonify({
            'success': True,
            'trends': trends,
            'chart_data': chart_data,
            'summary': trends.get('summary', {})
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Trend analizi hatası: {str(e)}'
        }), 500


@bp.route('/analytics/insights')
@login_required
def get_insights():
    """Akıllı içgörüler"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        ml_service = MLAnalyticsService()
        insights = ml_service.generate_insights()

        # İçgörüleri öncelik sırasına göre sırala
        insights.sort(key=lambda x: {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}.get(x.get('priority', 'low'), 3))

        return jsonify({
            'success': True,
            'insights': insights,
            'count': len(insights),
            'critical_count': len([i for i in insights if i.get('priority') == 'critical']),
            'high_count': len([i for i in insights if i.get('priority') == 'high'])
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'İçgörü üretimi hatası: {str(e)}'
        }), 500


@bp.route('/analytics/recommendations')
@login_required
def get_recommendations():
    """Bakım önerileri"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        ml_service = MLAnalyticsService()
        recommendations = ml_service.get_maintenance_recommendations()

        # Önerileri formatla
        formatted_recommendations = []
        for rec in recommendations:
            formatted_recommendations.append({
                **rec,
                'priority_color': get_severity_color(rec.get('priority', 'medium')),
                'created_at': datetime.now().strftime('%d.%m.%Y %H:%M')
            })

        return jsonify({
            'success': True,
            'recommendations': formatted_recommendations,
            'count': len(formatted_recommendations),
            'high_priority_count': len([r for r in recommendations if r.get('priority') == 'high'])
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Bakım önerileri hatası: {str(e)}'
        }), 500


@bp.route('/analytics/device-health')
@login_required
def device_health_analysis():
    """Cihaz sağlık durumu analizi"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        # Son 30 günlük veriler
        end_date = date.today()
        start_date = end_date - timedelta(days=30)

        # Cihaz başına duruş istatistikleri
        devices_query = db.session.query(
            Device.id,
            Device.name,
            Device.manufacturer,
            Device.installation_date,
            Unit.name.label('unit_name'),
            Location.name.label('location_name')
        ).join(Unit).join(Location).all()

        device_health = []

        for device in devices_query:
            # Bu cihaz için duruş verileri
            stoppings = Stopping.query.filter(
                Stopping.device_id == device.id,
                Stopping.date.between(start_date, end_date)
            ).all()

            total_duration = sum(s.duration for s in stoppings if s.duration)
            breakdown_count = len([s for s in stoppings if s.stop_type == 'Arıza'])
            maintenance_count = len([s for s in stoppings if s.stop_type == 'Bakım'])

            # Sağlık skoru hesapla (0-100)
            age_days = (end_date - device.installation_date).days if device.installation_date else 0
            age_factor = max(0, 100 - (age_days / 1825 * 30))  # 5 yıl için -30 puan
            duration_factor = max(0, 100 - (total_duration / 1440 * 50))  # 24 saat için -50 puan
            breakdown_factor = max(0, 100 - (breakdown_count * 10))  # Her arıza -10 puan

            health_score = (age_factor + duration_factor + breakdown_factor) / 3

            # Sağlık durumu kategorisi
            if health_score >= 80:
                health_status = 'excellent'
                health_label = 'Mükemmel'
                health_color = '#28a745'
            elif health_score >= 60:
                health_status = 'good'
                health_label = 'İyi'
                health_color = '#17a2b8'
            elif health_score >= 40:
                health_status = 'fair'
                health_label = 'Orta'
                health_color = '#ffc107'
            elif health_score >= 20:
                health_status = 'poor'
                health_label = 'Kötü'
                health_color = '#fd7e14'
            else:
                health_status = 'critical'
                health_label = 'Kritik'
                health_color = '#dc3545'

            device_health.append({
                'device_id': device.id,
                'device_name': device.name,
                'manufacturer': device.manufacturer,
                'unit_name': device.unit_name,
                'location_name': device.location_name,
                'age_days': age_days,
                'age_years': age_days // 365,
                'total_duration': total_duration,
                'formatted_duration': format_duration(total_duration),
                'breakdown_count': breakdown_count,
                'maintenance_count': maintenance_count,
                'total_stoppings': len(stoppings),
                'health_score': round(health_score, 1),
                'health_status': health_status,
                'health_label': health_label,
                'health_color': health_color,
                'last_maintenance': max([s.date for s in stoppings if s.stop_type == 'Bakım'], default=None),
                'last_breakdown': max([s.date for s in stoppings if s.stop_type == 'Arıza'], default=None)
            })

        # Sağlık skoruna göre sırala
        device_health.sort(key=lambda x: x['health_score'])

        # Özet istatistikler
        total_devices = len(device_health)
        critical_devices = len([d for d in device_health if d['health_status'] in ['critical', 'poor']])
        avg_health_score = sum(d['health_score'] for d in device_health) / total_devices if total_devices > 0 else 0

        return jsonify({
            'success': True,
            'devices': device_health,
            'summary': {
                'total_devices': total_devices,
                'critical_devices': critical_devices,
                'avg_health_score': round(avg_health_score, 1),
                'healthy_devices': len([d for d in device_health if d['health_status'] in ['excellent', 'good']])
            }
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Cihaz sağlık analizi hatası: {str(e)}'
        }), 500


@bp.route('/analytics/performance-metrics')
@login_required
def performance_metrics():
    """Performans metrikleri"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        days_back = request.args.get('days', 7, type=int)
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)

        # Genel metrikler
        stoppings = Stopping.query.filter(
            Stopping.date.between(start_date, end_date)
        ).all()

        total_stoppings = len(stoppings)
        total_duration = sum(s.duration for s in stoppings if s.duration)
        breakdown_count = len([s for s in stoppings if s.stop_type == 'Arıza'])
        maintenance_count = len([s for s in stoppings if s.stop_type == 'Bakım'])

        # MTBF (Mean Time Between Failures) hesaplama
        if breakdown_count > 0:
            mtbf_hours = (days_back * 24) / breakdown_count
        else:
            mtbf_hours = days_back * 24

        # MTTR (Mean Time To Repair) hesaplama
        breakdown_stoppings = [s for s in stoppings if s.stop_type == 'Arıza']
        if breakdown_stoppings:
            mttr_minutes = sum(s.duration for s in breakdown_stoppings if s.duration) / len(breakdown_stoppings)
        else:
            mttr_minutes = 0

        # Availability hesaplama (% cinsinden)
        total_possible_time = days_back * 24 * 60  # dakika
        availability = ((total_possible_time - total_duration) / total_possible_time) * 100

        # OEE bileşenleri (basit hesaplama)
        availability_factor = availability / 100
        performance_factor = 0.85  # Varsayılan performans faktörü
        quality_factor = 0.95  # Varsayılan kalite faktörü
        oee = availability_factor * performance_factor * quality_factor * 100

        # Günlük trend verileri
        daily_metrics = []
        for i in range(days_back):
            day = start_date + timedelta(days=i)
            day_stoppings = [s for s in stoppings if s.date == day]
            day_duration = sum(s.duration for s in day_stoppings if s.duration)
            day_breakdowns = len([s for s in day_stoppings if s.stop_type == 'Arıza'])
            day_availability = ((24 * 60 - day_duration) / (24 * 60)) * 100

            daily_metrics.append({
                'date': day.strftime('%Y-%m-%d'),
                'date_str': day.strftime('%d.%m'),
                'total_duration': day_duration,
                'stoppings_count': len(day_stoppings),
                'breakdown_count': day_breakdowns,
                'availability': round(day_availability, 1)
            })

        metrics = {
            'period_days': days_back,
            'total_stoppings': total_stoppings,
            'total_duration': total_duration,
            'formatted_total_duration': format_duration(total_duration),
            'breakdown_count': breakdown_count,
            'maintenance_count': maintenance_count,
            'breakdown_ratio': round((breakdown_count / total_stoppings) * 100, 1) if total_stoppings > 0 else 0,
            'mtbf_hours': round(mtbf_hours, 1),
            'mttr_minutes': round(mttr_minutes, 1),
            'mttr_formatted': format_duration(int(mttr_minutes)),
            'availability': round(availability, 2),
            'oee': round(oee, 2),
            'daily_metrics': daily_metrics,
            'avg_daily_stoppings': round(total_stoppings / days_back, 1),
            'avg_daily_duration': round(total_duration / days_back, 1)
        }

        return jsonify({
            'success': True,
            'metrics': metrics
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Performans metrikleri hatası: {str(e)}'
        }), 500


# Yardımcı fonksiyonlar
def get_current_shift():
    """Mevcut vardiyayı belirle"""
    now = datetime.now()
    hour = now.hour

    if 0 <= hour < 8:
        return '00:00-08:00'
    elif 8 <= hour < 16:
        return '08:00-16:00'
    else:
        return '16:00-00:00'


def get_anomaly_severity(duration):
    """Anomali şiddetini belirle"""
    if duration >= 240:  # 4+ saat
        return 'critical'
    elif duration >= 120:  # 2+ saat
        return 'high'
    elif duration >= 60:  # 1+ saat
        return 'medium'
    else:
        return 'low'


def prepare_chart_data(trends):
    """Trend verileri için grafik datası hazırla"""
    chart_data = {
        'daily_trends': {
            'labels': [],
            'duration_data': [],
            'count_data': [],
            'tonnage_data': []
        },
        'device_chart': {
            'labels': [],
            'data': []
        },
        'shift_chart': {
            'labels': [],
            'data': []
        },
        'type_chart': {
            'labels': [],
            'data': []
        }
    }

    # Günlük trend verileri
    if 'daily_stats' in trends:
        for day_stat in trends['daily_stats'][-14:]:  # Son 14 gün
            chart_data['daily_trends']['labels'].append(
                day_stat['date'].strftime('%d.%m') if hasattr(day_stat['date'], 'strftime')
                else str(day_stat['date'])
            )
            chart_data['daily_trends']['duration_data'].append(day_stat.get('total_duration', 0))
            chart_data['daily_trends']['count_data'].append(day_stat.get('stopping_count', 0))
            chart_data['daily_trends']['tonnage_data'].append(day_stat.get('avg_tonnage', 0))

    # En problemli cihazlar (Top 10)
    if 'problematic_devices' in trends:
        for device in trends['problematic_devices'][:10]:
            chart_data['device_chart']['labels'].append(device.get('device_name', 'N/A'))
            chart_data['device_chart']['data'].append(device.get('total_duration', 0))

    # Vardiya analizi
    if 'shift_analysis' in trends:
        for shift in trends['shift_analysis']:
            shift_name = shift.get('shift', 'N/A')
            # Vardiya isimlerini Türkçe'ye çevir
            shift_labels = {
                '00:00-08:00': 'Gece',
                '08:00-16:00': 'Gündüz',
                '16:00-00:00': 'Akşam'
            }
            chart_data['shift_chart']['labels'].append(shift_labels.get(shift_name, shift_name))
            chart_data['shift_chart']['data'].append(shift.get('total_duration', 0))

    # Duruş türü analizi
    if 'type_analysis' in trends:
        for stop_type in trends['type_analysis']:
            chart_data['type_chart']['labels'].append(stop_type.get('stop_type', 'N/A'))
            chart_data['type_chart']['data'].append(stop_type.get('total_duration', 0))

    return chart_data


@bp.route('/analytics/export-model-data')
@login_required
def export_model_data():
    """Model verilerini export et"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        ml_service = MLAnalyticsService()
        df = ml_service.prepare_stopping_data(days_back=180)  # 6 aylık veri

        if df.empty:
            return jsonify({
                'success': False,
                'message': 'Export edilecek veri bulunamadı'
            })

        # CSV formatında export
        import tempfile
        import os

        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8')
        df.to_csv(temp_file.name, index=False, encoding='utf-8-sig')  # Excel uyumluluğu için BOM
        temp_file.close()

        return jsonify({
            'success': True,
            'message': f'{len(df)} kayıt export edildi',
            'filename': os.path.basename(temp_file.name),
            'records_count': len(df),
            'file_size_kb': round(os.path.getsize(temp_file.name) / 1024, 2)
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Export hatası: {str(e)}'
        }), 500


@bp.route('/analytics/model-info')
@login_required
def model_info():
    """Mevcut model bilgileri"""
    if not current_user.can_edit():
        return jsonify({'error': 'Yetkisiz erişim'}), 403

    try:
        import joblib
        import os
        from datetime import datetime

        model_path = os.path.join('ml_models', 'duration_prediction_model.pkl')

        if not os.path.exists(model_path):
            return jsonify({
                'success': False,
                'message': 'Model henüz eğitilmemiş',
                'model_exists': False
            })

        # Model bilgilerini yükle
        model_data = joblib.load(model_path)

        # Dosya bilgileri
        file_stat = os.stat(model_path)
        created_time = datetime.fromtimestamp(file_stat.st_mtime)
        file_size_kb = round(file_stat.st_size / 1024, 2)

        return jsonify({
            'success': True,
            'model_exists': True,
            'model_info': {
                'created_at': created_time.strftime('%d.%m.%Y %H:%M'),
                'file_size_kb': file_size_kb,
                'feature_count': len(model_data.get('feature_columns', [])),
                'features': model_data.get('feature_columns', []),
                'metrics': model_data.get('metrics', {}),
                'model_type': 'Random Forest Regressor',
                'training_data_period': '90 gün'
            },
            'feature_importance': model_data.get('feature_importance', pd.DataFrame()).head(10).to_dict(
                'records') if 'feature_importance' in model_data else []
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Model bilgisi alınırken hata: {str(e)}'
        }), 500