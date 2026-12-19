"""Tests for DOCX formatting engine, profile schema v2.0, and built-in presets."""

import json
import os
import tempfile
import unittest
from pathlib import Path

import pypandoc
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from pdf3md.formatters.docx_formatter import apply_docx_formatting
from pdf3md.formatters.profile_manager import ProfileManager
from pdf3md.formatters.profile_schema import (
    DEFAULT_PROFILE,
    PROFILE_SCHEMA_VERSION,
    get_builtin_presets,
    merge_with_defaults,
    validate_profile,
)

SAMPLE_MD = """# Engineering Spec: Signal Module

## 1. Overview

First paragraph explaining the system architecture and timing budget.

Second paragraph with `sample_rate = 48000`, **bold text**, and [reference](https://example.com).

### 1.1 Requirements

- Primary requirement A
  - Nested sub-requirement A1
  - Nested sub-requirement A2
- Primary requirement B

> **Reviewer note:** Check thermal headroom at +70 C before tape-out.

---

## 2. Parameters

| Parameter | 4-7 Data | Nominal | Notes |
|---|---|---|---|
| Sampling rate | `Fs` | 48.0 kHz | Main mode |
| Dynamic range | `DR` | 112 dB | A-weighted |
| Supply current | `Idd` | 45 mA | At 3.3 V |

## 3. Code Example

```python
def init_dsp(fs_hz: int = 48000) -> dict:
    return {"fs": fs_hz, "enabled": True}
```
"""


def _render_formatted_doc(md_text: str, profile: dict, title: str = "Spec") -> Document:
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        path = tmp.name
    try:
        pypandoc.convert_text(md_text, "docx", format="md", outputfile=path)
        apply_docx_formatting(path, profile, document_title=title)
        return Document(path)
    finally:
        if os.path.exists(path):
            os.remove(path)


class TestProfileSchemaAndManager(unittest.TestCase):
    def test_default_and_presets_valid(self):
        ok, err = validate_profile(DEFAULT_PROFILE, strict=True)
        self.assertTrue(ok, f"DEFAULT_PROFILE invalid: {err}")

        presets = get_builtin_presets()
        names = [p["name"] for p in presets]
        self.assertIn("Research Review", names)
        self.assertIn("GOST Academic", names)
        for preset in presets:
            ok, err = validate_profile(preset, strict=True)
            self.assertTrue(ok, f"Preset {preset['name']} invalid: {err}")

    def test_legacy_v1_profile_merges_cleanly(self):
        legacy = {
            "name": "Legacy Custom",
            "version": "1.0",
            "page": {
                "width": 8.5,
                "height": 11.0,
                "top_margin": 0.5,
                "bottom_margin": 0.5,
                "left_margin": 0.8,
                "right_margin": 0.5,
            },
            "fonts": {
                "body": {"name": "Arial", "size": 11},
                "heading1": {"name": "Arial", "size": 16},
                "heading2": {"name": "Arial", "size": 13},
                "heading3": {"name": "Arial", "size": 11},
                "heading4": {"name": "Arial", "size": 10},
                "heading5": {"name": "Arial", "size": 10},
                "heading6": {"name": "Arial", "size": 10},
                "table_header": {"name": "Arial", "size": 10},
                "table_body": {"name": "Arial", "size": 10},
            },
            "headings": {
                "h1_size": 16,
                "h2_size": 13,
                "h3_size": 11,
                "h4_size": 10,
                "h5_size": 10,
                "h6_size": 10,
            },
            "tables": {"border_width": 6, "border_color": "222222"},
        }
        ok, err = validate_profile(legacy, strict=True)
        self.assertTrue(ok, f"Legacy v1 profile failed validation: {err}")
        merged = merge_with_defaults(legacy)
        self.assertEqual(merged["fonts"]["body"]["name"], "Arial")
        self.assertIn("blocks", merged)
        self.assertIn("lists", merged)
        self.assertIn("header_footer", merged)

    def test_profile_manager_upgrades_v1_default_and_seeds_presets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            default_file = Path(tmpdir) / "default.json"
            # Write an old v1.0 default.json
            default_file.write_text(
                json.dumps({"name": "Default", "version": "1.0", "paragraph": {"space_after": 0}}),
                encoding="utf-8",
            )
            pm = ProfileManager(storage_dir=tmpdir)
            loaded_default = pm.get_default_profile()
            self.assertEqual(loaded_default["version"], PROFILE_SCHEMA_VERSION)
            self.assertGreater(loaded_default["paragraph"]["space_after"], 0)

            listed = pm.list_profiles()
            names = [p["name"] for p in listed]
            self.assertEqual(names[0], "Default")
            self.assertIn("Research Review", names)
            self.assertIn("GOST Academic", names)


