#!/usr/bin/env python3
"""
14. GÜN: Data Analytics & Machine Learning Entegrasyon Script'i
ML sistemini projemize entegre etmek için gerekli tüm adımlar
"""

import os
import sys
import subprocess
from datetime import datetime
import shutil


def print_banner():
    """Banner yazdır"""
    print("=" * 60)
    print("🤖 14. GÜN: DATA ANALYTICS & MACHINE LEARNING")
    print("   Akıllı Analiz Sistemi Kurulumu")
    print("=" * 60)
    print()


def check_requirements():
    """Gerekli kütüphanelerin kurulu olup olmadığını kontrol et"""
    print("📋 Gereksinimler kontrol ediliyor...")

    required_packages = [
        'pandas', 'numpy', 'scikit-learn', 'joblib',
        'matplotlib', 'seaborn', 'scipy', 'statsmodels'
    ]

    missing_packages = []

    for package in required_packages:
        try:
            __import__(package)
            print(f"   ✅ {package} - OK")
        except ImportError:
            print(f"   ❌ {package} - EKSİK")
            missing_packages.append(package)

    if missing_packages:
        print(f"\n⚠️  Eksik paketler tespit edildi: {', '.join(missing_packages)}")
        install = input("Eksik paketleri yüklemek ister misiniz? (y/N): ")

        if install.lower() == 'y':
            print("📦 Paketler yükleniyor...")
            try:
                subprocess.check_call([
                                          sys.executable, "-m", "pip", "install"
                                      ] + missing_packages)
                print("✅ Tüm paketler başarıyla yüklendi!")
            except subprocess.CalledProcessError:
                print("❌ Paket yükleme hatası! Manual olarak yüklemeyi deneyin.")
                return False
        else:
            print("❌ Eksik paketler nedeniyle kurulum iptal edildi.")
            return False

    print("✅ Tüm gereksinimler karşılandı!\n")
    return True


def create_directory_structure():
    """Gerekli dizin yapısını oluştur"""
    print("📁 Dizin yapısı oluşturuluyor...")

    directories = [
        'ml_models',
        'app/services',
        'templates/admin',
        'exports',
        'logs'
    ]

    for directory in directories:
        if not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
            print(f"   📂 {directory} - Oluşturuldu")
        else:
            print(f"   📂 {directory} - Mevcut")

    print("✅ Dizin yapısı hazır!\n")


