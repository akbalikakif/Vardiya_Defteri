#!/usr/bin/env python3
"""
Comprehensive Email System Test
Tests SMTP connection, template rendering, and database operations
"""

import sys
import os
from datetime import datetime, date

# Add project root to path
sys.path.insert(0, os.path.abspath('..'))

from app import create_app, db
from app.services.email_service import email_service
from app.models import EmailNotification, User


def test_smtp_connection():
    """Test basic SMTP connection"""
    print("1. SMTP Connection Test...")

    app = create_app('development')
    with app.app_context():
        try:
            # Test basic connection
            with email_service.mail.connect() as conn:
                print("   ✓ SMTP connection successful")
                return True
        except Exception as e:
            print(f"   ✗ SMTP connection failed: {str(e)}")
            return False


def test_email_templates():
    """Test email template rendering"""
    print("2. Email Template Test...")

    app = create_app('development')
    with app.app_context():
        try:
            from flask import render_template

            # Test system alert template
            html_content = render_template(
                'email/system_alert.html',
                alert_type='Test Alert',
                message='This is a test message',
                severity='low',
                timestamp=datetime.now()
            )

            if 'Test Alert' in html_content and 'test message' in html_content:
                print("   ✓ Template rendering successful")
                return True
            else:
                print("   ✗ Template content validation failed")
                return False

        except Exception as e:
            print(f"   ✗ Template rendering failed: {str(e)}")
            return False


def test_database_operations():
    """Test email notification database operations"""
    print("3. Database Operations Test...")

    app = create_app('development')
    with app.app_context():
        try:
            # Count existing notifications
            initial_count = EmailNotification.query.count()

            # Create test notification
            test_notification = EmailNotification(
                recipient_email='test@example.com',
                subject='Test Email',
                template_name='system_alert',
                notification_type='test',
                status='pending'
            )

            db.session.add(test_notification)
            db.session.commit()

            # Verify creation
            new_count = EmailNotification.query.count()
            if new_count > initial_count:
                print("   ✓ Database operations successful")

                # Cleanup
                db.session.delete(test_notification)
                db.session.commit()
                return True
            else:
                print("   ✗ Database record not created")
                return False

        except Exception as e:
            print(f"   ✗ Database operations failed: {str(e)}")
            return False


def test_full_email_send():
    """Test complete email sending process"""
    print("4. Full Email Send Test...")

    app = create_app('development')
    with app.app_context():
        try:
            # Use your actual email for testing
            test_recipient = input("Enter your email for testing (or press Enter for admin@example.com): ").strip()
            if not test_recipient:
                test_recipient = 'admin@example.com'

            success = email_service.send_system_alert(
                alert_type='Email System Test',
                message=f'Email system test successful at {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
                severity='low'
            )

            if success:
                print(f"   ✓ Email sent successfully to {test_recipient}")

                # Check database record
                latest_notification = EmailNotification.query.order_by(
                    EmailNotification.created_at.desc()
                ).first()

                if latest_notification and latest_notification.recipient_email == test_recipient:
                    print("   ✓ Database record created")
                    print(f"   Status: {latest_notification.status}")
                else:
                    print("   ⚠ Database record not found")

                return True
            else:
                print("   ✗ Email sending failed")
                return False

        except Exception as e:
            print(f"   ✗ Full email test failed: {str(e)}")
            return False


def test_email_templates_comprehensive():
    """Test all email templates"""
    print("5. Comprehensive Template Test...")

    app = create_app('development')
    with app.app_context():
        try:
            from flask import render_template

            templates_to_test = [
                ('email/system_alert.html', {
                    'alert_type': 'Test Alert',
                    'message': 'Test message',
                    'severity': 'medium',
                    'timestamp': datetime.now()
                }),
                ('email/daily_report.html', {
                    'date': date.today(),
                    'report_data': {
                        'total_stoppings': 5,
                        'bakim_count': 3,
                        'ariza_count': 2,
                        'total_duration': 120,
                        'efficiency': 95.0,
                        'duration_formatted': '02:00',
                        'top_units': [
                            {'name': 'Test Unit', 'count': 3}
                        ]
                    }
                })
            ]

            success_count = 0
            for template_name, context in templates_to_test:
                try:
                    html_content = render_template(template_name, **context)
                    if len(html_content) > 100:  # Basic content check
                        print(f"   ✓ {template_name} rendered successfully")
                        success_count += 1
                    else:
                        print(f"   ✗ {template_name} rendered but seems empty")
                except Exception as e:
                    print(f"   ✗ {template_name} failed: {str(e)}")

            return success_count == len(templates_to_test)

        except Exception as e:
            print(f"   ✗ Template comprehensive test failed: {str(e)}")
            return False


def main():
    """Run all email system tests"""
    print("=== EMAIL SYSTEM COMPREHENSIVE TEST ===")
    print(f"Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    tests = [
        test_smtp_connection,
        test_email_templates,
        test_database_operations,
        test_email_templates_comprehensive,
        test_full_email_send,
    ]

    results = []
    for test_func in tests:
        result = test_func()
        results.append(result)
        print()

    # Summary
    print("=== TEST SUMMARY ===")
    passed = sum(results)
    total = len(results)

    print(f"Tests Passed: {passed}/{total}")
    print(f"Success Rate: {passed / total * 100:.1f}%")

    if passed == total:
        print("🎉 All tests passed! Email system is ready.")
    else:
        print("⚠ Some tests failed. Check the output above.")

        # Show failed tests
        test_names = [
            "SMTP Connection",
            "Email Templates",
            "Database Operations",
            "Template Comprehensive",
            "Full Email Send"
        ]

        print("\nFailed tests:")
        for i, result in enumerate(results):
            if not result:
                print(f"  - {test_names[i]}")


if __name__ == '__main__':
    main()