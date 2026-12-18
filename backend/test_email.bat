@echo off
cd /d "C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend"
set KERAS_BACKEND=torch
C:\Users\druva\AppData\Local\Programs\Python\Python313\python.exe -c "
import os, sys
os.chdir('.')
os.environ['KERAS_BACKEND'] = 'torch'

from app.services.email_service import send_screening_report_email, check_mail_configured

# Test mail config
ok, err = check_mail_configured()
print('Mail configured:', ok, 'err:', err)

# Create a minimal test PDF
import tempfile
test_pdf = os.path.join(os.getcwd(), 'test_email_report.pdf')
pdf_lines = [
    b'%PDF-1.4\n',
    b'%âãÏÓ\n',
    b'1 0 obj\n',
    b'<< /Type /Catalog /Pages 2 0 R >>\n',
    b'2 0 obj\n',
    b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>\n',
    b'3 0 obj\n',
    b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\n',
    b'4 0 obj\n',
    b'<< /Length 500 >>\n',
    b'stream\n',
    b'BT /F1 24 Tf 100 700 Td (DR Vision AI Test Report) Tj ET\n',
    b'endstream\n',
    b'5 0 obj\n',
    b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\n',
    b'endstream\n',
    b'xref\n',
    b'0 6\n',
    b'0000000000 65535 f \n',
    b'0000000010 00000 n \n',
    b'0000000060 00000 n \n',
    b'0000000110 00000 n \n',
    b'0000000250 00000 n \n',
    b'trailer\n',
    b'<< /Size 6 /Root 1 0 R >>\n',
    b'startxref\n',
    b'320\n',
    b'%%EOF\n',
]
with open(test_pdf, 'wb') as f:
    for line in pdf_lines:
        f.write(line)

# Test email with SMTP fallback (token_data=None)
result = send_screening_report_email(
    recipient='drvisionainorepy@gmail.com',
    screening_id='TEST001',
    report_id='TEST001',
    patient_name='Test Patient',
    generated_at='2026-12-18',
    pdf_path=test_pdf,
    patient_id=None,
    log_entry=False,
    token_data=None  # Use SMTP fallback
)
print('Email result:', result)

# Clean up
import os
if os.path.exists(test_pdf):
    os.remove(test_pdf)
"