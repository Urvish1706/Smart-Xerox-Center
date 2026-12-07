import os
import io
from decimal import Decimal
from django.conf import settings
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

from dashboard.models import ShopSettings
from printing.services.qr_service import QRCodeService


class InvoiceGenerator:
    @classmethod
    def generate_invoice_pdf(cls, order):
        """
        Generates a professional PDF invoice for a PrintOrder and returns bytes.
        """
        shop_settings = ShopSettings.get_settings()
        buffer = io.BytesIO()

        # Document setup
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=15 * mm,
            rightMargin=15 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm
        )

        styles = getSampleStyleSheet()

        # Custom styles
        header_title_style = ParagraphStyle(
            'HeaderTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=22,
            leading=26,
            textColor=colors.HexColor('#2b1055')
        )
        subtitle_style = ParagraphStyle(
            'SubTitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=13,
            textColor=colors.HexColor('#555555')
        )
        invoice_tag_style = ParagraphStyle(
            'InvoiceTag',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=16,
            leading=20,
            alignment=TA_RIGHT,
            textColor=colors.HexColor('#4f46e5')
        )
        right_text = ParagraphStyle(
            'RightText',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=13,
            alignment=TA_RIGHT,
            textColor=colors.HexColor('#444444')
        )
        table_header_style = ParagraphStyle(
            'TableHeader',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=9,
            leading=11,
            textColor=colors.white
        )
        table_cell_style = ParagraphStyle(
            'TableCell',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor('#222222')
        )
        table_cell_right = ParagraphStyle(
            'TableCellRight',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=8.5,
            leading=11,
            alignment=TA_RIGHT,
            textColor=colors.HexColor('#222222')
        )
        total_cell_bold = ParagraphStyle(
            'TotalBold',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=10,
            leading=13,
            alignment=TA_RIGHT,
            textColor=colors.HexColor('#2b1055')
        )

        story = []

        # 1. Header with Shop Details & Invoice Meta
        shop_info_text = f"""
        <b>{shop_settings.shop_name}</b><br/>
        Owner: {shop_settings.owner_name}<br/>
        {shop_settings.address_line}, {shop_settings.city}, {shop_settings.state} - {shop_settings.pincode}<br/>
        Phone: {shop_settings.shop_phone} | Email: {shop_settings.shop_email}<br/>
        GSTIN: {shop_settings.gst_number}
        """

        invoice_meta_text = f"""
        <b>INVOICE</b><br/>
        <b>Invoice #:</b> INV-{order.order_id}<br/>
        <b>Order ID:</b> {order.order_id}<br/>
        <b>Date:</b> {order.created_at.strftime('%d-%b-%Y %I:%M %p')}<br/>
        <b>Payment Status:</b> <font color="{'#10b981' if order.payment_status == 'PAID' else '#ef4444'}"><b>{order.get_payment_status_display()}</b></font>
        """

        header_table = Table(
            [
                [Paragraph(f"<font color='#2b1055'><b>{shop_settings.shop_name}</b></font>", header_title_style),
                 Paragraph("TAX INVOICE", invoice_tag_style)],
                [Paragraph(shop_info_text, subtitle_style), Paragraph(invoice_meta_text, right_text)]
            ],
            colWidths=[105 * mm, 75 * mm]
        )
        header_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 4 * mm))

        # Divider line
        divider = Table([['']], colWidths=[180 * mm])
        divider.setStyle(TableStyle([
            ('LINEBELOW', (0, 0), (-1, -1), 1.5, colors.HexColor('#4f46e5')),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ]))
        story.append(divider)
        story.append(Spacer(1, 4 * mm))

        # 2. Bill To & Order Summary
        customer_name = order.customer.full_name if order.customer else "Walk-in Customer / Guest"
        customer_phone = order.customer.phone if order.customer else "N/A"
        customer_email = order.customer.email if (order.customer and order.customer.email) else "N/A"

        bill_to_text = f"""
        <b>BILL TO:</b><br/>
        <b>Name:</b> {customer_name}<br/>
        <b>Contact:</b> {customer_phone}<br/>
        <b>Email:</b> {customer_email}
        """

        order_spec_text = f"""
        <b>PRINT SPECIFICATIONS:</b><br/>
        <b>Paper:</b> {order.paper_size.name} ({order.get_paper_quality_display()})<br/>
        <b>Mode:</b> {order.get_color_mode_display()} | <b>Sides:</b> {order.get_print_side_display()}<br/>
        <b>Copies:</b> {order.copies} | <b>Pages/Doc:</b> {order.base_pages_count}
        """

        meta_table = Table(
            [[Paragraph(bill_to_text, subtitle_style), Paragraph(order_spec_text, subtitle_style)]],
            colWidths=[90 * mm, 90 * mm]
        )
        meta_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 5 * mm))

        # 3. Itemized Billing Table
        table_data = [
            [
                Paragraph("<b>Item & Description</b>", table_header_style),
                Paragraph("<b>Qty / Sides</b>", table_header_style),
                Paragraph("<b>Rate (₹)</b>", table_header_style),
                Paragraph("<b>Amount (₹)</b>", table_header_style)
            ]
        ]

        # Base printing item
        printing_desc = f"Printing Service: {order.paper_size.name} - {order.get_color_mode_display()} ({order.get_print_side_display()})<br/>"
        if order.page_range_type == 'CUSTOM' and order.custom_page_range:
            printing_desc += f"<font size='7' color='#666'>Selected Pages: {order.custom_page_range}</font>"
        else:
            printing_desc += f"<font size='7' color='#666'>All Pages ({order.base_pages_count} pages x {order.copies} copies)</font>"
        subtotal = Decimal(str(order.subtotal or 0))
        binding_cost = Decimal(str(order.binding_cost or 0))
        lamination_cost = Decimal(str(order.lamination_cost or 0))
        urgent_cost = Decimal(str(order.urgent_cost or 0))
        paper_quality_cost = Decimal(str(order.paper_quality_cost or 0))
        base_printing_amount = subtotal - binding_cost - lamination_cost - urgent_cost - paper_quality_cost

        table_data.append([
            Paragraph(printing_desc, table_cell_style),
            Paragraph(f"{order.total_sides_printed} sides", table_cell_style),
            Paragraph(f"₹{order.rate_per_side}", table_cell_right),
            Paragraph(f"₹{base_printing_amount:.2f}", table_cell_right)
        ])

        # Paper quality surcharge if applicable
        if order.paper_quality_cost > 0:
            table_data.append([
                Paragraph("Premium Paper Surcharge (100 GSM Bond)", table_cell_style),
                Paragraph(f"{order.sheets_used} sheets", table_cell_style),
                Paragraph("₹1.00", table_cell_right),
                Paragraph(f"₹{order.paper_quality_cost:.2f}", table_cell_right)
            ])

        # Binding if applicable
        if order.binding != 'NONE' and order.binding_cost > 0:
            table_data.append([
                Paragraph(f"Binding Service: {order.get_binding_display()}", table_cell_style),
                Paragraph(f"{order.copies} document(s)", table_cell_style),
                Paragraph("-", table_cell_right),
                Paragraph(f"₹{order.binding_cost:.2f}", table_cell_right)
            ])

        # Lamination if applicable
        if order.lamination and order.lamination_cost > 0:
            table_data.append([
                Paragraph("Protective Document Lamination", table_cell_style),
                Paragraph(f"{order.copies} set(s)", table_cell_style),
                Paragraph("-", table_cell_right),
                Paragraph(f"₹{order.lamination_cost:.2f}", table_cell_right)
            ])

        # Urgent surcharge if applicable
        if order.is_urgent and order.urgent_cost > 0:
            table_data.append([
                Paragraph("Priority Rush Order Processing (Urgent)", table_cell_style),
                Paragraph("1 service", table_cell_style),
                Paragraph("₹20.00", table_cell_right),
                Paragraph(f"₹{order.urgent_cost:.2f}", table_cell_right)
            ])

        # Subtotal, Tax, and Total rows
        table_data.append([
            Paragraph("", table_cell_style),
            Paragraph("", table_cell_style),
            Paragraph("<b>Subtotal:</b>", table_cell_right),
            Paragraph(f"<b>₹{order.subtotal:.2f}</b>", table_cell_right)
        ])

        if order.tax_amount > 0:
            table_data.append([
                Paragraph("", table_cell_style),
                Paragraph("", table_cell_style),
                Paragraph(f"<b>GST / Tax:</b>", table_cell_right),
                Paragraph(f"₹{order.tax_amount:.2f}", table_cell_right)
            ])

        if order.discount_amount > 0:
            table_data.append([
                Paragraph("", table_cell_style),
                Paragraph("", table_cell_style),
                Paragraph("<b>Discount:</b>", table_cell_right),
                Paragraph(f"-₹{order.discount_amount:.2f}", table_cell_right)
            ])

        table_data.append([
            Paragraph("", table_cell_style),
            Paragraph("", table_cell_style),
            Paragraph("<b>GRAND TOTAL:</b>", total_cell_bold),
            Paragraph(f"<b>₹{order.total_price:.2f}</b>", total_cell_bold)
        ])

        items_table = Table(table_data, colWidths=[85 * mm, 30 * mm, 30 * mm, 35 * mm])
        items_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2b1055')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, len(table_data) - 4 if order.tax_amount > 0 else len(table_data) - 3), 0.5, colors.HexColor('#e2e8f0')),
            ('PADDING', (0, 0), (-1, -1), 4.5),
            ('LINEBELOW', (0, -1), (-1, -1), 1.5, colors.HexColor('#2b1055')),
            ('BACKGROUND', (2, -1), (-1, -1), colors.HexColor('#f1f5f9')),
        ]))
        story.append(items_table)
        story.append(Spacer(1, 6 * mm))

        # 4. QR Code & Footer Info
        tracking_qr_path = QRCodeService.generate_order_tracking_qr(order.order_token)
        qr_img = RLImage(tracking_qr_path, width=28 * mm, height=28 * mm)

        footer_text = f"""
        <b>Scan QR to Track Live Status:</b><br/>
        Token: {order.order_token}<br/>
        <font color='#666'>Thank you for choosing {shop_settings.shop_name}!<br/>
        Computers & Xerox Center, Ahmedabad. For support, call {shop_settings.shop_phone}.</font>
        """

        footer_table = Table(
            [[qr_img, Paragraph(footer_text, subtitle_style)]],
            colWidths=[32 * mm, 148 * mm]
        )
        footer_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(footer_table)

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes
