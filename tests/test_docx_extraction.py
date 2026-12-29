import unittest
from io import BytesIO
from types import SimpleNamespace
from xml.etree.ElementTree import Element, SubElement

from get_texts import _word_lines, extract_text_from_docx

try:
    import docx
except ImportError:
    docx = None


class WordLayoutTests(unittest.TestCase):
    def test_row_order_and_empty_columns_without_optional_readers(self):
        # The prompt tests also run in a standard-library-only environment.
        def cell(text):
            node = Element("{w}tc")
            SubElement(node, "{w}p")
            return SimpleNamespace(_tc=node, paragraphs=[SimpleNamespace(text=text)], tables=[])

        body = Element("{w}body")
        for tag in ("p", "tbl", "p"):
            SubElement(body, "{w}" + tag)
        row = SimpleNamespace(cells=[cell("Fee"), cell(""), cell("5%")])
        document = SimpleNamespace(
            paragraphs=[SimpleNamespace(text="Start"), SimpleNamespace(text="End")],
            tables=[SimpleNamespace(rows=[row])],
        )
        self.assertEqual(list(_word_lines(document, body)), ["Start", "Fee\t\t5%", "End"])


@unittest.skipUnless(docx, "install python-docx to exercise real Word files")
class WordFileTests(unittest.TestCase):
    def extract(self, document):
        data = BytesIO()
        document.save(data)
        data.seek(0)
        return extract_text_from_docx(data)

    def test_table_only_contract(self):
        document = docx.Document()
        table = document.add_table(rows=2, cols=3)
        table.cell(0, 0).merge(table.cell(0, 2)).text = "Delivery terms"
        table.cell(1, 0).text = "Delay"
        table.cell(1, 2).text = "Late delivery penalty: 5% per week"
        self.assertEqual(
            self.extract(document),
            "Delivery terms\t\t\nDelay\t\tLate delivery penalty: 5% per week\n",
        )

    def test_multiple_tables_in_body_order(self):
        document = docx.Document()
        document.add_paragraph("Pricing")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Part"
        table.cell(0, 1).text = "$12"
        document.add_paragraph("Service levels")
        service = document.add_table(rows=1, cols=1).cell(0, 0)
        service.text = "Standard"
        service.add_paragraph("24 hours")
        document.add_paragraph("End")
        self.assertEqual(self.extract(document), "Pricing\nPart\t$12\nService levels\nStandard\n24 hours\nEnd\n")

    def test_paragraphs_keep_blank_lines_and_trailing_newline(self):
        document = docx.Document()
        for text in ("A", "", "B"):
            document.add_paragraph(text)
        self.assertEqual(self.extract(document), "A\n\nB\n")

    def test_nested_table_and_vertical_merge(self):
        document = docx.Document()
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).merge(table.cell(1, 0)).text = "Warranty"
        table.cell(0, 1).add_table(rows=1, cols=1).cell(0, 0).text = "Parts: 12 months"
        table.cell(1, 1).text = "Labour: 6 months"
        text = self.extract(document)
        self.assertEqual(text.count("Warranty"), 1)
        self.assertIn("Parts: 12 months", text)
        self.assertTrue(text.endswith("\tLabour: 6 months\n"))
