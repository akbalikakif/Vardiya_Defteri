# migrations/add_email_system.py - Database Migration
"""Add email notification system

Revision ID: email_system_v1
Revises: previous_migration
Create Date: 2024-XX-XX

"""
from alembic import op
import sqlalchemy as sa
from datetime import datetime

# revision identifiers
revision = 'email_system_v1'
down_revision = 'previous_migration'  # Replace with your last migration
branch_labels = None
depends_on = None


def upgrade():
    # Create email_notifications table
    op.create_table('email_notifications',
                    sa.Column('id', sa.Integer(), primary_key=True),
                    sa.Column('recipient_email', sa.String(120), nullable=False),
                    sa.Column('subject', sa.String(200), nullable=False),
                    sa.Column('template_name', sa.String(100), nullable=False),

                    # Status tracking
                    sa.Column('status', sa.String(20), default='pending'),
                    sa.Column('sent_at', sa.DateTime()),
                    sa.Column('failed_at', sa.DateTime()),
                    sa.Column('error_message', sa.Text()),
                    sa.Column('retry_count', sa.Integer(), default=0),

                    # Notification details
                    sa.Column('notification_type', sa.String(50)),
                    sa.Column('priority', sa.String(10), default='medium'),

                    # Foreign keys
                    sa.Column('related_stopping_id', sa.Integer(), sa.ForeignKey('stopping.id')),
                    sa.Column('sent_by_id', sa.Integer(), sa.ForeignKey('users.id')),

                    # Timestamps
                    sa.Column('created_at', sa.DateTime(), default=datetime.utcnow),
                    sa.Column('updated_at', sa.DateTime(), default=datetime.utcnow),
                    )

    # Create indexes for better performance
    op.create_index('idx_email_recipient', 'email_notifications', ['recipient_email'])
    op.create_index('idx_email_status', 'email_notifications', ['status'])
    op.create_index('idx_email_type', 'email_notifications', ['notification_type'])
    op.create_index('idx_email_created', 'email_notifications', ['created_at'])

    # Create notification_settings table
    op.create_table('notification_settings',
                    sa.Column('id', sa.Integer(), primary_key=True),
                    sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False, unique=True),

                    # Email preferences
                    sa.Column('email_enabled', sa.Boolean(), default=True),
                    sa.Column('daily_report', sa.Boolean(), default=True),
                    sa.Column('weekly_report', sa.Boolean(), default=False),
                    sa.Column('stopping_alerts', sa.Boolean(), default=True),
                    sa.Column('system_alerts', sa.Boolean(), default=True),
                    sa.Column('maintenance_reminders', sa.Boolean(), default=True),

                    # Thresholds
                    sa.Column('stopping_duration_threshold', sa.Integer(), default=60),
                    sa.Column('alert_frequency', sa.String(20), default='immediate'),

                    # Quiet hours
                    sa.Column('quiet_start_hour', sa.Integer(), default=22),
                    sa.Column('quiet_end_hour', sa.Integer(), default=7),
                    sa.Column('weekend_notifications', sa.Boolean(), default=False),

                    # Timestamps
                    sa.Column('created_at', sa.DateTime(), default=datetime.utcnow),
                    sa.Column('updated_at', sa.DateTime(), default=datetime.utcnow),
                    )

    # Create index for user lookup
    op.create_index('idx_notification_user', 'notification_settings', ['user_id'])


def downgrade():
    # Drop indexes first
    op.drop_index('idx_notification_user', 'notification_settings')
    op.drop_index('idx_email_created', 'email_notifications')
    op.drop_index('idx_email_type', 'email_notifications')
    op.drop_index('idx_email_status', 'email_notifications')
    op.drop_index('idx_email_recipient', 'email_notifications')

    # Drop tables
    op.drop_table('notification_settings')
    op.drop_table('email_notifications')