class TestDocxFormattingEngine(unittest.TestCase):
    def test_default_engineering_layout(self):
        doc = _render_formatted_doc(SAMPLE_MD, DEFAULT_PROFILE, title="Signal_Module")

        # Page dimensions are A4 with comfortable margins
        sec = doc.sections[0]
        self.assertAlmostEqual(sec.page_width.inches, 8.27, places=2)
        self.assertAlmostEqual(sec.left_margin.inches, 0.98, places=2)
        self.assertTrue(sec.different_first_page_header_footer)

        # Running header on pages 2+ contains H1 title
        header_text = "".join(p.text for p in sec.header.paragraphs)
        self.assertIn("Engineering Spec: Signal Module", header_text)

        # H1 has 0 space_before at top of document, keep_with_next, and bottom border
        h1 = next(p for p in doc.paragraphs if p.style.name == "Heading 1")
        self.assertEqual(h1.paragraph_format.space_before, Pt(0))
        self.assertTrue(h1.paragraph_format.keep_with_next)
        self.assertIsNotNone(h1._element.find(".//" + qn("w:pBdr")))

        # Body paragraphs (First Paragraph & Body Text) get spacing & font
        body_p = next(p for p in doc.paragraphs if "Second paragraph" in p.text)
        self.assertEqual(body_p.paragraph_format.space_after, Pt(6))
        self.assertAlmostEqual(body_p.paragraph_format.line_spacing, 1.22, places=2)

        # Inline code run keeps monospace font + shading and is NOT overwritten
        code_run = next(r for r in body_p.runs if "sample_rate" in r.text)
        self.assertEqual(code_run.font.name, "Consolas")
        self.assertIsNotNone(code_run._element.find(".//" + qn("w:shd")))

        # Nested lists get progressive indentation
        parent_li = next(p for p in doc.paragraphs if "Primary requirement A" in p.text)
        child_li = next(p for p in doc.paragraphs if "Nested sub-requirement A1" in p.text)
        self.assertGreater(child_li.paragraph_format.left_indent, parent_li.paragraph_format.left_indent)
        self.assertLess(parent_li.paragraph_format.first_line_indent, 0)

        # Blockquote gets shading and left accent border
        quote_p = next(p for p in doc.paragraphs if "Reviewer note" in p.text)
        self.assertIsNotNone(quote_p._element.find(".//" + qn("w:shd")))
        self.assertIsNotNone(quote_p._element.find(".//" + qn("w:pBdr")))

        # Code block gets monospace font, shading, and borders
        code_p = next(p for p in doc.paragraphs if p.style.name == "Source Code")
        self.assertIsNotNone(code_p._element.find(".//" + qn("w:shd")))
        self.assertIsNotNone(code_p._element.find(".//" + qn("w:pBdr")))
        self.assertTrue(all(r.font.name == "Consolas" for r in code_p.runs if r.text.strip()))

        # Table formatting: header shading, tblHeader, cantSplit, cell margins, no header corruption
        table = doc.tables[0]
        self.assertEqual(table.rows[0].cells[1].text.strip(), "4-7 Data")
        self.assertIsNotNone(table.rows[0]._tr.find(".//" + qn("w:tblHeader")))
        self.assertIsNotNone(table.rows[1]._tr.find(".//" + qn("w:cantSplit")))
        self.assertIsNotNone(table._tbl.tblPr.find(qn("w:tblCellMar")))
        self.assertIsNotNone(table.rows[0].cells[0]._tc.find(".//" + qn("w:shd")))
        # Zebra shading on row index 2
        self.assertIsNotNone(table.rows[2].cells[0]._tc.find(".//" + qn("w:shd")))

    def test_research_review_and_gost_indents(self):
        presets = {p["name"]: p for p in get_builtin_presets()}

        review_doc = _render_formatted_doc(SAMPLE_MD, presets["Research Review"])
        self.assertAlmostEqual(review_doc.sections[0].right_margin.inches, 1.50, places=2)
        body_p = next(p for p in review_doc.paragraphs if "First paragraph" in p.text)
        self.assertAlmostEqual(body_p.paragraph_format.first_line_indent.inches, 0.39, places=2)
        self.assertEqual(body_p.paragraph_format.alignment, WD_ALIGN_PARAGRAPH.JUSTIFY)

        gost_doc = _render_formatted_doc(SAMPLE_MD, presets["GOST Academic"])
        self.assertAlmostEqual(gost_doc.sections[0].left_margin.inches, 1.18, places=2)
        gost_body = next(p for p in gost_doc.paragraphs if "First paragraph" in p.text)
        self.assertAlmostEqual(gost_body.paragraph_format.first_line_indent.inches, 0.49, places=2)
        self.assertAlmostEqual(gost_body.paragraph_format.line_spacing, 1.5, places=2)
        # Headings must never inherit first-line indent
        gost_h2 = next(p for p in gost_doc.paragraphs if p.style.name == "Heading 2")
        self.assertEqual(gost_h2.paragraph_format.first_line_indent, Pt(0))

    def test_images_are_preserved(self):
        # 1x1 transparent PNG
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
            b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = Path(tmpdir) / "plot.png"
            img_path.write_bytes(png_bytes)
            md = f"# Figure Test\n\n![Measurement plot]({img_path})\n\nCaption text below.\n"
            doc = _render_formatted_doc(md, DEFAULT_PROFILE)
            blips = doc.element.body.findall(
                ".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
            )
            self.assertEqual(len(blips), 1, "Embedded image must not be stripped by cleaner")


if __name__ == "__main__":
    unittest.main()
