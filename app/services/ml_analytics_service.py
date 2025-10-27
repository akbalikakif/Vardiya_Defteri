#!/usr/bin/env python3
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

    def create_features(self, df):
        """Feature engineering - yeni özellikler oluştur"""
        print("🔧 Feature engineering...")

        # Kategorik verileri encode et
        categorical_cols = ['stop_type', 'priority', 'manufacturer', 'unit_name',
                            'location_name', 'shift', 'operator_name']

        df_encoded = df.copy()

        for col in categorical_cols:
            if col in df_encoded.columns:
                le = LabelEncoder()
                df_encoded[col + '_encoded'] = le.fit_transform(df_encoded[col].astype(str))
                self.label_encoders[col] = le

        # Zaman bazlı özellikler
        df_encoded['is_weekend'] = df_encoded['weekday'].isin([5, 6]).astype(int)
        df_encoded['is_night_shift'] = df_encoded['shift_encoded'].apply(lambda x: 1 if x == 0 else 0)

        # Cihaz yaşı kategorisi
        df_encoded['device_age_category'] = pd.cut(
            df_encoded['device_age_days'],
            bins=[-1, 365, 1095, 1825, float('inf')],
            labels=[0, 1, 2, 3]
        ).astype(int)

        # Tonaj kategorisi
        if 'tonnage' in df_encoded.columns:
            df_encoded['tonnage_category'] = pd.cut(
                df_encoded['tonnage'],
                bins=[0, 800, 1000, 1200, float('inf')],
                labels=[0, 1, 2, 3]
            ).astype(int)

        return df_encoded

    def train_duration_prediction_model(self):
        """Duruş süresi tahmin modeli"""
        print("🤖 Duruş süresi tahmin modeli eğitiliyor...")

        df = self.prepare_stopping_data()
        if df.empty:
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

        X = df_encoded[available_features].fillna(0)
        y = df_encoded['duration'].fillna(df_encoded['duration'].median())

        # Train-test split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        # Model eğitimi
        model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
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

        joblib.dump(model_data, os.path.join(self.models_path, 'duration_prediction_model.pkl'))
        print("💾 Model kaydedildi")

        return model_data

    def predict_stopping_duration(self, stop_data):
        """Yeni bir duruş için süre tahmini"""
        try:
            model_path = os.path.join(self.models_path, 'duration_prediction_model.pkl')
            if not os.path.exists(model_path):
                print("⚠️ Model bulunamadı, eğitim yapılıyor...")
                self.train_duration_prediction_model()

            model_data = joblib.load(model_path)
            model = model_data['model']
            feature_columns = model_data['feature_columns']

            # Input verisini hazırla
            input_df = pd.DataFrame([stop_data])
            input_encoded = self.create_features(input_df)

            # Feature vektörü oluştur
            X = input_encoded[feature_columns].fillna(0)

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

        # Üretim trendi (tonnage)
        if not daily_stats['avg_tonnage'].isna().all():
            lr_tonnage = LinearRegression()
            lr_tonnage.fit(X, daily_stats['avg_tonnage'].fillna(daily_stats['avg_tonnage'].mean()))
            trends['tonnage_trend'] = {
                'slope': lr_tonnage.coef_[0],
                'direction': 'artan' if lr_tonnage.coef_[0] > 0 else 'azalan',
                'r2': lr_tonnage.score(X, daily_stats['avg_tonnage'].fillna(daily_stats['avg_tonnage'].mean()))
            }

        # Cihaz bazlı analiz
        device_stats = df.groupby('device_name').agg({
            'duration': ['sum', 'count', 'mean'],
            'date': ['min', 'max']
        }).reset_index()

        device_stats.columns = ['device_name', 'total_duration', 'stopping_count',
                                'avg_duration', 'first_stop', 'last_stop']

        # En problemli cihazlar
        problematic_devices = device_stats.sort_values('total_duration', ascending=False).head(10)

        # Vardiya analizi
        shift_stats = df.groupby('shift').agg({
            'duration': ['sum', 'count', 'mean']
        }).reset_index()
        shift_stats.columns = ['shift', 'total_duration', 'stopping_count', 'avg_duration']

        # Duruş türü analizi
        type_stats = df.groupby('stop_type').agg({
            'duration': ['sum', 'count', 'mean']
        }).reset_index()
        type_stats.columns = ['stop_type', 'total_duration', 'stopping_count', 'avg_duration']

        results = {
            'trends': trends,
            'daily_stats': daily_stats.to_dict('records'),
            'problematic_devices': problematic_devices.to_dict('records'),
            'shift_analysis': shift_stats.to_dict('records'),
            'type_analysis': type_stats.to_dict('records'),
            'summary': {
                'total_stoppings': len(df),
                'total_duration': df['duration'].sum(),
                'avg_duration': df['duration'].mean(),
                'most_common_type': df['stop_type'].mode().iloc[0] if not df['stop_type'].empty else 'N/A',
                'most_problematic_shift': shift_stats.loc[
                    shift_stats['total_duration'].idxmax(), 'shift'] if not shift_stats.empty else 'N/A'
            }
        }

        print(f"✅ Trend analizi tamamlandı")
        print(f"   📊 Toplam duruş: {results['summary']['total_stoppings']}")
        print(f"   ⏱️ Toplam süre: {results['summary']['total_duration']} dakika")
        print(f"   📈 Duruş trend: {trends['duration_trend']['direction']}")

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
                'description': f'{len(anomalies)} adet anormal uzun duruş tespit edildi. '
                               f'En uzun duruş: {max([a["duration"] for a in anomalies])} dakika.',
                'action': 'Bu cihazları detaylı incelemeye alın.',
                'data': anomalies[:5]  # İlk 5 anomali
            })

        # Trend bazlı içgörüler
        trends = self.analyze_trends()

        if trends.get('trends', {}).get('duration_trend', {}).get('direction') == 'artan':
            slope = trends['trends']['duration_trend']['slope']
            insights.append({
                'type': 'trend',
                'priority': 'medium',
                'title': 'Duruş Süreleri Artış Trendinde',
                'description': f'Son dönemde günlük duruş süreleri {slope:.1f} dakika/gün artış gösteriyor.',
                'action': 'Bakım stratejinizi gözden geçirin ve önleyici bakımları artırın.',
                'data': {'slope': slope, 'r2': trends['trends']['duration_trend']['r2']}
            })

        if trends.get('trends', {}).get('count_trend', {}).get('direction') == 'artan':
            insights.append({
                'type': 'trend',
                'priority': 'medium',
                'title': 'Duruş Sayısı Artıyor',
                'description': 'Duruş frekansında artış gözleniyor.',
                'action': 'Operatör eğitimlerini artırın ve cihaz kontrollerini sıklaştırın.',
                'data': trends['trends']['count_trend']
            })

        # Cihaz bazlı içgörüler
        if trends.get('problematic_devices'):
            top_device = trends['problematic_devices'][0]
            insights.append({
                'type': 'device',
                'priority': 'high',
                'title': f'En Problemli Cihaz: {top_device["device_name"]}',
                'description': f'{top_device["total_duration"]} dakika toplam duruş süresi ile '
                               f'en çok problem yaşanan cihaz.',
                'action': f'Bu cihazı öncelikli bakıma alın ve detaylı teşhis yapın.',
                'data': top_device
            })

        # Vardiya bazlı içgörüler
        if trends.get('shift_analysis'):
            shift_analysis = trends['shift_analysis']
            max_shift = max(shift_analysis, key=lambda x: x['total_duration'])
            insights.append({
                'type': 'shift',
                'priority': 'medium',
                'title': f'En Problemli Vardiya: {max_shift["shift"]}',
                'description': f'{max_shift["total_duration"]} dakika ile en çok duruş yaşanan vardiya.',
                'action': 'Bu vardiyada ek denetim ve destek sağlayın.',
                'data': max_shift
            })

        # Bakım/Arıza oranı
        if trends.get('type_analysis'):
            type_analysis = trends['type_analysis']
            breakdown_ratio = 0
            if len(type_analysis) > 1:
                breakdown = next((t for t in type_analysis if t['stop_type'] == 'Arıza'), None)
                maintenance = next((t for t in type_analysis if t['stop_type'] == 'Bakım'), None)
                if breakdown and maintenance:
                    total = breakdown['total_duration'] + maintenance['total_duration']
                    breakdown_ratio = (breakdown['total_duration'] / total) * 100

                    if breakdown_ratio > 60:
                        insights.append({
                            'type': 'maintenance',
                            'priority': 'high',
                            'title': 'Arıza Oranı Yüksek',
                            'description': f'Toplam duruşların %{breakdown_ratio:.1f}\'i arızadan kaynaklanıyor.',
                            'action': 'Önleyici bakım programınızı güçlendirin.',
                            'data': {'breakdown_ratio': breakdown_ratio}
                        })

        print(f"✅ {len(insights)} içgörü üretildi")
        return insights

    def get_maintenance_recommendations(self):
        """Bakım önerileri"""
        print("🔧 Bakım önerileri hazırlanıyor...")

        df = self.prepare_stopping_data(days_back=60)  # 2 aylık veri
        if df.empty:
            return []

        recommendations = []

        # Cihaz yaşı bazlı öneriler
        old_devices = df[df['device_age_days'] > 1825]  # 5 yaşından büyük
        if not old_devices.empty:
            old_device_stats = old_devices.groupby('device_name').agg({
                'duration': 'sum',
                'device_age_days': 'first'
            }).sort_values('duration', ascending=False)

            for device_name, stats in old_device_stats.head(3).iterrows():
                recommendations.append({
                    'type': 'age_based',
                    'priority': 'medium',
                    'device': device_name,
                    'age_years': stats['device_age_days'] // 365,
                    'recommendation': f'{device_name} cihazı {stats["device_age_days"] // 365} yaşında ve '
                                      f'{stats["duration"]} dakika duruş süresi var. '
                                      f'Kapsamlı bakım planlaması yapın.',
                    'action': 'Yenileme veya kapsamlı bakım değerlendirmesi'
                })

        # Sık arıza yapan cihazlar
        breakdown_devices = df[df['stop_type'] == 'Arıza'].groupby('device_name').agg({
            'id': 'count',
            'duration': 'sum'
        }).rename(columns={'id': 'breakdown_count'})

        frequent_breakdowns = breakdown_devices[breakdown_devices['breakdown_count'] >= 5]

        for device_name, stats in frequent_breakdowns.iterrows():
            recommendations.append({
                'type': 'frequent_breakdown',
                'priority': 'high',
                'device': device_name,
                'breakdown_count': stats['breakdown_count'],
                'total_duration': stats['duration'],
                'recommendation': f'{device_name} son 2 ayda {stats["breakdown_count"]} kez arızalandı. '
                                  f'Köklü neden analizi yapın.',
                'action': 'Acil müdahale ve köklü çözüm'
            })

        # Vardiya bazlı öneriler
        shift_breakdowns = df[df['stop_type'] == 'Arıza'].groupby('shift').size()
        if not shift_breakdowns.empty:
            worst_shift = shift_breakdowns.idxmax()
            recommendations.append({
                'type': 'shift_based',
                'priority': 'medium',
                'shift': worst_shift,
                'breakdown_count': shift_breakdowns[worst_shift],
                'recommendation': f'{worst_shift} vardiyasında en çok arıza ({shift_breakdowns[worst_shift]} adet) yaşanıyor.',
                'action': 'Bu vardiyada operatör eğitimi ve ekstra denetim'
            })

        print(f"✅ {len(recommendations)} bakım önerisi hazırlandı")
        return recommendations