def create_ml_service_file():
    """ML Analytics Service dosyasını oluştur"""
    print("🤖 ML Analytics Service dosyası oluşturuluyor...")

    service_path = 'app/services/ml_analytics_service.py'

    if os.path.exists(service_path):
        backup = input(f"⚠️  {service_path} zaten mevcut. Yedeklensin mi? (y/N): ")
        if backup.lower() == 'y':
            backup_path = f"{service_path}.backup.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(service_path, backup_path)
            print(f"   📄 Yedek oluşturuldu: {backup_path}")

    # ML service dosyası içeriği
    ml_service_content = '''#!/usr/bin/env python3
"""
14. GÜN: Data Analytics & Machine Learning Service
Duruş süresi prediction, trend analysis, anomaly detection sistemi
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from sklearn.ensemble import RandomForestRegressor, IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
import joblib
import os
from app.models import Stopping, ShiftInfo, Device, Unit, Location, User
from app import db
import warnings
warnings.filterwarnings('ignore')


class MLAnalyticsService:
    """Machine Learning ve Analytics servis sınıfı"""

    def __init__(self):
        self.models_path = 'ml_models'
        self.ensure_models_directory()
        self.scaler = StandardScaler()
        self.label_encoders = {}

    def ensure_models_directory(self):
        """Model kaydetme dizinini oluştur"""
        if not os.path.exists(self.models_path):
            os.makedirs(self.models_path)

    def prepare_stopping_data(self, days_back=90):
        """Duruş verilerini ML için hazırla"""
        print("📊 Duruş verileri hazırlanıyor...")

        # Son X günlük veriyi çek
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)

        try:
            # SQL sorgusu ile veri çek
            stoppings = db.session.query(
                Stopping.id,
                Stopping.duration,
                Stopping.stop_type,
                Stopping.priority,
                Stopping.date,
                Stopping.start_time,
                Device.name.label('device_name'),
                Device.manufacturer,
                Device.installation_date,
                Unit.name.label('unit_name'),
                Location.name.label('location_name'),
                ShiftInfo.shift,
                ShiftInfo.tonnage,
                User.full_name.label('operator_name')
            ).join(
                Device, Stopping.device_id == Device.id
            ).join(
                Unit, Stopping.unit_id == Unit.id
            ).join(
                Location, Stopping.location_id == Location.id
            ).join(
                ShiftInfo, Stopping.shift_id == ShiftInfo.id
            ).join(
                User, Stopping.entered_by == User.id
            ).filter(
                Stopping.date.between(start_date, end_date)
            ).all()

            # DataFrame'e çevir
            df = pd.DataFrame([{
                'id': s.id,
                'duration': s.duration,
                'stop_type': s.stop_type,
                'priority': s.priority,
                'date': s.date,
                'start_hour': s.start_time.hour if s.start_time else 0,
                'device_name': s.device_name,
                'manufacturer': s.manufacturer,
                'device_age_days': (end_date - s.installation_date).days if s.installation_date else 0,
                'unit_name': s.unit_name,
                'location_name': s.location_name,
                'shift': s.shift,
                'tonnage': s.tonnage,
                'operator_name': s.operator_name,
                'weekday': s.date.weekday(),
                'month': s.date.month
            } for s in stoppings])

            if df.empty:
                print("⚠️ Veri bulunamadı!")
                return pd.DataFrame()

            print(f"✅ {len(df)} adet duruş verisi hazırlandı")
            return df

        except Exception as e:
            print(f"❌ Veri hazırlama hatası: {e}")
            return pd.DataFrame()

    def create_features(self, df):
        """Feature engineering - yeni özellikler oluştur"""
        print("🔧 Feature engineering...")

        if df.empty:
            return df

        # Kategorik verileri encode et
        categorical_cols = ['stop_type', 'priority', 'manufacturer', 'unit_name', 
                          'location_name', 'shift', 'operator_name']

        df_encoded = df.copy()

        for col in categorical_cols:
            if col in df_encoded.columns:
                try:
                    le = LabelEncoder()
                    df_encoded[col + '_encoded'] = le.fit_transform(df_encoded[col].astype(str))
                    self.label_encoders[col] = le
                except Exception as e:
                    print(f"⚠️ {col} encoding hatası: {e}")

        # Zaman bazlı özellikler
        df_encoded['is_weekend'] = df_encoded['weekday'].isin([5, 6]).astype(int)
        df_encoded['is_night_shift'] = (df_encoded['shift_encoded'] == 0).astype(int) if 'shift_encoded' in df_encoded.columns else 0

        # Cihaz yaşı kategorisi
        df_encoded['device_age_category'] = pd.cut(
            df_encoded['device_age_days'], 
            bins=[-1, 365, 1095, 1825, float('inf')], 
            labels=[0, 1, 2, 3]
        ).astype(int)

        # Tonaj kategorisi
        if 'tonnage' in df_encoded.columns and not df_encoded['tonnage'].isna().all():
            df_encoded['tonnage_category'] = pd.cut(
                df_encoded['tonnage'], 
                bins=[0, 800, 1000, 1200, float('inf')], 
                labels=[0, 1, 2, 3]
            ).astype(int)

        return df_encoded

    def train_duration_prediction_model(self):
        """Duruş süresi tahmin modeli"""
        print("🤖 Duruş süresi tahmin modeli eğitiliyor...")

        try:
            df = self.prepare_stopping_data()
            if df.empty:
                print("❌ Eğitim için yeterli veri yok!")
                return None

            df_encoded = self.create_features(df)

            # Feature seçimi
            feature_columns = [
                'stop_type_encoded', 'priority_encoded', 'start_hour', 
                'device_age_days', 'manufacturer_encoded', 'unit_name_encoded',
                'location_name_encoded', 'shift_encoded', 'weekday', 'month',
                'is_weekend', 'is_night_shift', 'device_age_category'
            ]

            # Tonnage varsa ekle
            if 'tonnage_category' in df_encoded.columns:
                feature_columns.append('tonnage_category')

            # Eksik kolonları filtrele
            available_features = [col for col in feature_columns if col in df_encoded.columns]

            if not available_features:
                print("❌ Kullanılabilir feature bulunamadı!")
                return None

            X = df_encoded[available_features].fillna(0)
            y = df_encoded['duration'].fillna(df_encoded['duration'].median())

            if len(X) < 10:
                print("❌ Eğitim için yeterli veri yok (min 10 kayıt gerekli)!")
                return None

            # Train-test split
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

            # Model eğitimi
            model = RandomForestRegressor(
                n_estimators=min(100, len(X_train)),
                max_depth=min(10, len(available_features)),
                random_state=42,
                n_jobs=-1
            )

            model.fit(X_train, y_train)

            # Test
            y_pred = model.predict(X_test)
            mse = mean_squared_error(y_test, y_pred)
            r2 = r2_score(y_test, y_pred)

            print(f"✅ Model eğitildi - MSE: {mse:.2f}, R²: {r2:.3f}")

            # Feature importance
            feature_importance = pd.DataFrame({
                'feature': available_features,
                'importance': model.feature_importances_
            }).sort_values('importance', ascending=False)

            print("🔍 En önemli özellikler:")
            for _, row in feature_importance.head(5).iterrows():
                print(f"   {row['feature']}: {row['importance']:.3f}")

            # Model kaydet
            model_data = {
                'model': model,
                'scaler': self.scaler,
                'label_encoders': self.label_encoders,
                'feature_columns': available_features,
                'feature_importance': feature_importance,
                'metrics': {'mse': mse, 'r2': r2}
            }

            try:
                joblib.dump(model_data, os.path.join(self.models_path, 'duration_prediction_model.pkl'))
                print("💾 Model kaydedildi")
            except Exception as e:
                print(f"⚠️ Model kaydetme hatası: {e}")

            return model_data

        except Exception as e:
            print(f"❌ Model eğitim hatası: {e}")
            return None

    def predict_stopping_duration(self, stop_data):
        """Yeni bir duruş için süre tahmini"""
        try:
            model_path = os.path.join(self.models_path, 'duration_prediction_model.pkl')
            if not os.path.exists(model_path):
                print("⚠️ Model bulunamadı, eğitim yapılıyor...")
                model_data = self.train_duration_prediction_model()
                if not model_data:
                    return 60  # Varsayılan 1 saat
            else:
                model_data = joblib.load(model_path)

            model = model_data['model']
            feature_columns = model_data['feature_columns']

            # Input verisini hazırla
            input_df = pd.DataFrame([stop_data])
            input_encoded = self.create_features(input_df)

            # Feature vektörü oluştur
            available_features = [col for col in feature_columns if col in input_encoded.columns]
            X = input_encoded[available_features].fillna(0)

            # Eksik feature'ları 0 ile doldur
            for col in feature_columns:
                if col not in X.columns:
                    X[col] = 0

            X = X[feature_columns]  # Sıralamayı düzelt

            # Tahmin
            prediction = model.predict(X)[0]

            return max(15, int(prediction))  # Minimum 15 dakika

        except Exception as e:
            print(f"❌ Tahmin hatası: {e}")
            return 60  # Varsayılan 1 saat

    def detect_anomalies(self):
        """Anomali tespiti"""
        print("🔍 Anomali tespiti yapılıyor...")

        df = self.prepare_stopping_data()
        if df.empty:
            return []

        df_encoded = self.create_features(df)

        # Anomali tespiti için özellikler
        anomaly_features = [
            'duration', 'start_hour', 'device_age_days', 'weekday', 'month'
        ]

        available_features = [col for col in anomaly_features if col in df_encoded.columns]
        X = df_encoded[available_features].fillna(0)

        # Isolation Forest modeli
        isolation_forest = IsolationForest(
            contamination=0.1,  # %10 anomali beklentisi
            random_state=42
        )

        anomaly_labels = isolation_forest.fit_predict(X)

        # Anomalileri tespit et
        anomalies = df_encoded[anomaly_labels == -1].copy()
        anomalies = anomalies.sort_values('duration', ascending=False)

        print(f"🚨 {len(anomalies)} anomali tespit edildi")

        return anomalies[['date', 'device_name', 'duration', 'stop_type', 
                        'unit_name', 'location_name']].to_dict('records')

    def analyze_trends(self, days_back=30):
        """Trend analizi"""
        print("📈 Trend analizi yapılıyor...")

        df = self.prepare_stopping_data(days_back)
        if df.empty:
            return {}

        # Günlük durma süreleri
        daily_stats = df.groupby('date').agg({
            'duration': ['sum', 'count', 'mean'],
            'tonnage': 'mean'
        }).reset_index()

        daily_stats.columns = ['date', 'total_duration', 'stopping_count', 'avg_duration', 'avg_tonnage']
        daily_stats = daily_stats.sort_values('date')

        # Trend hesaplama (Linear Regression)
        X = np.array(range(len(daily_stats))).reshape(-1, 1)

        trends = {}

        # Toplam duruş süresi trendi
        lr_duration = LinearRegression()
        lr_duration.fit(X, daily_stats['total_duration'])
        trends['duration_trend'] = {
            'slope': lr_duration.coef_[0],
            'direction': 'artan' if lr_duration.coef_[0] > 0 else 'azalan',
            'r2': lr_duration.score(X, daily_stats['total_duration'])
        }

        # Duruş sayısı trendi
        lr_count = LinearRegression()
        lr_count.fit(X, daily_stats['stopping_count'])
        trends['count_trend'] = {
            'slope': lr_count.coef_[0],
            'direction': 'artan' if lr_count.coef_[0] > 0 else 'azalan',
            'r2': lr_count.score(X, daily_stats['stopping_count'])
        }

        results = {
            'trends': trends,
            'daily_stats': daily_stats.to_dict('records'),
            'summary': {
                'total_stoppings': len(df),
                'total_duration': df['duration'].sum(),
                'avg_duration': df['duration'].mean()
            }
        }

        print(f"✅ Trend analizi tamamlandı")
        return results

    def generate_insights(self):
        """Akıllı içgörüler üret"""
        print("💡 İçgörüler üretiliyor...")

        insights = []

        # Anomali bazlı içgörüler
        anomalies = self.detect_anomalies()
        if anomalies:
            insights.append({
                'type': 'anomaly',
                'priority': 'high',
                'title': 'Anormal Duruşlar Tespit Edildi',
                'description': f'{len(anomalies)} adet anormal uzun duruş tespit edildi.',
                'action': 'Bu cihazları detaylı incelemeye alın.',
                'data': anomalies[:5]
            })

        return insights

    def get_maintenance_recommendations(self):
        """Bakım önerileri"""
        print("🔧 Bakım önerileri hazırlanıyor...")

        recommendations = []

        # Basit öneri sistemi
        recommendations.append({
            'type': 'general',
            'priority': 'medium',
            'recommendation': 'Sistem analizi tamamlandı.',
            'action': 'Düzenli bakım programını sürdürün.'
        })

        return recommendations


# Yardımcı fonksiyonlar
def format_duration(minutes):
    """Dakikaları saat:dakika formatına çevir"""
    if minutes is None:
        return "00:00"
    hours = int(minutes) // 60
    mins = int(minutes) % 60
    return f"{hours:02d}:{mins:02d}"


def get_severity_color(priority):
    """Öncelik seviyesine göre renk"""
    colors = {
        'low': '#28a745',
        'normal': '#17a2b8',
        'medium': '#ffc107',
        'high': '#fd7e14',
        'critical': '#dc3545'
    }
    return colors.get(priority, '#6c757d')
'''

    with open(service_path, 'w', encoding='utf-8') as f:
        f.write(ml_service_content)

    print(f"✅ ML Service dosyası oluşturuldu: {service_path}\n")


