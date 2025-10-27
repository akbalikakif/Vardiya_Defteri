# app/services/pdf_service.py
import os
import io
import tempfile
from datetime import datetime, date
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
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import matplotlib

matplotlib.use('Agg')  # Backend for server environment
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from flask import current_app


class PDFReportService:
    def __init__(self):
        self.setup_fonts()  # Font setup önce gelecek
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()

    def setup_fonts(self):
        """Register Turkish-compatible fonts"""
        try:
            # DejaVu fonts kullanarak Türkçe karakter desteği
            from reportlab.lib.fonts import addMapping

            # Font registration - built-in fonts kullan
            # Helvetica family zaten Türkçe karakterleri destekler modern ReportLab'de

            # Matplotlib için de font ayarı
            plt.rcParams['font.family'] = ['DejaVu Sans', 'Arial', 'sans-serif']
            plt.rcParams['axes.unicode_minus'] = False

        except Exception as e:
            print(f"Font setup warning: {e}")
            # Fallback - default fonts kullan
            pass

    def setup_custom_styles(self):
        """Custom PDF styles for professional look with Turkish support"""
        # Title style
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=20,
            fontName='Helvetica-Bold',  # Türkçe karakterleri destekler
            spaceAfter=30,
            textColor=colors.HexColor('#2c3e50'),
            alignment=1,  # Center
            spaceBefore=20
        ))

        # Subtitle style
        self.styles.add(ParagraphStyle(
            name='CustomSubtitle',
            parent=self.styles['Heading2'],
            fontSize=14,
            fontName='Helvetica-Bold',
            spaceAfter=20,
            textColor=colors.HexColor('#34495e'),
            spaceBefore=10
        ))

        # Header info style
        self.styles.add(ParagraphStyle(
            name='HeaderInfo',
            parent=self.styles['Normal'],
            fontSize=10,
            fontName='Helvetica',  # Normal text için Helvetica
            textColor=colors.HexColor('#7f8c8d'),
            alignment=0
        ))

        # Table caption
        self.styles.add(ParagraphStyle(
            name='TableCaption',
            parent=self.styles['Normal'],
            fontSize=11,
            fontName='Helvetica-Bold',
            spaceAfter=10,
            textColor=colors.HexColor('#2c3e50'),
            alignment=1
        ))

        # Turkish content style
        self.styles.add(ParagraphStyle(
            name='TurkishText',
            parent=self.styles['Normal'],
            fontSize=10,
            fontName='Helvetica',
            spaceBefore=6,
            spaceAfter=6,
            leftIndent=0,
            rightIndent=0
        ))

    def create_header(self):
        """Create document header with company info"""
        story = []

        # Company header - Encoding sağlamak için escape
        header_data = [
            [Paragraph(f"<b>{current_app.config.get('PDF_COMPANY_NAME', 'SIRKET ADI')}</b>",
                       self.styles['CustomTitle'])],
            [Paragraph(f"{current_app.config.get('PDF_COMPANY_ADDRESS', 'Sirket Adresi')}",
                       self.styles['HeaderInfo'])],
            [Paragraph("Vardiya Defteri Yonetim Sistemi", self.styles['HeaderInfo'])]
        ]

        header_table = Table(header_data, colWidths=[18 * cm])
        header_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('LINEBELOW', (0, -1), (-1, -1), 1, colors.HexColor('#34495e'))
        ]))

        story.append(header_table)
        story.append(Spacer(1, 20))

        return story

    def create_chart_matplotlib(self, chart_data, chart_type='bar', title='Chart', size=(8, 6)):
        """Create matplotlib chart with Turkish character support"""
        # Figure oluştur
        plt.figure(figsize=size)

        # Turkish character support için font ayarları
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial Unicode MS', 'Arial']
        plt.rcParams['axes.unicode_minus'] = False

        if chart_type == 'bar':
            labels = [str(item['label']) for item in chart_data]  # String'e çevir
            values = [item['value'] for item in chart_data]
            colors_list = [item.get('color', '#3498db') for item in chart_data]

            bars = plt.bar(labels, values, color=colors_list)
            plt.title(title, fontsize=14, fontweight='bold', color='#2c3e50')
            plt.ylabel('Deger', fontsize=12)  # Turkce karakter icin

            # Add value labels on bars
            for bar, value in zip(bars, values):
                plt.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(values) * 0.01,
                         str(value), ha='center', va='bottom', fontweight='bold')

        elif chart_type == 'pie':
            labels = [str(item['label']) for item in chart_data]
            sizes = [item['value'] for item in chart_data]
            colors_list = [item.get('color', f'C{i}') for i, item in enumerate(chart_data)]

            plt.pie(sizes, labels=labels, colors=colors_list, autopct='%1.1f%%',
                    startangle=90, textprops={'fontsize': 10})
            plt.title(title, fontsize=14, fontweight='bold', color='#2c3e50')

        elif chart_type == 'line':
            x_data = [str(item['x']) for item in chart_data]
            y_data = [item['y'] for item in chart_data]

            plt.plot(x_data, y_data, marker='o', linewidth=2, markersize=6, color='#3498db')
            plt.title(title, fontsize=14, fontweight='bold', color='#2c3e50')
            plt.xlabel('Tarih', fontsize=12)
            plt.ylabel('Deger', fontsize=12)
            plt.grid(True, alpha=0.3)
            plt.xticks(rotation=45)

        plt.tight_layout()

        # BytesIO kullan
        img_buffer = io.BytesIO()
        plt.savefig(img_buffer, format='png', dpi=300, bbox_inches='tight',
                    facecolor='white', edgecolor='none')
        img_buffer.seek(0)
        plt.close()

        return img_buffer

    def safe_text(self, text):
        """Convert text to safely encoded string for PDF"""
        if text is None:
            return "-"

        # Türkçe karakterleri koruyarak string'e çevir
        return str(text)

    def create_summary_table(self, summary):
        """Create summary statistics table with Turkish characters"""
        story = []

        summary_data = [
            ['Istatistik', 'Deger'],  # Header'ı basitleştir
            ['Toplam Durus Sayisi', str(summary.get('total_count', 0))],
            ['Bakim Duruslari', str(summary.get('bakim_count', 0))],
            ['Ariza Duruslari', str(summary.get('ariza_count', 0))],
            ['Toplam Sure', summary.get('total_duration_formatted', '00:00')],
            ['Ortalama Sure', summary.get('avg_duration_formatted', '00:00')]
        ]

        if summary.get('most_active_unit'):
            summary_data.append(
                ['En Aktif Birim', f"{summary['most_active_unit'][0]} ({summary['most_active_unit'][1]} durus)"])

        summary_table = Table(summary_data, colWidths=[8 * cm, 8 * cm])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))

        story.append(summary_table)
        story.append(Spacer(1, 20))

        return story

    def create_stopping_table(self, stoppings):
        """Create detailed stopping data table with Turkish support"""
        story = []

        if not stoppings:
            story.append(Paragraph("Goruntulecek durus kaydi bulunmamaktadir.", self.styles['TurkishText']))
            return story

        # Table headers - Türkçe karakter problemini önlemek için basitleştir
        headers = ['Tarih', 'Tur', 'Baslangic', 'Bitis', 'Sure', 'Birim', 'Cihaz', 'Aciklama']
        data = [headers]

        # Table data
        for stopping in stoppings[:50]:  # Limit to 50 records for PDF
            row = [
                stopping.date.strftime('%d.%m.%Y'),
                self.safe_text(stopping.stop_type),
                stopping.start_time.strftime('%H:%M'),
                stopping.end_time.strftime('%H:%M'),
                stopping.duration_formatted,
                self.safe_text(stopping.unit.name if stopping.unit else '-'),
                self.safe_text(stopping.device.name[:20] + '...' if stopping.device and len(stopping.device.name) > 20
                               else stopping.device.name if stopping.device else '-'),
                self.safe_text(
                    (stopping.description[:30] + '...') if stopping.description and len(stopping.description) > 30
                    else stopping.description if stopping.description else '-')
            ]
            data.append(row)

        # Create table with dynamic column widths
        col_widths = [2 * cm, 1.5 * cm, 1.5 * cm, 1.5 * cm, 1.5 * cm, 3 * cm, 3 * cm, 4 * cm]
        table = Table(data, colWidths=col_widths)

        # Table style
        table.setStyle(TableStyle([
            # Header styling
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c3e50')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),

            # Data styling
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),

            # Special column alignments
            ('ALIGN', (2, 1), (4, -1), 'CENTER'),  # Time columns center
        ]))

        story.append(table)

        if len(stoppings) > 50:
            story.append(Spacer(1, 10))
            note = f"Not: Tabloda ilk 50 kayit gosterilmektedir. Toplam {len(stoppings)} kayit bulunmaktadir."
            story.append(Paragraph(note, self.styles['HeaderInfo']))

        return story

    # Diğer metodları da aynı şekilde güncelle...
    def generate_stopping_report(self, stoppings, filters=None, summary_data=None):
        """Generate comprehensive stopping report with charts"""
        buffer = io.BytesIO()

        # Document oluştururken encoding belirt
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
            title="Durus Analiz Raporu"  # PDF title
        )

        story = []

        # Header
        story.extend(self.create_header())

        # Title
        title = "DURUS ANALIZ RAPORU"
        story.append(Paragraph(title, self.styles['CustomTitle']))
        story.append(Spacer(1, 20))

        # Report info
        report_date = datetime.now().strftime('%d.%m.%Y %H:%M')
        filter_info = self.format_filter_info(filters) if filters else "Tum kayitlar"

        report_info = f"""
        <b>Rapor Tarihi:</b> {report_date}<br/>
        <b>Toplam Kayit:</b> {len(stoppings)}<br/>
        <b>Filtre Kriterleri:</b> {filter_info}<br/>
        <b>Rapor Turu:</b> Detayli Durus Analizi
        """

        story.append(Paragraph(report_info, self.styles['TurkishText']))
        story.append(Spacer(1, 20))

        # Summary Statistics
        if summary_data:
            story.append(Paragraph("OZET ISTATISTIKLER", self.styles['CustomSubtitle']))
            story.extend(self.create_summary_table(summary_data))
            story.append(Spacer(1, 20))

        # Charts Section
        if len(stoppings) > 0:
            story.append(PageBreak())
            story.append(Paragraph("GRAFIKSEL ANALIZ", self.styles['CustomSubtitle']))
            story.extend(self.create_charts_section(stoppings))
            story.append(PageBreak())

        # Detailed Data Table
        story.append(Paragraph("DETAYLI KAYITLAR", self.styles['CustomSubtitle']))
        story.extend(self.create_stopping_table(stoppings))

        # Footer
        story.append(Spacer(1, 30))
        footer_text = f"Bu rapor {report_date} tarihinde sistem tarafindan otomatik olarak olusturulmustur."
        story.append(Paragraph(footer_text, self.styles['HeaderInfo']))

        doc.build(story)
        buffer.seek(0)
        return buffer

    # create_charts_section için BytesIO fix
    def create_charts_section(self, stoppings):
        """Create charts for the report"""
        story = []

        # 1. Duruş Türü Dağılımı (Pie Chart)
        stop_type_counts = {}
        for stopping in stoppings:
            stop_type = stopping.stop_type
            stop_type_counts[stop_type] = stop_type_counts.get(stop_type, 0) + 1

        if stop_type_counts:
            chart_data = [
                {'label': 'Bakim', 'value': stop_type_counts.get('Bakım', 0), 'color': '#3498db'},
                {'label': 'Ariza', 'value': stop_type_counts.get('Arıza', 0), 'color': '#e74c3c'}
            ]
            chart_data = [item for item in chart_data if item['value'] > 0]

            chart_buffer = self.create_chart_matplotlib(chart_data, 'pie', 'Durus Turu Dagilimi')
            chart_img = Image(chart_buffer, width=12 * cm, height=8 * cm)
            story.append(chart_img)
            story.append(Spacer(1, 20))

        # 2. Öncelik Dağılımı (Bar Chart)
        priority_counts = {}
        priority_labels = {'low': 'Dusuk', 'normal': 'Normal', 'high': 'Yuksek', 'critical': 'Kritik'}

        for stopping in stoppings:
            priority = stopping.priority
            priority_counts[priority] = priority_counts.get(priority, 0) + 1

        if priority_counts:
            chart_data = []
            colors_map = {'low': '#27ae60', 'normal': '#3498db', 'high': '#f39c12', 'critical': '#e74c3c'}

            for priority, count in priority_counts.items():
                chart_data.append({
                    'label': priority_labels.get(priority, priority),
                    'value': count,
                    'color': colors_map.get(priority, '#95a5a6')
                })

            chart_buffer = self.create_chart_matplotlib(chart_data, 'bar', 'Oncelik Dagilimi')
            chart_img = Image(chart_buffer, width=12 * cm, height=8 * cm)
            story.append(chart_img)
            story.append(Spacer(1, 20))

        return story

    def format_filter_info(self, filters):
        """Format filter information for display"""
        filter_parts = []

        if filters.get('start_date'):
            filter_parts.append(f"Baslangic: {filters['start_date']}")

        if filters.get('end_date'):
            filter_parts.append(f"Bitis: {filters['end_date']}")

        if filters.get('stop_type'):
            filter_parts.append(f"Tur: {filters['stop_type']}")

        if filters.get('shift'):
            filter_parts.append(f"Vardiya: {filters['shift']}")

        if filters.get('unit_ids'):
            filter_parts.append(f"Birim sayisi: {len(filters['unit_ids'])}")

        return ", ".join(filter_parts) if filter_parts else "Filtre yok"

    def generate_device_report(self, device):
        """Generate individual device report"""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72,
            title=f"Cihaz Raporu - {device.name}"
        )

        story = []

        # Header
        story.extend(self.create_header())

        # Title
        title = f"CIHAZ RAPORU - {self.safe_text(device.name)}"
        story.append(Paragraph(title, self.styles['CustomTitle']))
        story.append(Spacer(1, 20))

        # Device info table
        device_info = [
            ['Cihaz Bilgileri', ''],
            ['Seri Numarasi', self.safe_text(device.serial_number)],
            ['Ad', self.safe_text(device.name)],
            ['Model', self.safe_text(device.model) if device.model else '-'],
            ['Uretici', self.safe_text(device.manufacturer) if device.manufacturer else '-'],
            ['Birim', self.safe_text(device.unit.name)],
            ['Lokasyon', self.safe_text(device.location.name) if device.location else '-'],
            ['Kurulum Tarihi', device.installation_date.strftime('%d.%m.%Y') if device.installation_date else '-'],
            ['Durum', 'Aktif' if device.is_active else 'Pasif']
        ]

        info_table = Table(device_info, colWidths=[6 * cm, 10 * cm])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))

        story.append(info_table)
        story.append(Spacer(1, 30))

        # Statistics - FIX: Proper SQLAlchemy query
        from app.models import Stopping
        stoppings = Stopping.query.filter_by(device_id=device.id).all()

        if stoppings:
            story.append(Paragraph("DURUS ISTATISTIKLERI", self.styles['CustomSubtitle']))

            # Calculate statistics
            total_stoppings = len(stoppings)
            bakim_count = len([s for s in stoppings if s.stop_type == 'Bakım'])
            ariza_count = len([s for s in stoppings if s.stop_type == 'Arıza'])
            total_duration_minutes = sum([s.duration or 0 for s in stoppings])
            total_duration_formatted = f"{total_duration_minutes // 60}:{total_duration_minutes % 60:02d}"

            stats_data = [
                ['Istatistik', 'Deger'],
                ['Toplam Durus', str(total_stoppings)],
                ['Bakim Duruslari', str(bakim_count)],
                ['Ariza Duruslari', str(ariza_count)],
                ['Toplam Sure', total_duration_formatted],
            ]

            stats_table = Table(stats_data, colWidths=[8 * cm, 8 * cm])
            stats_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495e')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
            ]))

            story.append(stats_table)
            story.append(Spacer(1, 20))

            # Device specific charts
            if total_stoppings > 0:
                story.append(Paragraph("CIHAZ DURUS ANALIZI", self.styles['CustomSubtitle']))
                story.extend(self.create_device_charts(stoppings))
                story.append(Spacer(1, 20))

            # Recent stoppings table - FIX: Proper SQLAlchemy query
            recent_stoppings = Stopping.query.filter_by(device_id=device.id).order_by(Stopping.date.desc()).limit(
                20).all()
            if recent_stoppings:
                story.append(Paragraph("SON DURUSLAR", self.styles['CustomSubtitle']))
                story.extend(self.create_stopping_table(recent_stoppings))
        else:
            story.append(Paragraph("Bu cihaz icin henuz durus kaydi bulunmamaktadir.",
                                   self.styles['TurkishText']))

        # Footer
        story.append(Spacer(1, 30))
        footer_text = f"Bu rapor {datetime.now().strftime('%d.%m.%Y %H:%M')} tarihinde sistem tarafindan otomatik olarak olusturulmustur."
        story.append(Paragraph(footer_text, self.styles['HeaderInfo']))

        doc.build(story)
        buffer.seek(0)
        return buffer

    def create_device_charts(self, stoppings):
        """Create device-specific charts"""
        story = []

        # 1. Monthly trend chart
        monthly_counts = {}
        for stopping in stoppings:
            month_key = stopping.date.strftime('%Y-%m')
            monthly_counts[month_key] = monthly_counts.get(month_key, 0) + 1

        if len(monthly_counts) > 1:
            sorted_months = sorted(monthly_counts.keys())
            chart_data = []

            for month in sorted_months[-12:]:  # Last 12 months
                month_display = month.replace('-', '/')  # 2024-08 -> 2024/08
                chart_data.append({
                    'x': month_display,
                    'y': monthly_counts[month]
                })

            if len(chart_data) > 1:  # En az 2 data point olmalı
                chart_buffer = self.create_chart_matplotlib(chart_data, 'line', 'Aylik Durus Trendi')
                chart_img = Image(chart_buffer, width=12 * cm, height=8 * cm)
                story.append(chart_img)
                story.append(Spacer(1, 20))

        # 2. Stop type distribution for this device
        stop_type_counts = {}
        for stopping in stoppings:
            stop_type = stopping.stop_type
            stop_type_counts[stop_type] = stop_type_counts.get(stop_type, 0) + 1

        if stop_type_counts and len(stop_type_counts) > 0:
            chart_data = []

            # Sadece mevcut türler için chart oluştur
            if 'Bakım' in stop_type_counts:
                chart_data.append({'label': 'Bakim', 'value': stop_type_counts['Bakım'], 'color': '#3498db'})
            if 'Arıza' in stop_type_counts:
                chart_data.append({'label': 'Ariza', 'value': stop_type_counts['Arıza'], 'color': '#e74c3c'})

            if chart_data:
                chart_buffer = self.create_chart_matplotlib(chart_data, 'pie', 'Cihaz Durus Turu Dagilimi')
                chart_img = Image(chart_buffer, width=12 * cm, height=8 * cm)
                story.append(chart_img)
                story.append(Spacer(1, 20))

        return story