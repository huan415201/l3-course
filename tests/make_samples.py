"""Tạo file mẫu để test (dữ liệu giả)."""
from pathlib import Path

OUT = Path(__file__).parent / "samples"
ROWS = [["Ma", "Ten hang", "So luong", "Gia"],
        ["A01", "But bi", "10", "5000"],
        ["A02", "Vo ke ngang", "25", "12000"],
        ["A03", "Thuoc ke", "7", "8000"]]


def make_pdf(name, content, image=False):
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
               b"/Resources << /Font << /F1 5 0 R >> "
               + (b"/XObject << /Im1 6 0 R >> " if image else b"") + b">> >>",
               b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    if image:
        objects.append(b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace "
                       b"/DeviceGray /BitsPerComponent 8 /Length 1 >>\nstream\n\x80\nendstream")
    data, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (i, obj)
    xref = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    data += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    data += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    (OUT / name).write_bytes(data)


def text(x, y, value):
    return f"BT /F1 11 Tf {x} {y} Td ({value}) Tj ET\n"


def table(lines):
    body = "".join(text(65 + c * 110, 705 - r * 25, cell)
                   for r, row in enumerate(ROWS) for c, cell in enumerate(row))
    if lines:
        body += "".join(f"60 {722 - r * 25} m 500 {722 - r * 25} l S\n" for r in range(5))
        body += "".join(f"{60 + c * 110} 722 m {60 + c * 110} 622 l S\n" for c in range(5))
    return body.encode()


OUT.mkdir(exist_ok=True)
make_pdf("co_bang.pdf", table(lines=True))
make_pdf("bang_khong_ke.pdf", table(lines=False))
make_pdf("khong_bang.pdf", text(60, 700, "Day chi la mot doan van, khong co bang nao.").encode())
make_pdf("scan.pdf", b"q 400 0 0 300 60 400 cm /Im1 Do Q", image=True)
(OUT / "gia_docx.docx").write_bytes(b"PK\x03\x04 khong phai PDF")
(OUT / "loi_dong4.csv").write_text("Ma,Ten,Gia\nA01,But,5000\nA02,Vo,12000\nA03,Thuoc\n", encoding="utf-8")