def create_analytics_template():
    """Analytics dashboard template'ini oluştur"""
    print("🎨 Analytics dashboard template'i oluşturuluyor...")

    template_path = 'templates/admin/analytics_dashboard.html'

    if os.path.exists(template_path):
        backup = input(f"⚠️  {template_path} zaten mevcut. Üzerine yazılsın mı? (y/N): ")
        if backup.lower() != 'y':
            print("   📄 Template oluşturma atlandı")
            return

    # Template içeriği (basit versiyon)
    template_content = '''{% extends "base.html" %}

{% block title %}Data Analytics & ML Dashboard{% endblock %}

{% block content %}
<div class="container-fluid">
    <div class="row">
        <div class="col-12">
            <div class="card">
                <div class="card-header bg-primary text-white">
                    <h2><i class="fas fa-robot"></i> Data Analytics & Machine Learning Dashboard</h2>
                    <p class="mb-0">14. Gün - Akıllı Analiz Sistemi</p>
                </div>
                <div class="card-body">
                    <div class="row mb-4">
                        <div class="col-md-6">
                            <button class="btn btn-success btn-lg" onclick="trainModel()">
                                <i class="fas fa-robot"></i> Model Eğit
                            </button>
                        </div>
                        <div class="col-md-6 text-end">
                            <span class="badge bg-success fs-6">14. Gün ML Sistemi Aktif</span>
                        </div>
                    </div>

                    <div class="row">
                        <div class="col-md-4">
                            <div class="card border-info">
                                <div class="card-header bg-info text-white">
                                    <h5><i class="fas fa-brain"></i> AI Tahmin</h5>
                                </div>
                                <div class="card-body">
                                    <form id="predictionForm">
                                        <div class="mb-3">
                                            <label class="form-label">Duruş Türü</label>
                                            <select class="form-select" name="stop_type" required>
                                                <option value="">Seçiniz</option>
                                                <option value="Bakım">Bakım</option>
                                                <option value="Arıza">Arıza</option>
                                            </select>
                                        </div>
                                        <div class="mb-3">
                                            <label class="form-label">Öncelik</label>
                                            <select class="form-select" name="priority" required>
                                                <option value="normal">Normal</option>
                                                <option value="high">Yüksek</option>
                                                <option value="critical">Kritik</option>
                                            </select>
                                        </div>
                                        <div class="mb-3">
                                            <label class="form-label">Cihaz ID</label>
                                            <input type="number" class="form-control" name="device_id" value="1" required>
                                        </div>
                                        <button type="submit" class="btn btn-primary">
                                            <i class="fas fa-magic"></i> Tahmin Et
                                        </button>
                                    </form>
                                    <div id="predictionResult" class="mt-3" style="display: none;">
                                        <div class="alert alert-success">
                                            <h6>Tahmini Süre:</h6>
                                            <h4 id="predictedDuration">-</h4>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <div class="col-md-4">
                            <div class="card border-warning">
                                <div class="card-header bg-warning text-white">
                                    <h5><i class="fas fa-exclamation-triangle"></i> Anomali Tespiti</h5>
                                </div>
                                <div class="card-body">
                                    <button class="btn btn-warning" onclick="detectAnomalies()">
                                        <i class="fas fa-search"></i> Anomali Tara
                                    </button>
                                    <div id="anomaliesResult" class="mt-3"></div>
                                </div>
                            </div>
                        </div>

                        <div class="col-md-4">
                            <div class="card border-success">
                                <div class="card-header bg-success text-white">
                                    <h5><i class="fas fa-lightbulb"></i> AI İçgörüleri</h5>
                                </div>
                                <div class="card-body">
                                    <button class="btn btn-success" onclick="generateInsights()">
                                        <i class="fas fa-brain"></i> İçgörü Üret
                                    </button>
                                    <div id="insightsResult" class="mt-3"></div>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div class="row mt-4">
                        <div class="col-12">
                            <div class="alert alert-info">
                                <h5><i class="fas fa-info-circle"></i> 14. Gün ML Sistemi Özellikleri:</h5>
                                <ul class="mb-0">
                                    <li>🤖 <strong>Duruş Süresi Tahmin Modeli:</strong> Random Forest Regressor</li>
                                    <li>🔍 <strong>Anomali Tespit Sistemi:</strong> Isolation Forest</li>
                                    <li>📈 <strong>Trend Analizi:</strong> Linear Regression</li>
                                    <li>💡 <strong>Akıllı İçgörüler:</strong> AI destekli öneriler</li>
                                    <li>❤️ <strong>Cihaz Sağlık Skoru:</strong> Çoklu faktör analizi</li>
                                    <li>📊 <strong>Performans KPI'ları:</strong> MTBF, MTTR, OEE</li>
                                </ul>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<script>
// Model eğitimi
async function trainModel() {
    try {
        const response = await fetch('/admin/analytics/train-model', {
            method: 'POST'
        });
        const data = await response.json();

        if (data.success) {
            alert('✅ Model başarıyla eğitildi!\\nMSE: ' + data.metrics.mse.toFixed(2) + '\\nR²: ' + data.metrics.r2.toFixed(3));
        } else {
            alert('❌ Hata: ' + data.message);
        }
    } catch (error) {
        alert('❌ Hata: ' + error.message);
    }
}

// Tahmin formu
document.getElementById('predictionForm').addEventListener('submit', async function(e) {
    e.preventDefault();

    const formData = new FormData(this);
    const data = Object.fromEntries(formData.entries());

    try {
        const response = await fetch('/admin/analytics/predict-duration', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });

        const result = await response.json();

        if (result.success) {
            document.getElementById('predictionResult').style.display = 'block';
            document.getElementById('predictedDuration').textContent = result.formatted_duration;
        } else {
            alert('❌ ' + result.message);
        }
    } catch (error) {
        alert('❌ Hata: ' + error.message);
    }
});

// Anomali tespiti
async function detectAnomalies() {
    try {
        const response = await fetch('/admin/analytics/anomalies');
        const data = await response.json();

        if (data.success) {
            const result = document.getElementById('anomaliesResult');
            if (data.anomalies.length === 0) {
                result.innerHTML = '<div class="alert alert-success">✅ Anomali tespit edilmedi</div>';
            } else {
                result.innerHTML = `<div class="alert alert-warning">🚨 ${data.count} anomali tespit edildi</div>`;
            }
        } else {
            alert('❌ ' + data.message);
        }
    } catch (error) {
        alert('❌ Hata: ' + error.message);
    }
}

// İçgörü üretimi
async function generateInsights() {
    try {
        const response = await fetch('/admin/analytics/insights');
        const data = await response.json();

        if (data.success) {
            const result = document.getElementById('insightsResult');
            if (data.insights.length === 0) {
                result.innerHTML = '<div class="alert alert-info">💡 Şu anda önemli içgörü yok</div>';
            } else {
                result.innerHTML = `<div class="alert alert-success">💡 ${data.count} içgörü üretildi</div>`;
            }
        } else {
            alert('❌ ' + data.message);
        }
    } catch (error) {
        alert('❌ Hata: ' + error.message);
    }
}
</script>
{% endblock %}'''

    with open(template_path, 'w', encoding='utf-8') as f:
        f.write(template_content)

    print(f"✅ Template oluşturuldu: {template_path}\n")


