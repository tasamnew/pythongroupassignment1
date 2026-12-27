import csv
import io
from pathlib import Path

from fpdf import FPDF

BASE_DIR = Path(__file__).resolve().parent
EXPORTS_DIR = BASE_DIR / "exports"


def _student_row(student):
    data = student.to_dict() if hasattr(student, "to_dict") else dict(student)
    cgpa_val = data.get("cgpa", 0.0)
    try:
        cgpa_str = f"{float(cgpa_val):.2f}"
    except (TypeError, ValueError):
        cgpa_str = "0.00"

    return {
        "student_id": str(data.get("student_id", "")),
        "name": str(data.get("full_name") or data.get("name") or ""),
        "email": str(data.get("email", "")),
        "program": str(data.get("program", "")),
        "cgpa": cgpa_str,
    }


def export_students(students):
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    target = EXPORTS_DIR / "students_export.txt"
    rows = [_student_row(s) for s in students]

    lines = ["Student ID | Name | Email | Program | CGPA"]
    for r in rows:
        lines.append(
            f"{r['student_id']} | {r['name']} | {r['email']} | {r['program']} | {r['cgpa']}"
        )

    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def build_students_csv_bytes(students):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Student ID", "Name", "Email", "Program", "CGPA"])
    for s in students:
        r = _student_row(s)
        writer.writerow([r["student_id"], r["name"], r["email"], r["program"], r["cgpa"]])
    return buf.getvalue().encode("utf-8-sig")


def build_students_pdf_bytes(students):
    rows = [_student_row(s) for s in students]

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, "Student Records Report", ln=True)

    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 7, f"Total Students: {len(rows)}", ln=True)
    pdf.ln(3)

    widths = [35, 65, 78, 70, 24]
    headers = ["Student ID", "Name", "Email", "Program", "CGPA"]

    pdf.set_fill_color(30, 58, 138)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 10)
    for w, h in zip(widths, headers):
        pdf.cell(w, 8, h, border=1, fill=True)
    pdf.ln()

    pdf.set_text_color(17, 24, 39)
    pdf.set_font("Helvetica", "", 9)
    for idx, r in enumerate(rows):
        if idx % 2 == 1:
            pdf.set_fill_color(241, 245, 249)
            fill = True
        else:
            fill = False

        vals = [r["student_id"], r["name"], r["email"], r["program"], r["cgpa"]]
        aligns = ["L", "L", "L", "L", "R"]
        for w, val, align in zip(widths, vals, aligns):
            safe_val = val.encode("latin-1", errors="replace").decode("latin-1")
            pdf.cell(w, 7.5, safe_val, border=1, align=align, fill=fill)
        pdf.ln()

    out = pdf.output()
    if isinstance(out, (bytes, bytearray)):
        return bytes(out)
    return out.encode("latin-1")