# Yardımcı fonksiyonlar
def format_duration(minutes):
    """Dakikaları saat:dakika formatına çevir"""
    hours = minutes // 60
    mins = minutes % 60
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


# Test fonksiyonu
def test_ml_service():
    """ML servisini test et"""
    from app import create_app

    app = create_app()
    with app.app_context():
        ml_service = MLAnalyticsService()

        print("🧪 ML Analytics Service Test")
        print("=" * 40)

        # 1. Model eğitimi
        model_data = ml_service.train_duration_prediction_model()

        if model_data:
            # 2. Tahmin testi
            test_data = {
                'stop_type': 'Arıza',
                'priority': 'high',
                'start_hour': 14,
                'device_age_days': 800,
                'manufacturer': 'Siemens',
                'unit_name': 'Kırma Eleme Ünitesi',
                'location_name': 'Birincil Kırıcı',
                'shift': '08:00-16:00',
                'weekday': 2,
                'month': 8
            }

            prediction = ml_service.predict_stopping_duration(test_data)
            print(f"📈 Tahmini duruş süresi: {prediction} dakika")

        # 3. Anomali tespiti
        anomalies = ml_service.detect_anomalies()
        print(f"🔍 Tespit edilen anomali sayısı: {len(anomalies)}")

        # 4. Trend analizi
        trends = ml_service.analyze_trends()
        if trends:
            print(f"📊 Trend analizi: {trends.get('summary', {})}")

        # 5. İçgörüler
        insights = ml_service.generate_insights()
        print(f"💡 Üretilen içgörü sayısı: {len(insights)}")

        # 6. Bakım önerileri
        recommendations = ml_service.get_maintenance_recommendations()
        print(f"🔧 Bakım önerisi sayısı: {len(recommendations)}")

        print("\n✅ Test tamamlandı!")


if __name__ == '__main__':
    test_ml_service()