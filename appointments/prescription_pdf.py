from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch


def generate_prescription_pdf(prescription):
    """
    Generates a professional, print-ready electronic prescription PDF
    matching Lifecare Hospital's Navy & Teal healthcare aesthetic.

    Args:
        prescription (Prescription): Model instance with related patient, doctor,
                                    appointment, and prescription items pre-fetched.

    Returns:
        BytesIO: In-memory binary stream containing generated PDF.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Brand Colors
    navy = colors.HexColor('#0a1f33')
    teal = colors.HexColor('#00a896')
    charcoal = colors.HexColor('#2c3e50')
    light_bg = colors.HexColor('#f8f9fa')
    border_gray = colors.HexColor('#dee2e6')

    # Custom Typography Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=navy,
        spaceAfter=2
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=teal,
        spaceAfter=4
    )

    hospital_contact_style = ParagraphStyle(
        'HospitalContact',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#6c757d'),
        alignment=2  # Right aligned
    )

    section_heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=14,
        textColor=navy,
        spaceAfter=4
    )

    body_style = ParagraphStyle(
        'BodyDark',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=charcoal
    )

    body_bold = ParagraphStyle(
        'BodyBold',
        parent=body_style,
        fontName='Helvetica-Bold'
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=11,
        textColor=colors.white,
        alignment=1  # Centered
    )

    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11,
        textColor=charcoal
    )

    table_cell_center = ParagraphStyle(
        'TableCellCenter',
        parent=table_cell_style,
        alignment=1
    )

    story = []

    # 1. HEADER SECTION (Hospital Brand & Contact)
    header_left = [
        Paragraph("LIFECARE HOSPITAL", title_style),
        Paragraph("Advanced Medical Care & Specialist Polyclinic", subtitle_style),
        Paragraph("<b>Department:</b> " + (prescription.doctor.department or "General Medicine"), subtitle_style),
    ]

    header_right = [
        Paragraph("<b>Lifecare Central Hospital</b>", hospital_contact_style),
        Paragraph("100 Healthcare Boulevard, Metro City", hospital_contact_style),
        Paragraph("Phone: +1 (800) 555-CARE | 24x7 Emergency", hospital_contact_style),
        Paragraph("Email: care@lifecarehospital.org", hospital_contact_style),
        Paragraph("Web: www.lifecarehospital.org", hospital_contact_style),
    ]

    header_table = Table([[header_left, header_right]], colWidths=[4.0 * inch, 3.5 * inch])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(header_table)

    # Decorative Teal Divider
    story.append(HRFlowable(width="100%", thickness=2, color=teal, spaceBefore=2, spaceAfter=8))

    # 2. PRESCRIPTION METADATA BAR
    rx_id_str = f"RX-{prescription.id:05d}"
    appt_id_str = f"APT-{prescription.appointment.id:05d}"
    meta_data = [
        [
            Paragraph(f"<b>Prescription Ref:</b> <font color='#00a896'>#{rx_id_str}</font>", body_style),
            Paragraph(f"<b>Prescription Date:</b> {prescription.prescription_date.strftime('%B %d, %Y')}", body_style),
            Paragraph(f"<b>Consultation Ref:</b> #{appt_id_str}", body_style),
        ]
    ]
    meta_table = Table(meta_data, colWidths=[2.5 * inch, 2.5 * inch, 2.5 * inch])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), light_bg),
        ('BOX', (0, 0), (-1, -1), 1, border_gray),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # 3. PATIENT & DOCTOR 2-COLUMN DOSSIER
    patient = prescription.patient
    doctor = prescription.doctor

    patient_info = [
        Paragraph("<b>PATIENT DOSSIER</b>", section_heading_style),
        Paragraph(f"<b>Name:</b> {patient.user.get_full_name() or patient.user.username}", body_style),
        Paragraph(f"<b>Patient ID:</b> {patient.patient_id}", body_style),
        Paragraph(f"<b>Gender / Blood:</b> {patient.gender or 'N/A'} | {patient.blood_group or 'Unknown'}", body_style),
        Paragraph(f"<b>Phone:</b> {patient.phone_number or 'N/A'}", body_style),
    ]

    doctor_info = [
        Paragraph("<b>CONSULTING PHYSICIAN</b>", section_heading_style),
        Paragraph(f"<b>Doctor:</b> Dr. {doctor.user.get_full_name() or doctor.user.username}", body_style),
        Paragraph(f"<b>Specialization:</b> {doctor.specialization} ({doctor.department})", body_style),
        Paragraph(f"<b>Qualifications:</b> {doctor.qualification or 'MBBS'}", body_style),
        Paragraph(f"<b>Doctor ID:</b> {doctor.doctor_id}", body_style),
    ]

    patient_doctor_table = Table([[patient_info, doctor_info]], colWidths=[3.75 * inch, 3.75 * inch])
    patient_doctor_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fafbfc')),
        ('BOX', (0, 0), (-1, -1), 1, border_gray),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    story.append(patient_doctor_table)
    story.append(Spacer(1, 12))

    # 4. CLINICAL DIAGNOSIS & SYMPTOMS
    diag_rows = [
        [
            Paragraph("<b>Clinical Diagnosis:</b>", body_bold),
            Paragraph(prescription.diagnosis.replace('\n', '<br/>'), body_style)
        ]
    ]
    if prescription.symptoms:
        diag_rows.append([
            Paragraph("<b>Symptoms:</b>", body_bold),
            Paragraph(prescription.symptoms.replace('\n', '<br/>'), body_style)
        ])

    diag_table = Table(diag_rows, colWidths=[1.5 * inch, 6.0 * inch])
    diag_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(diag_table)
    story.append(Spacer(1, 10))

    # 5. RX MEDICINES TABLE
    story.append(Paragraph("<b><font color='#0a1f33'>℞ PRESCRIBED MEDICATIONS</font></b>", section_heading_style))
    story.append(Spacer(1, 4))

    table_data = [[
        Paragraph("#", table_header_style),
        Paragraph("Medicine & Category", table_header_style),
        Paragraph("Dosage", table_header_style),
        Paragraph("Frequency", table_header_style),
        Paragraph("Duration", table_header_style),
        Paragraph("Specific Advice", table_header_style),
    ]]

    items = prescription.items.select_related('medicine').all()
    for idx, item in enumerate(items, start=1):
        med_label = f"<b>{item.medicine.name}</b><br/><font color='#6c757d' size='7.5'>{item.medicine.category}</font>"
        table_data.append([
            Paragraph(str(idx), table_cell_center),
            Paragraph(med_label, table_cell_style),
            Paragraph(item.dosage, table_cell_style),
            Paragraph(item.frequency, table_cell_style),
            Paragraph(item.duration, table_cell_style),
            Paragraph(item.special_instructions or "—", table_cell_style),
        ])

    med_table = Table(
        table_data,
        colWidths=[0.35 * inch, 2.3 * inch, 1.1 * inch, 1.35 * inch, 1.0 * inch, 1.4 * inch]
    )

    t_style = [
        ('BACKGROUND', (0, 0), (-1, 0), navy),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, border_gray),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
    ]

    # Alternating row background
    for r in range(1, len(table_data)):
        if r % 2 == 0:
            t_style.append(('BACKGROUND', (0, r), (-1, r), colors.HexColor('#f8f9fa')))

    med_table.setStyle(TableStyle(t_style))
    story.append(med_table)
    story.append(Spacer(1, 14))

    # 6. GENERAL & DIETARY ADVICE (if present)
    if prescription.instructions:
        story.append(Paragraph("<b>General Advice & Dietary Instructions:</b>", section_heading_style))
        advice_table = Table(
            [[Paragraph(prescription.instructions.replace('\n', '<br/>'), body_style)]],
            colWidths=[7.5 * inch]
        )
        advice_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), light_bg),
            ('BOX', (0, 0), (-1, -1), 1, border_gray),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ]))
        story.append(advice_table)
        story.append(Spacer(1, 20))

    # 7. SIGNATURE & VERIFICATION FOOTER
    sig_data = [
        [
            Paragraph(
                "<font color='#6c757d' size='7.5'><i>This prescription is electronically signed and securely stored in Lifecare Hospital Health Records. Keep safely for hospital visits and pharmacy dispensing.</i></font>",
                body_style
            ),
            Paragraph(
                f"<br/><br/>_______________________________<br/><b>Dr. {doctor.user.get_full_name() or doctor.user.username}</b><br/><font size='7.5' color='#6c757d'>Authorized Medical Practitioner<br/>Reg No: {doctor.doctor_id}</font>",
                ParagraphStyle('SigBlock', parent=body_style, alignment=2)
            )
        ]
    ]
    sig_table = Table(sig_data, colWidths=[4.5 * inch, 3.0 * inch])
    sig_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(sig_table)

    doc.build(story)
    buffer.seek(0)
    return buffer