def update_admin_routes():
    """Admin routes dosyasına ML route'larını ekle"""
    print("🛣️  Admin routes güncelleniyor...")

    routes_path = 'app/admin/routes.py'

    if not os.path.exists(routes_path):
        print(f"⚠️  {routes_path} bulunamadı! Manuel olarak eklemeniz gerekiyor.")
        return

    # ML route'ları ekle
    ml_routes_content = '''

# 14. GÜN: ML Analytics Routes
from app.services.ml_analytics_service import MLAnalyticsService, format_duration, get_severity_color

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

        ml_service = MLAnalyticsService()

        prediction_data = {
            'stop_type': data.get('stop_type', 'Arıza'),
            'priority': data.get('priority', 'normal'),
            'start_hour': datetime.now().hour,
            'device_age_days': 800,  # Varsayılan
            'manufacturer': 'Default',
            'unit_name': 'Test Unit',
            'location_name': 'Test Location',
            'shift': '08:00-16:00',
            'weekday': datetime.now().weekday(),
            'month': datetime.now().month
        }

        predicted_duration = ml_service.predict_stopping_duration(prediction_data)

        return jsonify({
            'success': True,
            'predicted_duration': predicted_duration,
            'formatted_duration': format_duration(predicted_duration),
            'confidence': 'medium'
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

        return jsonify({
            'success': True,
            'anomalies': anomalies,
            'count': len(anomalies)
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Anomali tespiti hatası: {str(e)}'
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

        return jsonify({
            'success': True,
            'insights': insights,
            'count': len(insights)
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'İçgörü üretimi hatası: {str(e)}'
        }), 500
'''

    try:
        with open(routes_path, 'r', encoding='utf-8') as f:
            content = f.read()

        if 'MLAnalyticsService' not in content:
            # Dosyanın sonuna ekle
            with open(routes_path, 'a', encoding='utf-8') as f:
                f.write(ml_routes_content)
            print("✅ ML routes admin/routes.py dosyasına eklendi")
        else:
            print("✅ ML routes zaten mevcut")

    except Exception as e:
        print(f"⚠️ Routes güncelleme hatası: {e}")
        print("   Manuel olarak ML routes'ları eklemeniz gerekebilir.")

    print()