# Manual SQL for creating tables (if not using Alembic)
CREATE_TABLES_SQL = """
                    -- Create email_notifications table
                    CREATE TABLE email_notifications \
                    ( \
                        id                  INTEGER PRIMARY KEY AUTOINCREMENT, \
                        recipient_email     VARCHAR(120) NOT NULL, \
                        subject             VARCHAR(200) NOT NULL, \
                        template_name       VARCHAR(100) NOT NULL,

                        -- Status tracking \
                        status              VARCHAR(20) DEFAULT 'pending', \
                        sent_at             DATETIME, \
                        failed_at           DATETIME, \
                        error_message       TEXT, \
                        retry_count         INTEGER     DEFAULT 0,

                        -- Notification details \
                        notification_type   VARCHAR(50), \
                        priority            VARCHAR(10) DEFAULT 'medium',

                        -- Foreign keys \
                        related_stopping_id INTEGER, \
                        sent_by_id          INTEGER,

                        -- Timestamps \
                        created_at          DATETIME    DEFAULT CURRENT_TIMESTAMP, \
                        updated_at          DATETIME    DEFAULT CURRENT_TIMESTAMP, \

                        FOREIGN KEY (related_stopping_id) REFERENCES stopping (id), \
                        FOREIGN KEY (sent_by_id) REFERENCES users (id)
                    );

-- Create indexes
                    CREATE INDEX idx_email_recipient ON email_notifications (recipient_email);
                    CREATE INDEX idx_email_status ON email_notifications (status);
                    CREATE INDEX idx_email_type ON email_notifications (notification_type);
                    CREATE INDEX idx_email_created ON email_notifications (created_at);

-- Create notification_settings table
                    CREATE TABLE notification_settings \
                    ( \
                        id                          INTEGER PRIMARY KEY AUTOINCREMENT, \
                        user_id                     INTEGER NOT NULL UNIQUE,

                        -- Email preferences \
                        email_enabled               BOOLEAN     DEFAULT 1, \
                        daily_report                BOOLEAN     DEFAULT 1, \
                        weekly_report               BOOLEAN     DEFAULT 0, \
                        stopping_alerts             BOOLEAN     DEFAULT 1, \
                        system_alerts               BOOLEAN     DEFAULT 1, \
                        maintenance_reminders       BOOLEAN     DEFAULT 1,

                        -- Thresholds \
                        stopping_duration_threshold INTEGER     DEFAULT 60, \
                        alert_frequency             VARCHAR(20) DEFAULT 'immediate',

                        -- Quiet hours \
                        quiet_start_hour            INTEGER     DEFAULT 22, \
                        quiet_end_hour              INTEGER     DEFAULT 7, \
                        weekend_notifications       BOOLEAN     DEFAULT 0,

                        -- Timestamps \
                        created_at                  DATETIME    DEFAULT CURRENT_TIMESTAMP, \
                        updated_at                  DATETIME    DEFAULT CURRENT_TIMESTAMP, \

                        FOREIGN KEY (user_id) REFERENCES users (id)
                    );

-- Create index
                    CREATE INDEX idx_notification_user ON notification_settings (user_id); \
                    """


# Run this SQL if you're not using Flask-Migrate
def create_email_tables_manually():
    """Run this function to create email tables manually"""
    from app import db

    # Execute the SQL
    for statement in CREATE_TABLES_SQL.split(';'):
        if statement.strip():
            db.session.execute(statement)

    db.session.commit()
    print("✅ Email system tables created successfully!")


# Sample data for testing
SAMPLE_EMAIL_DATA_SQL = """
                        -- Insert sample notification settings for existing users
                        INSERT \
                        OR IGNORE INTO notification_settings (
    user_id, email_enabled, daily_report, stopping_alerts
)
                        SELECT id, \
                               1, \
                               1, \
                               1
                        FROM users
                        WHERE is_active = 1 \
                          AND email IS NOT NULL;

-- Insert a sample email notification (for testing)
                        INSERT INTO email_notifications (recipient_email, \
                                                         subject, \
                                                         template_name, \
                                                         notification_type, \
                                                         status, \
                                                         created_at) \
                        VALUES ('admin@example.com', \
                                'Test Email', \
                                'system_alert', \
                                'system_alert', \
                                'sent', \
                                datetime('now')); \
                        """