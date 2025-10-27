# app/services/email_service.py - Düzeltilmiş Email Service
from flask import current_app, render_template
from flask_mail import Message
from threading import Thread
from datetime import datetime, timedelta, date
import re
from app import db  # Mail instance'ını buradan değil init_app'ten alacağız
from app.models import Stopping, ShiftInfo, Unit, User, EmailNotification


class EmailService:
    def __init__(self):
        self.app = None
        self.mail = None

    def init_app(self, app, mail_instance):
        """Email service'i Flask app ile initialize et"""
        self.app = app
        self.mail = mail_instance

    def send_async_email(self, app, msg, notification_id=None):
        """Asynchronous email sending"""
        with app.app_context():
            try:
                self.mail.send(msg)
                print(f'✅ Email sent: {msg.subject}')

                # Database'de email kaydını güncelle
                if notification_id:
                    from app.models import EmailNotification
                    notification = EmailNotification.query.get(notification_id)
                    if notification:
                        notification.status = 'sent'
                        notification.sent_at = datetime.utcnow()
                        db.session.commit()

                return True
            except Exception as e:
                print(f'❌ Email failed: {str(e)}')

                # Database'de hata kaydını güncelle
                if notification_id:
                    from app.models import EmailNotification
                    notification = EmailNotification.query.get(notification_id)
                    if notification:
                        notification.status = 'failed'
                        notification.failed_at = datetime.utcnow()
                        notification.error_message = str(e)
                        notification.retry_count += 1
                        db.session.commit()

                return False

    def _create_email_notification_record(self, recipient, subject, template, notification_type,
                                          related_stopping_id=None):
        """Email notification kaydı oluştur"""
        try:
            from app.models import EmailNotification
            notification = EmailNotification(
                recipient_email=recipient,
                subject=subject,
                template_name=template,
                notification_type=notification_type,
                related_stopping_id=related_stopping_id,
                status='pending'
            )
            db.session.add(notification)
            db.session.commit()
            return notification.id
        except Exception as e:
            print(f'❌ Failed to create email record: {str(e)}')
            return None

    def send_email(self, to, subject, template, notification_type='general', related_stopping_id=None, **kwargs):
        """Main email sending method"""
        try:
            # Email adresi listesi mi kontrol et
            recipients = to if isinstance(to, list) else [to]

            # Geçersiz email adreslerini filtrele
            valid_recipients = [email for email in recipients if email and '@' in email]

            if not valid_recipients:
                print('❌ No valid email recipients')
                return False

            # Her alıcı için ayrı email kayıt oluştur
            for recipient in valid_recipients:
                try:
                    # Database kaydı oluştur
                    notification_id = self._create_email_notification_record(
                        recipient, subject, template, notification_type, related_stopping_id
                    )

                    # Message oluştur
                    msg = Message(
                        subject=f'[Vardiya Defteri] {subject}',
                        recipients=[recipient],
                        sender=current_app.config.get('MAIL_DEFAULT_SENDER', 'noreply@vardiya.com')
                    )

                    # Template render et
                    msg.html = render_template(f'email/{template}.html', **kwargs)
                    msg.body = self.html_to_text(msg.html)

                    # Asynchronous gönder
                    thread = Thread(
                        target=self.send_async_email,
                        args=(current_app._get_current_object(), msg, notification_id)
                    )
                    thread.daemon = True
                    thread.start()

                except Exception as e:
                    print(f'❌ Failed to send email to {recipient}: {str(e)}')

            return True

        except Exception as e:
            print(f'❌ Email creation failed: {str(e)}')
            return False

    def send_stopping_alert(self, stopping_id):
        """Send stopping alert notification"""
        try:
            stopping = Stopping.query.get(stopping_id)
            if not stopping:
                return False

            # Alıcıları belirle (admin ve engineer rolündeki kullanıcılar)
            recipients = User.query.filter(
                User.role.in_(['admin', 'engineer']),  # 'vardiya_mühendisi' yerine 'engineer'
                User.is_active == True,
                User.email.isnot(None)
            ).all()

            recipient_emails = [user.email for user in recipients if user.email]

            if not recipient_emails:
                print('⚠️ No email recipients found for stopping alert')
                return False

            severity = self.get_stopping_severity(stopping)

            return self.send_email(
                to=recipient_emails,
                subject=f'Duruş Uyarısı - {stopping.unit.name if stopping.unit else "Bilinmeyen Birim"}',
                template='stopping_alert',
                notification_type='stopping_alert',
                related_stopping_id=stopping_id,
                stopping=stopping,
                timestamp=datetime.now(),
                severity=severity
            )

        except Exception as e:
            print(f'❌ Stopping alert failed: {str(e)}')
            return False

    def send_daily_report(self, target_date=None, recipients=None):
        """Send daily report"""
        try:
            if not target_date:
                target_date = date.today()

            if not recipients:
                # Tüm admin ve engineer kullanıcıları al
                users = User.query.filter(
                    User.role.in_(['admin', 'engineer']),
                    User.is_active == True,
                    User.email.isnot(None)
                ).all()
                recipients = [user.email for user in users if user.email]

            if not recipients:
                print('⚠️ No recipients for daily report')
                return False

            # Rapor verisini oluştur
            report_data = self.generate_daily_report_data(target_date)

            return self.send_email(
                to=recipients,
                subject=f'Günlük Rapor - {target_date.strftime("%d.%m.%Y")}',
                template='daily_report',
                notification_type='daily_report',
                date=target_date,
                report_data=report_data
            )

        except Exception as e:
            print(f'❌ Daily report failed: {str(e)}')
            return False

    def send_system_alert(self, alert_type, message, severity='medium'):
        """Send system alert"""
        try:
            recipients = User.query.filter(
                User.role == 'admin',
                User.is_active == True,
                User.email.isnot(None)
            ).all()

            recipient_emails = [user.email for user in recipients if user.email]

            if not recipient_emails:
                return False

            return self.send_email(
                to=recipient_emails,
                subject=f'Sistem Uyarısı - {alert_type}',
                template='system_alert',
                notification_type='system_alert',
                alert_type=alert_type,
                message=message,
                severity=severity,
                timestamp=datetime.now()
            )

        except Exception as e:
            print(f'❌ System alert failed: {str(e)}')
            return False

    def generate_daily_report_data(self, target_date):
        """Generate daily report statistics"""
        try:
            # O güne ait duruşları al
            stoppings = Stopping.query.filter(Stopping.date == target_date).all()

            # O güne ait vardiya bilgilerini al
            shifts = ShiftInfo.query.filter(ShiftInfo.date == target_date).all()

            # İstatistikleri hesapla
            total_stoppings = len(stoppings)
            total_duration = sum(s.duration or 0 for s in stoppings)
            bakim_count = len([s for s in stoppings if s.stop_type == 'Bakım'])
            ariza_count = len([s for s in stoppings if s.stop_type == 'Arıza'])
            total_production = sum(s.tonnage or 0 for s in shifts)

            # Verimlilik hesapla (basit formül)
            if total_duration > 0:
                efficiency = max(0, 100 - (total_duration / 1440 * 100))  # 1440 = dakika/gün
            else:
                efficiency = 100

            # En fazla etkilenen birimler
            unit_stoppings = {}
            for stopping in stoppings:
                unit_name = stopping.unit.name if stopping.unit else 'Bilinmeyen'
                unit_stoppings[unit_name] = unit_stoppings.get(unit_name, 0) + 1

            top_units = sorted(unit_stoppings.items(), key=lambda x: x[1], reverse=True)

            return {
                'total_stoppings': total_stoppings,
                'total_duration': total_duration,
                'bakim_count': bakim_count,
                'ariza_count': ariza_count,
                'total_production': total_production,
                'efficiency': round(efficiency, 1),
                'top_units': [{'name': name, 'count': count} for name, count in top_units[:3]],
                'duration_formatted': f"{total_duration // 60}:{total_duration % 60:02d}"
            }

        except Exception as e:
            print(f'❌ Report data generation failed: {str(e)}')
            return {
                'total_stoppings': 0,
                'total_duration': 0,
                'bakim_count': 0,
                'ariza_count': 0,
                'total_production': 0,
                'efficiency': 0,
                'top_units': [],
                'duration_formatted': '00:00'
            }

    def get_stopping_severity(self, stopping):
        """Duruş şiddeti belirle"""
        if stopping.duration and stopping.duration > 240:  # 4+ saat
            return 'high'
        elif stopping.stop_type == 'Arıza':
            return 'medium'
        else:
            return 'low'

    def html_to_text(self, html):
        """HTML'i plain text'e çevir"""
        # HTML tag'leri kaldır
        clean = re.compile('<.*?>')
        text = re.sub(clean, '', html)

        # Whitespace'leri temizle
        text = re.sub(r'\s+', ' ', text).strip()

        return text


def send_support_ticket_notification(self, ticket_data, admin_emails):
    """Admin'lere destek talebi bildirimi gönder"""
    try:
        subject = f"🎧 Yeni Destek Talebi: {ticket_data['subject']}"

        return self.send_email(
            to=admin_emails,
            subject=subject,
            template='support_ticket_admin',
            notification_type='support_ticket',
            ticket_data=ticket_data,
            system_url='http://127.0.0.1:5000'
        )

    except Exception as e:
        print(f"Support ticket notification failed: {e}")
        return False


def send_support_confirmation(self, ticket_data):
    """Kullanıcıya destek talebi onayı gönder"""
    try:
        subject = "✅ Destek Talebiniz Alındı"

        return self.send_email(
            to=ticket_data['user_email'],
            subject=subject,
            template='support_confirmation',
            notification_type='support_confirmation',
            user_name=ticket_data['user_name'],
            ticket_subject=ticket_data['subject'],
            ticket_id=f"TICKET-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            created_at=ticket_data['created_at'],
            system_url='http://127.0.0.1:5000'
        )

    except Exception as e:
        print(f"Support confirmation email failed: {e}")
        return False

# Global instance
email_service = EmailService()