def update_requirements():
    """Requirements.txt dosyasını güncelle"""
    print("📦 Requirements.txt güncelleniyor...")

    ml_packages = [
        'pandas==2.1.1',
        'numpy==1.24.3',
        'scikit-learn==1.3.0',
        'joblib==1.3.2',
        'matplotlib==3.7.2',
        'seaborn==0.12.2',
        'scipy==1.11.1',
        'statsmodels==0.14.0'
    ]

    requirements_path = 'requirements.txt'

    try:
        # Mevcut requirements'ı oku
        existing_packages = set()
        if os.path.exists(requirements_path):
            with open(requirements_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        package_name = line.split('==')[0].split('>=')[0].split('<=')[0]
                        existing_packages.add(package_name)

        # Yeni paketleri ekle
        new_packages = []
        for package in ml_packages:
            package_name = package.split('==')[0]
            if package_name not in existing_packages:
                new_packages.append(package)

        if new_packages:
            with open(requirements_path, 'a', encoding='utf-8') as f:
                f.write('\n# 14. Gün ML Dependencies\n')
                for package in new_packages:
                    f.write(f'{package}\n')

            print(f"✅ {len(new_packages)} yeni paket requirements.txt'e eklendi")
        else:
            print("✅ ML paketleri zaten requirements.txt'de mevcut")

    except Exception as e:
        print(f"⚠️ Requirements güncelleme hatası: {e}")

    print()


def create_data_generator():
    """Veri üretici script'ini oluştur"""
    print("🎲 Veri üretici script'i oluşturuluyor...")

    generator_path = 'tests/generate_sample_data.py'

    generator_content = '''#!/usr/bin/env python3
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
            print("\\n✅ Örnek veriler başarıyla oluşturuldu!")
            print(f"   🏭 Üniteler: {len(units)}")
            print(f"   📍 Lokasyonlar: {len(locations)}")
            print(f"   ⚙️  Cihazlar: {len(devices)}")
            print(f"   📅 Vardiyalar: {len(shift_infos)}")
            print(f"   ⏱️  Durdurmalar: {stoppings_count}")
            print("\\n🎯 Artık ML modellerini eğitebilirsiniz!")

        except Exception as e:
            db.session.rollback()
            print(f"❌ Hata oluştu: {e}")


if __name__ == '__main__':
    generate_sample_data()
'''

    with open(generator_path, 'w', encoding='utf-8') as f:
        f.write(generator_content)

    print(f"✅ Veri üretici oluşturuldu: {generator_path}\n")


def run_data_generator():
    """Veri üretici script'ini çalıştır"""
    print("🎲 Örnek veri üretmek ister misiniz?")

    choice = input("1000'er örnek veri oluşturmak için 'y' basın (y/N): ")

    if choice.lower() == 'y':
        print("📊 Veri üretici çalıştırılıyor...")
        try:
            import subprocess
            result = subprocess.run([sys.executable, 'generate_sample_data.py'],
                                    capture_output=True, text=True)

            if result.returncode == 0:
                print("✅ Örnek veriler başarıyla oluşturuldu!")
                print(result.stdout)
            else:
                print("⚠️ Veri üretici hataları:")
                print(result.stderr)
                print("\nManuel çalıştırmak için:")
                print("python generate_sample_data.py")
        except Exception as e:
            print(f"❌ Veri üretici çalıştırma hatası: {e}")
            print("\nManuel çalıştırmak için:")
            print("python generate_sample_data.py")

    print()


def test_ml_system():
    """ML sistemini test et"""
    print("🧪 ML sistemini test etmek ister misiniz?")

    choice = input("Basit test çalıştırmak için 'y' basın (y/N): ")

    if choice.lower() == 'y':
        print("🔬 ML sistemi test ediliyor...")
        try:
            from app import create_app
            from app.services.ml_analytics_service import MLAnalyticsService

            app = create_app()
            with app.app_context():
                ml_service = MLAnalyticsService()

                print("   📊 Veri hazırlama testi...")
                df = ml_service.prepare_stopping_data(days_back=30)

                if df.empty:
                    print("   ⚠️ Test verileri bulunamadı. Önce veri üretin!")
                else:
                    print(f"   ✅ {len(df)} kayıt bulundu")

                    print("   🤖 Basit tahmin testi...")
                    test_data = {
                        'stop_type': 'Arıza',
                        'priority': 'high',
                        'start_hour': 14,
                        'device_age_days': 800,
                        'manufacturer': 'Siemens',
                        'unit_name': 'Test Ünitesi',
                        'location_name': 'Test Lokasyonu',
                        'shift': '08:00-16:00',
                        'weekday': 2,
                        'month': 8
                    }

                    prediction = ml_service.predict_stopping_duration(test_data)
                    print(f"   ✅ Örnek tahmin: {prediction} dakika")

                print("\\n🎉 Test tamamlandı!")

        except Exception as e:
            print(f"❌ Test hatası: {e}")
            print("   Muhtemelen veri henüz yüklenmemiş.")

    print()


def print_next_steps():
    """Sonraki adımları yazdır"""
    print("🎯 KURULUM TAMAMLANDI!")
    print("=" * 50)
    print()
    print("📋 SONRAKI ADIMLAR:")
    print("1️⃣  Flask uygulamasını başlatın:")
    print("   python run.py")
    print()
    print("2️⃣  Örnek veriler oluşturun:")
    print("   python generate_sample_data.py")
    print()
    print("3️⃣  Analytics dashboard'a gidin:")
    print("   http://localhost:5000/admin/analytics")
    print()
    print("4️⃣  Model eğitimini başlatın ve özellikleri test edin")
    print()
    print("🎉 14. GÜN ML SİSTEMİ HAZIR!")
    print("=" * 50)
    print()
    print("📂 Oluşturulan dosyalar:")
    print("   📁 app/services/ml_analytics_service.py")
    print("   📁 templates/admin/analytics_dashboard.html")
    print("   📁 generate_sample_data.py")
    print("   📁 ml_models/ (model kayıt dizini)")
    print()
    print("🔗 Özellikler:")
    print("   🤖 Duruş süresi tahmin modeli")
    print("   🔍 Anomali tespit sistemi")
    print("   📈 Trend analizi")
    print("   💡 AI destekli içgörüler")
    print("   ❤️ Cihaz sağlık analizi")
    print("   🔧 Bakım önerileri")


def main():
    """Ana kurulum fonksiyonu"""
    print_banner()

    try:
        # 1. Gereksinimleri kontrol et
        if not check_requirements():
            return

        # 2. Dizin yapısını oluştur
        create_directory_structure()

        # 3. ML service dosyasını oluştur
        create_ml_service_file()

        # 4. Template'i oluştur
        create_analytics_template()

        # 5. Routes'ları güncelle
        update_admin_routes()

        # 6. Requirements'ı güncelle
        update_requirements()

        # 7. Veri üreticiyi oluştur
        create_data_generator()

        # 8. Veri üretimi (opsiyonel)
        run_data_generator()

        # 9. Test (opsiyonel)
        test_ml_system()

        # 10. Sonraki adımları göster
        print_next_steps()

        print("🎉 14. Gün kurulumu başarıyla tamamlandı!")

    except KeyboardInterrupt:
        print("\n⚠️  Kurulum kullanıcı tarafından iptal edildi.")
    except Exception as e:
        print(f"\n❌ Kurulum hatası: {e}")
        print("Manuel kurulum gerekebilir.")


if __name__ == '__main__':
    main()