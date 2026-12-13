"""Exercise actual file operations in the isolated HarmonyOS test project."""
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile


def png():
    from PIL import Image
    data = BytesIO()
    Image.new("RGB", (1, 1), (11, 22, 33)).save(data, format="PNG")
    data.seek(0)
    with Image.open(data) as image:
        return image.getpixel((0, 0)) == (11, 22, 33)


def xml():
    from lxml import etree
    return etree.fromstring(b"<v>42</v>").text == "42"


def spreadsheet():
    from openpyxl import load_workbook
    book = load_workbook("case.xlsx", read_only=True)
    try:
        return book.active["A1"].value == 42
    finally:
        book.close()


def array():
    import numpy
    return numpy.arange(7).sum() == 21


def frame():
    import pandas
    return pandas.read_csv(BytesIO(b"value\n42\n")).iloc[0, 0] == 42


def docx():
    from docx import Document
    stream = BytesIO()
    doc = Document()
    doc.add_paragraph("测试 42")
    doc.save(stream)
    stream.seek(0)
    return Document(stream).paragraphs[0].text == "测试 42"


def presentation():
    from pptx import Presentation
    stream = BytesIO()
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = "测试 42"
    slides.save(stream)
    stream.seek(0)
    return Presentation(stream).slides[0].shapes.title.text == "测试 42"


def package_checks():
    import xlsxwriter
    with xlsxwriter.Workbook("case.xlsx") as book:
        book.add_worksheet().write_number("A1", 42)
    with ZipFile("case.xlsx") as sheet:
        assert sheet.testzip() is None
        root = ElementTree.fromstring(sheet.read("xl/worksheets/sheet1.xml"))
        assert root.findtext('.//{*}c[@r="A1"]/{*}v') == "42"
    print("XLSX_XML_OK", flush=True)
    for name, check in (("PIL.Image", png), ("lxml.etree", xml), ("openpyxl", spreadsheet),
                        ("numpy", array), ("pandas", frame), ("docx", docx), ("pptx", presentation)):
        try:
            result = "verified" if check() else "wrong-result"
        except (ImportError, OSError) as exc:
            result = type(exc).__name__
        print(f"{name}={result}", flush=True)
    print("PYTHON_CHECKS_DONE", flush=True)


if __name__ == "__main__":
    package_checks()
