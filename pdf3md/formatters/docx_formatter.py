"""DOCX document formatting engine for engineering & research review documents."""

import re
from typing import Dict, Any, Optional, List
from docx.shared import Pt, Inches, Emu, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from .docx_cleaners import (
    remove_leading_metadata,
    process_horizontal_rules,
    remove_shape_lines,
    collapse_empty_paragraphs,
    has_image,
    has_math,
    is_horizontal_rule_element,
)
from .profile_schema import DEFAULT_PROFILE, merge_with_defaults


# Canonical ECMA-376 child ordering for OOXML property elements
_PPR_ORDER = [
    "pStyle",
    "keepNext",
    "keepLines",
    "pageBreakBefore",
    "framePr",
    "widowControl",
    "numPr",
    "suppressLineNumbers",
    "pBdr",
    "shd",
    "tabs",
    "suppressAutoHyphens",
    "kinsoku",
    "wordWrap",
    "overflowPunct",
    "topLinePunct",
    "autoSpaceDE",
    "autoSpaceDN",
    "bidi",
    "adjustRightInd",
    "snapToGrid",
    "spacing",
    "ind",
    "contextualSpacing",
    "mirrorIndents",
    "suppressOverlap",
    "jc",
    "textDirection",
    "textAlignment",
    "textboxTightWrap",
    "outlineLvl",
    "divId",
    "cnfStyle",
    "rPr",
    "sectPr",
    "pPrChange",
]

_TBLPR_ORDER = [
    "tblStyle",
    "tblpPr",
    "tblOverlap",
    "bidiVisual",
    "tblStyleRowBandSize",
    "tblStyleColBandSize",
    "tblW",
    "jc",
    "tblCellSpacing",
    "tblInd",
    "tblBorders",
    "shd",
    "tblLayout",
    "tblCellMar",
    "tblLook",
    "tblCaption",
    "tblDescription",
]

_TCPR_ORDER = [
    "cnfStyle",
    "tcW",
    "gridSpan",
    "hMerge",
    "vMerge",
    "tcBorders",
    "shd",
    "noWrap",
    "tcMar",
    "textDirection",
    "tcFitText",
    "vAlign",
    "hideMark",
]

_RPR_ORDER = [
    "rStyle",
    "rFonts",
    "b",
    "bCs",
    "i",
    "iCs",
    "caps",
    "smallCaps",
    "strike",
    "dstrike",
    "outline",
    "shadow",
    "emboss",
    "imprint",
    "noProof",
    "snapToGrid",
    "vanish",
    "webHidden",
    "color",
    "spacing",
    "w",
    "kern",
    "position",
    "sz",
    "szCs",
    "highlight",
    "u",
    "effect",
    "bdr",
    "shd",
    "fitText",
    "vertAlign",
]

_ALIGNMENT_MAP = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
}

_HEADING_STYLES = {
    "Heading 1",
    "Heading 2",
    "Heading 3",
    "Heading 4",
    "Heading 5",
    "Heading 6",
}

_LIST_STYLES = {
    "Compact",
    "List Paragraph",
    "List Bullet",
    "List Bullet 2",
    "List Bullet 3",
    "List Number",
    "List Number 2",
    "List Number 3",
}

_CODE_PARAGRAPH_STYLES = {"Source Code", "Preformatted Text"}
_QUOTE_STYLES = {"Block Text", "Quote", "Intense Quote"}
_CAPTION_STYLES = {"Caption", "Image Caption", "Table Caption"}
_BODY_STYLES = {"Normal", "Body Text", "First Paragraph"}


def _coerce_float(value, default, minimum=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = float(default)
    if minimum is not None and number < minimum:
        return float(minimum)
    return number


def _clean_hex(value: Any, default: str) -> str:
    if isinstance(value, str):
        cleaned = value.strip().lstrip("#")
        if re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
            return cleaned.upper()
    return default.upper()


def _hex_to_rgb(hex_color: str) -> RGBColor:
    c = _clean_hex(hex_color, "1F2937")
    return RGBColor(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def _insert_ordered(parent, element, order_list: List[str]):
    """Insert an OOXML child element at its ECMA-376 schema-valid position."""
    local_name = element.tag.split("}")[-1]
    existing = parent.find(element.tag)
    if existing is not None:
        parent.remove(existing)

    try:
        target_idx = order_list.index(local_name)
    except ValueError:
        parent.append(element)
        return

    for pos, child in enumerate(list(parent)):
        child_local = child.tag.split("}")[-1]
        try:
            child_idx = order_list.index(child_local)
        except ValueError:
            continue
        if child_idx > target_idx:
            parent.insert(pos, element)
            return

    parent.append(element)


def _set_rfonts(rPr, font_name: str):
    """Set w:rFonts (ascii, hAnsi, cs, eastAsia) cleanly in schema order."""
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        _insert_ordered(rPr, rFonts, _RPR_ORDER)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)
    rFonts.set(qn("w:eastAsia"), font_name)


def _set_run_font(run, font_name: str, size_pt: Optional[float] = None, color_hex: Optional[str] = None, bold: Optional[bool] = None):
    """Apply font family, size, color, and bold to a python-docx Run."""
    run.font.name = font_name
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if color_hex is not None:
        run.font.color.rgb = _hex_to_rgb(color_hex)
    if bold is not None:
        run.bold = bold
    rPr = run._element.get_or_add_rPr()
    _set_rfonts(rPr, font_name)


def _set_run_shading(run, fill_hex: str):
    """Apply subtle background fill (w:shd) to a run (e.g. inline code)."""
    rPr = run._element.get_or_add_rPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), _clean_hex(fill_hex, "EEF2F6"))
    _insert_ordered(rPr, shd, _RPR_ORDER)


def _set_paragraph_shading(paragraph, fill_hex: str):
    """Apply paragraph-level background shading."""
    pPr = paragraph._element.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), _clean_hex(fill_hex, "F8FAFC"))
    _insert_ordered(pPr, shd, _PPR_ORDER)


def _set_paragraph_borders(paragraph, edges: Dict[str, Dict[str, str]]):
    """Set w:pBdr edges on a paragraph in schema-valid order.

    edges maps edge name ('top', 'left', 'bottom', 'right') ->
    {'val': 'single', 'sz': '4', 'space': '4', 'color': 'CBD5E1'}
    """
    pPr = paragraph._element.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    for edge_name in ("top", "left", "bottom", "right"):
        if edge_name not in edges:
            continue
        spec = edges[edge_name]
        edge_el = OxmlElement(f"w:{edge_name}")
        edge_el.set(qn("w:val"), spec.get("val", "single"))
        edge_el.set(qn("w:sz"), str(spec.get("sz", "4")))
        edge_el.set(qn("w:space"), str(spec.get("space", "4")))
        edge_el.set(qn("w:color"), _clean_hex(spec.get("color", "CBD5E1"), "CBD5E1"))
        pBdr.append(edge_el)
    _insert_ordered(pPr, pBdr, _PPR_ORDER)


def _is_inline_code_run(run) -> bool:
    """Return True if a run is inline code (Pandoc 'Verbatim Char' or code token)."""
    style_name = run.style.name if run.style else ""
    if style_name == "Verbatim Char" or style_name.endswith("Tok"):
        return True
    rPr = run._element.find(qn("w:rPr"))
    if rPr is not None:
        rStyle = rPr.find(qn("w:rStyle"))
        if rStyle is not None:
            val = rStyle.get(qn("w:val"), "")
            if val in ("VerbatimChar", "Code") or val.endswith("Tok"):
                return True
    return False


def _is_list_paragraph(paragraph) -> bool:
    """Return True if paragraph is a bulleted or numbered list item."""
    pPr = paragraph._element.find(qn("w:pPr"))
    if pPr is not None and pPr.find(qn("w:numPr")) is not None:
        return True
    style_name = paragraph.style.name if paragraph.style else ""
    return style_name in _LIST_STYLES


def _get_list_level(paragraph) -> int:
    """Return 0-based nesting level for a list paragraph."""
    pPr = paragraph._element.find(qn("w:pPr"))
    if pPr is not None:
        numPr = pPr.find(qn("w:numPr"))
        if numPr is not None:
            ilvl = numPr.find(qn("w:ilvl"))
            if ilvl is not None:
                try:
                    return max(0, int(ilvl.get(qn("w:val"), "0")))
                except ValueError:
                    return 0
    style_name = paragraph.style.name if paragraph.style else ""
    if style_name.endswith("2"):
        return 1
    if style_name.endswith("3"):
        return 2
    return 0


def _classify_paragraph(paragraph) -> str:
    """Classify a paragraph into its semantic role for clean non-clobbering styling."""
    if is_horizontal_rule_element(paragraph._element):
        return "hr"
    style_name = paragraph.style.name if paragraph.style else ""
    if style_name in _HEADING_STYLES:
        return "heading"
    if style_name in _CODE_PARAGRAPH_STYLES:
        return "code"
    if style_name in _QUOTE_STYLES:
        return "quote"
    if style_name in _CAPTION_STYLES:
        return "caption"
    if _is_list_paragraph(paragraph):
        return "list"
    if has_image(paragraph) and not paragraph.text.strip():
        return "image"
    if has_math(paragraph) and not paragraph.text.strip():
        return "math_display"
    return "body"


def _extract_document_title(doc, fallback_filename: Optional[str] = None) -> str:
    """Pick a clean running header title from the first H1 or filename."""
    for p in doc.paragraphs:
        if p.style and p.style.name == "Heading 1" and p.text.strip():
            title = " ".join(p.text.split())
            return title[:72] + "…" if len(title) > 75 else title
    if fallback_filename:
        clean = re.sub(r"\.(md|markdown|txt|pdf|docx)$", "", fallback_filename, flags=re.IGNORECASE)
        clean = clean.replace("_", " ").strip()
        if clean and clean.lower() != "document":
            return clean[:72] + "…" if len(clean) > 75 else clean
    return ""


def _style_hyperlinks_in_paragraph(paragraph, font_name: str, font_size: float, link_color: str = "2563EB"):
    """Style runs inside <w:hyperlink> elements which python-docx omits from paragraph.runs."""
    for hyperlink in paragraph._element.findall(".//" + qn("w:hyperlink")):
        for r in hyperlink.findall(qn("w:r")):
            rPr = r.find(qn("w:rPr"))
            if rPr is None:
                rPr = OxmlElement("w:rPr")
                r.insert(0, rPr)
            _set_rfonts(rPr, font_name)
            sz_val = str(int(round(font_size * 2)))
            sz = OxmlElement("w:sz")
            sz.set(qn("w:val"), sz_val)
            _insert_ordered(rPr, sz, _RPR_ORDER)
            szCs = OxmlElement("w:szCs")
            szCs.set(qn("w:val"), sz_val)
            _insert_ordered(rPr, szCs, _RPR_ORDER)
            color = OxmlElement("w:color")
            color.set(qn("w:val"), _clean_hex(link_color, "2563EB"))
            _insert_ordered(rPr, color, _RPR_ORDER)


def apply_docx_formatting(
    docx_path: str,
    profile: Optional[Dict[str, Any]] = None,
    document_title: Optional[str] = None,
):
    """Apply complete publication-grade formatting to a DOCX document.

    Args:
        docx_path: Path to the DOCX file
        profile: Profile dictionary. If None, uses DEFAULT_PROFILE
        document_title: Optional fallback title for running header
    """
    from docx import Document

    merged_profile = merge_with_defaults(profile) if profile else merge_with_defaults(DEFAULT_PROFILE)

    doc = Document(docx_path)

    # 1. Page dimensions & margins
    apply_page_margins(doc, merged_profile)

    # 2. Cleanup & horizontal rule styling
    remove_leading_metadata(doc)
    blocks_cfg = merged_profile.get("blocks", {})
    hr_style = blocks_cfg.get("horizontal_rule_style", "subtle")
    try:
        process_horizontal_rules(doc, style=hr_style, color="CBD5E1")
    except FileNotFoundError:
        pass
    remove_shape_lines(doc)
    collapse_empty_paragraphs(doc)

    # 3. Extract running title before modifying styles
    running_title = _extract_document_title(doc, document_title)

    # 4. Base styles & typography (body styles + inline code + hyperlinks)
    apply_base_styles(doc, merged_profile)

    # 5. Semantic block formatting (each role styled cleanly without clobbering others)
    apply_headings(doc, merged_profile)
    apply_body_paragraphs(doc, merged_profile)
    format_lists(doc, merged_profile)
    format_blockquotes(doc, merged_profile)
    format_code_blocks(doc, merged_profile)
    format_special_paragraphs(doc, merged_profile)
    apply_inline_code_and_links(doc, merged_profile)

    # 6. Tables & vertical breathing room around tables
    format_tables(doc, merged_profile)
    polish_document_rhythm(doc, merged_profile)

    # 7. Headers & footers (page numbers + optional running header)
    try:
        apply_headers_and_footers(doc, merged_profile, running_title)
    except FileNotFoundError:
        pass

    # Strip internal HR helper attribute before saving
    for p in doc.paragraphs:
        if "data-pdf3md-hr" in p._element.attrib:
            del p._element.attrib["data-pdf3md-hr"]

    doc.save(docx_path)


def apply_page_margins(doc, profile: Dict[str, Any]):
    """Apply page size and margins to all document sections."""
    page_settings = profile.get("page", {})

    for section in doc.sections:
        section.page_width = Inches(
            _coerce_float(page_settings.get("width", 8.27), 8.27, minimum=1)
        )
        section.page_height = Inches(
            _coerce_float(page_settings.get("height", 11.69), 11.69, minimum=1)
        )
        section.top_margin = Inches(
            _coerce_float(page_settings.get("top_margin", 0.79), 0.79, minimum=0)
        )
        section.bottom_margin = Inches(
            _coerce_float(page_settings.get("bottom_margin", 0.79), 0.79, minimum=0)
        )
        section.left_margin = Inches(
            _coerce_float(page_settings.get("left_margin", 0.98), 0.98, minimum=0)
        )
        section.right_margin = Inches(
            _coerce_float(page_settings.get("right_margin", 0.87), 0.87, minimum=0)
        )
        section.header_distance = Inches(
            _coerce_float(page_settings.get("header_distance", 0.39), 0.39, minimum=0)
        )
        section.footer_distance = Inches(
            _coerce_float(page_settings.get("footer_distance", 0.47), 0.47, minimum=0)
        )


def apply_base_styles(doc, profile: Dict[str, Any]):
    """Update built-in Word styles so Pandoc's Body Text / First Paragraph / Compact inherit cleanly."""
    fonts_config = profile.get("fonts", {})
    body_font = fonts_config.get("body", {})
    font_name = body_font.get("name", "Calibri")
    font_size = _coerce_float(body_font.get("size", 10.5), 10.5, minimum=6)
    body_color = _clean_hex(body_font.get("color", "1F2937"), "1F2937")

    paragraph_cfg = profile.get("paragraph", {})
    line_spacing = _coerce_float(paragraph_cfg.get("line_spacing", 1.22), 1.22, minimum=0.8)
    widow_control = bool(paragraph_cfg.get("widow_control", True))

    for style_name in ("Normal", "Body Text", "First Paragraph", "Compact", "List Paragraph", "Footnote Text"):
        if style_name not in doc.styles:
            continue
        style = doc.styles[style_name]
        if not getattr(style, "font", None):
            continue
        style.font.name = font_name
        style.font.size = Pt(font_size if style_name != "Footnote Text" else max(8.5, font_size - 1.5))
        style.font.color.rgb = _hex_to_rgb(body_color)
        rPr = style.element.get_or_add_rPr()
        _set_rfonts(rPr, font_name)
        if getattr(style, "paragraph_format", None):
            style.paragraph_format.line_spacing = line_spacing
            style.paragraph_format.widow_control = widow_control

    # Configure Verbatim Char & Source Code base styles if present
    code_font = fonts_config.get("code", {})
    code_name = code_font.get("name", "Consolas")
    code_size = _coerce_float(code_font.get("size", 9), 9, minimum=6)
    if "Source Code" in doc.styles:
        sc = doc.styles["Source Code"]
        sc.font.name = code_name
        sc.font.size = Pt(code_size)
        _set_rfonts(sc.element.get_or_add_rPr(), code_name)
    if "Verbatim Char" in doc.styles:
        vc = doc.styles["Verbatim Char"]
        vc.font.name = code_name
        vc.font.size = Pt(max(8.5, font_size - 1.0))
        _set_rfonts(vc.element.get_or_add_rPr(), code_name)


# Backward-compatible alias
def apply_body_font(doc, profile: Dict[str, Any]):
    """Apply body font settings (backward-compatible wrapper)."""
    apply_base_styles(doc, profile)


def apply_headings(doc, profile: Dict[str, Any]):
    """Style headings H1-H6 with visual hierarchy, color, borders, keep_with_next, and rhythm."""
    headings_cfg = profile.get("headings", {})
    fonts_cfg = profile.get("fonts", {})
    body_font_name = fonts_cfg.get("body", {}).get("name", "Calibri")
    bold = bool(headings_cfg.get("bold", True))
    keep_with_next = bool(headings_cfg.get("keep_with_next", True))
    primary_color = _clean_hex(headings_cfg.get("color", "1E3A5F"), "1E3A5F")
    h1_border = bool(headings_cfg.get("h1_border", True))
    h2_border = bool(headings_cfg.get("h2_border", True))
    divider_color = _clean_hex(profile.get("tables", {}).get("border_color", "CBD5E1"), "CBD5E1")

    level_specs = {
        "Heading 1": (
            _coerce_float(headings_cfg.get("h1_size", 18), 18, minimum=8),
            fonts_cfg.get("heading1", {}).get("name", body_font_name),
            _coerce_float(headings_cfg.get("space_before_h1", 18), 18, minimum=0),
            _coerce_float(headings_cfg.get("space_after_h1", 8), 8, minimum=0),
            primary_color,
        ),
        "Heading 2": (
            _coerce_float(headings_cfg.get("h2_size", 14), 14, minimum=8),
            fonts_cfg.get("heading2", {}).get("name", body_font_name),
            _coerce_float(headings_cfg.get("space_before_h2", 15), 15, minimum=0),
            _coerce_float(headings_cfg.get("space_after_h2", 5), 5, minimum=0),
            primary_color,
        ),
        "Heading 3": (
            _coerce_float(headings_cfg.get("h3_size", 12), 12, minimum=8),
            fonts_cfg.get("heading3", {}).get("name", body_font_name),
            _coerce_float(headings_cfg.get("space_before_h3", 12), 12, minimum=0),
            _coerce_float(headings_cfg.get("space_after_h3", 4), 4, minimum=0),
            primary_color,
        ),
        "Heading 4": (
            _coerce_float(headings_cfg.get("h4_size", 11), 11, minimum=8),
            fonts_cfg.get("heading4", {}).get("name", body_font_name),
            _coerce_float(headings_cfg.get("space_before_h4", 9), 9, minimum=0),
            _coerce_float(headings_cfg.get("space_after_h4", 3), 3, minimum=0),
            primary_color,
        ),
        "Heading 5": (
            _coerce_float(headings_cfg.get("h5_size", 10.5), 10.5, minimum=8),
            fonts_cfg.get("heading5", {}).get("name", body_font_name),
            _coerce_float(headings_cfg.get("space_before_h4", 9), 9, minimum=0),
            _coerce_float(headings_cfg.get("space_after_h4", 3), 3, minimum=0),
            primary_color,
        ),
        "Heading 6": (
            _coerce_float(headings_cfg.get("h6_size", 10), 10, minimum=8),
            fonts_cfg.get("heading6", {}).get("name", body_font_name),
            _coerce_float(headings_cfg.get("space_before_h4", 9), 9, minimum=0),
            _coerce_float(headings_cfg.get("space_after_h4", 3), 3, minimum=0),
            primary_color,
        ),
    }

    # Update Word Heading styles
    for style_name, (size_pt, font_name, sb, sa, color_hex) in level_specs.items():
        if style_name not in doc.styles:
            continue
        style = doc.styles[style_name]
        if style and style.font:
            style.font.size = Pt(size_pt)
            style.font.name = font_name
            style.font.bold = bold
            style.font.color.rgb = _hex_to_rgb(color_hex)
            _set_rfonts(style.element.get_or_add_rPr(), font_name)
        if style and style.paragraph_format:
            style.paragraph_format.space_before = Pt(sb)
            style.paragraph_format.space_after = Pt(sa)
            style.paragraph_format.keep_with_next = keep_with_next
            style.paragraph_format.keep_together = True
            style.paragraph_format.line_spacing = 1.15

    # Apply to actual heading paragraphs with contextual top-spacing awareness
    first_content_seen = False
    prev_was_heading = False

    for paragraph in doc.paragraphs:
        role = _classify_paragraph(paragraph)
        if role != "heading":
            if paragraph.text.strip() or has_image(paragraph) or has_math(paragraph):
                first_content_seen = True
                prev_was_heading = False
            continue

        style_name = paragraph.style.name
        size_pt, font_name, sb, sa, color_hex = level_specs[style_name]

        # Avoid pushing the very first title down from the top margin
        effective_sb = 0.0 if not first_content_seen else (sb * 0.55 if prev_was_heading else sb)

        pf = paragraph.paragraph_format
        pf.space_before = Pt(effective_sb)
        pf.space_after = Pt(sa)
        pf.line_spacing = 1.15
        pf.first_line_indent = Pt(0)
        pf.left_indent = Pt(0)
        pf.right_indent = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.keep_with_next = keep_with_next
        pf.keep_together = True
        pf.widow_control = True

        # Optional crisp bottom accent borders for H1 and H2
        if style_name == "Heading 1" and h1_border:
            _set_paragraph_borders(
                paragraph,
                {"bottom": {"val": "single", "sz": "12", "space": "4", "color": color_hex}},
            )
        elif style_name == "Heading 2" and h2_border:
            _set_paragraph_borders(
                paragraph,
                {"bottom": {"val": "single", "sz": "4", "space": "3", "color": divider_color}},
            )

        for run in paragraph.runs:
            if _is_inline_code_run(run):
                code_name = fonts_cfg.get("code", {}).get("name", "Consolas")
                _set_run_font(run, code_name, size_pt=max(8.5, size_pt - 1.5), color_hex=color_hex, bold=bold)
            else:
                _set_run_font(run, font_name, size_pt=size_pt, color_hex=color_hex, bold=bold)

        _style_hyperlinks_in_paragraph(paragraph, font_name, size_pt, link_color=color_hex)
        first_content_seen = True
        prev_was_heading = True


# Backward-compatible alias
def apply_heading_sizes(doc, profile: Dict[str, Any]):
    """Apply heading styling (backward-compatible wrapper)."""
    apply_headings(doc, profile)


def apply_body_paragraphs(doc, profile: Dict[str, Any]):
    """Format body prose paragraphs with comfortable spacing, alignment, and optional first-line indent."""
    fonts_cfg = profile.get("fonts", {})
    body_font = fonts_cfg.get("body", {})
    font_name = body_font.get("name", "Calibri")
    font_size = _coerce_float(body_font.get("size", 10.5), 10.5, minimum=6)
    body_color = _clean_hex(body_font.get("color", "1F2937"), "1F2937")

    p_cfg = profile.get("paragraph", {})
    line_spacing = _coerce_float(p_cfg.get("line_spacing", 1.22), 1.22, minimum=0.8)
    space_before = _coerce_float(p_cfg.get("space_before", 0), 0, minimum=0)
    space_after = _coerce_float(p_cfg.get("space_after", 6), 6, minimum=0)
    first_line_indent = _coerce_float(p_cfg.get("first_line_indent", 0.0), 0.0, minimum=0)
    alignment = _ALIGNMENT_MAP.get(p_cfg.get("alignment", "left"), WD_ALIGN_PARAGRAPH.LEFT)
    widow_control = bool(p_cfg.get("widow_control", True))

    for paragraph in doc.paragraphs:
        if _classify_paragraph(paragraph) != "body":
            continue

        pf = paragraph.paragraph_format
        pf.line_spacing = line_spacing
        pf.space_before = Pt(space_before)
        pf.space_after = Pt(space_after)
        pf.alignment = alignment
        pf.widow_control = widow_control
        pf.first_line_indent = Inches(first_line_indent) if first_line_indent > 0 else Pt(0)

        for run in paragraph.runs:
            if _is_inline_code_run(run):
                continue
            _set_run_font(run, font_name, size_pt=font_size, color_hex=body_color)


# Backward-compatible alias
def apply_paragraph_formatting(doc, profile: Dict[str, Any]):
    """Apply body paragraph formatting (backward-compatible wrapper)."""
    apply_body_paragraphs(doc, profile)


def format_lists(doc, profile: Dict[str, Any]):
    """Format bulleted, numbered, and nested lists with crisp hanging indents and group spacing."""
    fonts_cfg = profile.get("fonts", {})
    body_font = fonts_cfg.get("body", {})
    font_name = body_font.get("name", "Calibri")
    font_size = _coerce_float(body_font.get("size", 10.5), 10.5, minimum=6)
    body_color = _clean_hex(body_font.get("color", "1F2937"), "1F2937")

    p_cfg = profile.get("paragraph", {})
    line_spacing = _coerce_float(p_cfg.get("line_spacing", 1.22), 1.22, minimum=0.8)
    widow_control = bool(p_cfg.get("widow_control", True))
    body_alignment = _ALIGNMENT_MAP.get(p_cfg.get("alignment", "left"), WD_ALIGN_PARAGRAPH.LEFT)

    l_cfg = profile.get("lists", {})
    base_left = _coerce_float(l_cfg.get("left_indent", 0.32), 0.32, minimum=0.1)
    level_step = _coerce_float(l_cfg.get("level_step", 0.26), 0.26, minimum=0.1)
    hanging = _coerce_float(l_cfg.get("hanging_indent", 0.18), 0.18, minimum=0.08)
    item_space_after = _coerce_float(l_cfg.get("item_space_after", 3), 3, minimum=0)
    list_space_after = _coerce_float(l_cfg.get("list_space_after", 7), 7, minimum=0)

    paragraphs = list(doc.paragraphs)
    roles = [_classify_paragraph(p) for p in paragraphs]

    for idx, paragraph in enumerate(paragraphs):
        if roles[idx] != "list":
            continue

        ilvl = _get_list_level(paragraph)
        left_in = base_left + ilvl * level_step
        is_first_in_group = idx == 0 or roles[idx - 1] != "list"
        is_last_in_group = idx == len(paragraphs) - 1 or roles[idx + 1] != "list"
        prev_is_heading = idx > 0 and roles[idx - 1] == "heading"

        pf = paragraph.paragraph_format
        pf.left_indent = Inches(left_in)
        pf.first_line_indent = Inches(-min(hanging, left_in))
        pf.right_indent = Pt(0)
        pf.line_spacing = line_spacing
        pf.space_before = Pt(2 if (is_first_in_group and not prev_is_heading) else 1)
        pf.space_after = Pt(list_space_after if is_last_in_group else item_space_after)
        pf.widow_control = widow_control
        # Justifying very short list items stretches spaces awkwardly; justify only longer items if requested
        pf.alignment = (
            body_alignment
            if (body_alignment == WD_ALIGN_PARAGRAPH.JUSTIFY and len(paragraph.text.strip()) > 90)
            else WD_ALIGN_PARAGRAPH.LEFT
        )

        # Ensure clean tab stop aligned with text start so marker -> text gap is uniform
        pf.tab_stops.clear_all()
        pf.tab_stops.add_tab_stop(Inches(left_in), WD_TAB_ALIGNMENT.LEFT)

        for run in paragraph.runs:
            if _is_inline_code_run(run):
                continue
            _set_run_font(run, font_name, size_pt=font_size, color_hex=body_color)


def format_blockquotes(doc, profile: Dict[str, Any]):
    """Style Markdown blockquotes as clean engineering callout cards with left accent bar."""
    fonts_cfg = profile.get("fonts", {})
    body_font = fonts_cfg.get("body", {})
    font_name = body_font.get("name", "Calibri")
    font_size = _coerce_float(body_font.get("size", 10.5), 10.5, minimum=6)

    blocks_cfg = profile.get("blocks", {})
    quote_bg = _clean_hex(blocks_cfg.get("quote_bg", "F8FAFC"), "F8FAFC")
    quote_border = _clean_hex(blocks_cfg.get("quote_border_color", "2563EB"), "2563EB")
    quote_text = _clean_hex(blocks_cfg.get("quote_text_color", "334155"), "334155")

    paragraphs = list(doc.paragraphs)
    roles = [_classify_paragraph(p) for p in paragraphs]

    for idx, paragraph in enumerate(paragraphs):
        if roles[idx] != "quote":
            continue

        is_first = idx == 0 or roles[idx - 1] != "quote"
        is_last = idx == len(paragraphs) - 1 or roles[idx + 1] != "quote"

        pf = paragraph.paragraph_format
        pf.left_indent = Inches(0.28)
        pf.right_indent = Inches(0.16)
        pf.first_line_indent = Pt(0)
        pf.line_spacing = 1.18
        pf.space_before = Pt(8 if is_first else 2)
        pf.space_after = Pt(8 if is_last else 4)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.widow_control = True
        pf.keep_together = True

        _set_paragraph_shading(paragraph, quote_bg)
        # Matching-color top/bottom/right borders create clean internal box padding in Word & LibreOffice
        _set_paragraph_borders(
            paragraph,
            {
                "left": {"val": "single", "sz": "20", "space": "10", "color": quote_border},
                "top": {"val": "single", "sz": "18", "space": "5", "color": quote_bg},
                "bottom": {"val": "single", "sz": "18", "space": "5", "color": quote_bg},
                "right": {"val": "single", "sz": "18", "space": "8", "color": quote_bg},
            },
        )

        for run in paragraph.runs:
            if _is_inline_code_run(run):
                continue
            _set_run_font(run, font_name, size_pt=font_size, color_hex=quote_text)


def format_code_blocks(doc, profile: Dict[str, Any]):
    """Style fenced code blocks with monospace typography, shaded card, and crisp left border."""
    fonts_cfg = profile.get("fonts", {})
    code_font = fonts_cfg.get("code", {})
    code_name = code_font.get("name", "Consolas")
    code_size = _coerce_float(code_font.get("size", 9), 9, minimum=6)

    blocks_cfg = profile.get("blocks", {})
    code_bg = _clean_hex(blocks_cfg.get("code_bg", "F4F6F9"), "F4F6F9")
    code_border = _clean_hex(blocks_cfg.get("code_border_color", "94A3B8"), "94A3B8")
    frame_border = "E2E8F0"
    default_code_text = _clean_hex(blocks_cfg.get("inline_code_color", "1E293B"), "1E293B")

    paragraphs = list(doc.paragraphs)
    roles = [_classify_paragraph(p) for p in paragraphs]

    for idx, paragraph in enumerate(paragraphs):
        if roles[idx] != "code":
            continue

        is_first = idx == 0 or roles[idx - 1] != "code"
        is_last = idx == len(paragraphs) - 1 or roles[idx + 1] != "code"
        line_count = len(paragraph._element.findall(".//" + qn("w:br"))) + 1

        pf = paragraph.paragraph_format
        pf.left_indent = Inches(0.18)
        pf.right_indent = Inches(0.10)
        pf.first_line_indent = Pt(0)
        pf.line_spacing = 1.14
        pf.space_before = Pt(6 if is_first else 0)
        pf.space_after = Pt(8 if is_last else 0)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.widow_control = True
        pf.keep_together = line_count <= 28

        _set_paragraph_shading(paragraph, code_bg)
        _set_paragraph_borders(
            paragraph,
            {
                "left": {"val": "single", "sz": "16", "space": "8", "color": code_border},
                "top": {"val": "single", "sz": "4", "space": "6", "color": frame_border},
                "bottom": {"val": "single", "sz": "4", "space": "6", "color": frame_border},
                "right": {"val": "single", "sz": "4", "space": "6", "color": frame_border},
            },
        )

        for run in paragraph.runs:
            # Preserve Pandoc syntax-highlighting token colors; only apply monospace font & size
            has_explicit_color = False
            rPr = run._element.find(qn("w:rPr"))
            if rPr is not None and rPr.find(qn("w:color")) is not None:
                has_explicit_color = True
            elif run.style and run.style.name.endswith("Tok") and run.style.name != "NormalTok":
                has_explicit_color = True

            _set_run_font(
                run,
                code_name,
                size_pt=code_size,
                color_hex=None if has_explicit_color else default_code_text,
            )


def format_special_paragraphs(doc, profile: Dict[str, Any]):
    """Center images & display equations cleanly and style figure/table captions."""
    fonts_cfg = profile.get("fonts", {})
    body_font = fonts_cfg.get("body", {})
    font_name = body_font.get("name", "Calibri")
    body_size = _coerce_float(body_font.get("size", 10.5), 10.5, minimum=6)
    caption_size = max(8.5, body_size - 1.0)
    muted_color = _clean_hex(profile.get("header_footer", {}).get("footer_color", "475569"), "475569")

    paragraphs = list(doc.paragraphs)
    roles = [_classify_paragraph(p) for p in paragraphs]

    for idx, paragraph in enumerate(paragraphs):
        role = roles[idx]
        if role == "image":
            pf = paragraph.paragraph_format
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.first_line_indent = Pt(0)
            pf.space_before = Pt(8)
            pf.space_after = Pt(4)
            pf.keep_with_next = idx + 1 < len(roles) and roles[idx + 1] == "caption"
        elif role == "math_display":
            pf = paragraph.paragraph_format
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.first_line_indent = Pt(0)
            pf.space_before = Pt(7)
            pf.space_after = Pt(7)
            pf.keep_together = True
        elif role == "caption":
            pf = paragraph.paragraph_format
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.first_line_indent = Pt(0)
            pf.space_before = Pt(3)
            pf.space_after = Pt(8)
            pf.line_spacing = 1.15
            for run in paragraph.runs:
                _set_run_font(run, font_name, size_pt=caption_size, color_hex=muted_color)
                run.italic = True


def apply_inline_code_and_links(doc, profile: Dict[str, Any]):
    """Style inline code runs and hyperlinks consistently across body and tables."""
    fonts_cfg = profile.get("fonts", {})
    body_font = fonts_cfg.get("body", {})
    body_name = body_font.get("name", "Calibri")
    body_size = _coerce_float(body_font.get("size", 10.5), 10.5, minimum=6)
    code_name = fonts_cfg.get("code", {}).get("name", "Consolas")
    inline_size = max(8.5, body_size - 1.0)

    blocks_cfg = profile.get("blocks", {})
    inline_bg = _clean_hex(blocks_cfg.get("inline_code_bg", "EEF2F6"), "EEF2F6")
    inline_color = _clean_hex(blocks_cfg.get("inline_code_color", "0F172A"), "0F172A")

    for paragraph in doc.paragraphs:
        role = _classify_paragraph(paragraph)
        if role in ("code", "heading", "hr"):
            continue
        for run in paragraph.runs:
            if _is_inline_code_run(run):
                _set_run_font(run, code_name, size_pt=inline_size, color_hex=inline_color)
                _set_run_shading(run, inline_bg)
        _style_hyperlinks_in_paragraph(paragraph, body_name, body_size)


def format_tables(doc, profile: Dict[str, Any]):
    """Format all tables with subtle borders, shaded repeating headers, zebra rows, and cell padding."""
    if not doc.tables:
        return

    tables_cfg = profile.get("tables", {})
    fonts_cfg = profile.get("fonts", {})
    blocks_cfg = profile.get("blocks", {})

    body_font_name = fonts_cfg.get("body", {}).get("name", "Calibri")
    body_color = _clean_hex(fonts_cfg.get("body", {}).get("color", "1F2937"), "1F2937")
    table_header_font = fonts_cfg.get("table_header", {})
    table_body_font = fonts_cfg.get("table_body", {})
    code_name = fonts_cfg.get("code", {}).get("name", "Consolas")

    header_font_name = table_header_font.get("name", body_font_name)
    body_table_font_name = table_body_font.get("name", body_font_name)
    header_font_size = _coerce_float(table_header_font.get("size", 9.5), 9.5, minimum=6)
    body_font_size = _coerce_float(table_body_font.get("size", 9.5), 9.5, minimum=6)

    header_bold = bool(tables_cfg.get("header_bold", True))
    header_center = bool(tables_cfg.get("header_center", True))
    header_bg = _clean_hex(tables_cfg.get("header_bg", "E8EEF5"), "E8EEF5")
    header_text_color = _clean_hex(tables_cfg.get("header_text_color", "1E3A5F"), "1E3A5F")
    header_border_color = _clean_hex(tables_cfg.get("header_border_color", "94A3B8"), "94A3B8")
    zebra_striping = bool(tables_cfg.get("zebra_striping", True))
    zebra_color = _clean_hex(tables_cfg.get("zebra_color", "F8FAFC"), "F8FAFC")
    pad_v_pt = _coerce_float(tables_cfg.get("cell_padding_v", 5), 5, minimum=0)
    pad_h_pt = _coerce_float(tables_cfg.get("cell_padding_h", 7), 7, minimum=0)
    repeat_header = bool(tables_cfg.get("repeat_header", True))
    prevent_row_split = bool(tables_cfg.get("prevent_row_split", True))
    auto_width = bool(tables_cfg.get("auto_width", True))
    min_col_width = Inches(_coerce_float(tables_cfg.get("min_col_width", 0.45), 0.45, minimum=0.15))
    max_col_width = Inches(_coerce_float(tables_cfg.get("max_col_width", 3.6), 3.6, minimum=0.5))

    inline_bg = _clean_hex(blocks_cfg.get("inline_code_bg", "EEF2F6"), "EEF2F6")
    inline_color = _clean_hex(blocks_cfg.get("inline_code_color", "0F172A"), "0F172A")

    section = doc.sections[0]
    available_width = int(section.page_width - section.left_margin - section.right_margin)
    available_dxa = max(1440, int(round(available_width / 635)))

    for table in doc.tables:
        if "Table" in doc.styles:
            table.style = "Table"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = not auto_width

        set_table_borders(table, tables_cfg)
        set_table_cell_margins(table, pad_v_pt, pad_h_pt)
        set_table_width(table, available_dxa, fixed=auto_width)

        header_row = table.rows[0] if table.rows else None

        for row_index, row in enumerate(table.rows):
            is_header = header_row is not None and row_index == 0
            trPr = row._tr.get_or_add_trPr()

            if is_header and repeat_header:
                if trPr.find(qn("w:tblHeader")) is None:
                    trPr.append(OxmlElement("w:tblHeader"))
            if prevent_row_split:
                if trPr.find(qn("w:cantSplit")) is None:
                    trPr.append(OxmlElement("w:cantSplit"))

            # Determine row vertical alignment: TOP for tall descriptive rows, CENTER for compact rows
            row_max_chars = max((len(get_cell_text(c)) for c in row.cells), default=0)
            row_v_align = WD_ALIGN_VERTICAL.CENTER if (is_header or row_max_chars <= 70) else WD_ALIGN_VERTICAL.TOP

            row_fill = None
            if is_header:
                row_fill = header_bg
            elif zebra_striping and row_index % 2 == 0:
                row_fill = zebra_color

            for cell in row.cells:
                set_cell_borders(
                    cell,
                    tables_cfg,
                    bottom_override=(header_border_color, "8") if is_header else None,
                )
                set_cell_margins(cell, pad_v_pt, pad_h_pt)
                if row_fill:
                    set_cell_shading(cell, row_fill)
                cell.vertical_alignment = row_v_align

                for paragraph in cell.paragraphs:
                    pf = paragraph.paragraph_format
                    pf.space_before = Pt(1.5)
                    pf.space_after = Pt(1.5)
                    pf.line_spacing = 1.12
                    pf.first_line_indent = Pt(0)
                    pf.left_indent = Pt(0)
                    pf.right_indent = Pt(0)
                    if is_header and header_center:
                        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    elif not is_header:
                        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT

                    for run in paragraph.runs:
                        if _is_inline_code_run(run):
                            _set_run_font(
                                run,
                                code_name,
                                size_pt=max(8.0, (header_font_size if is_header else body_font_size) - 0.5),
                                color_hex=header_text_color if is_header else inline_color,
                                bold=header_bold if is_header else None,
                            )
                            if not is_header:
                                _set_run_shading(run, inline_bg)
                        elif is_header:
                            _set_run_font(
                                run,
                                header_font_name,
                                size_pt=header_font_size,
                                color_hex=header_text_color,
                                bold=header_bold,
                            )
                        else:
                            _set_run_font(
                                run,
                                body_table_font_name,
                                size_pt=body_font_size,
                                color_hex=body_color,
                            )
                    _style_hyperlinks_in_paragraph(
                        paragraph,
                        header_font_name if is_header else body_table_font_name,
                        header_font_size if is_header else body_font_size,
                    )

        align_table_columns(table, header_center=header_center)
        if auto_width:
            adjust_table_column_widths(
                table,
                available_width,
                min_col_width,
                max_col_width,
                header_row,
                header_font_size=header_font_size,
                pad_h_pt=pad_h_pt,
            )


def polish_document_rhythm(doc, profile: Dict[str, Any]):
    """Ensure clean vertical breathing room around tables so nothing collides with table borders."""
    body = doc.element.body
    children = list(body)
    para_map = {p._element: p for p in doc.paragraphs}

    for i, child in enumerate(children):
        if child.tag != qn("w:tbl"):
            continue

        # Element immediately BEFORE table
        if i > 0 and children[i - 1] in para_map:
            prev_p = para_map[children[i - 1]]
            prev_role = _classify_paragraph(prev_p)
            current_after = prev_p.paragraph_format.space_after
            min_after = Pt(5) if prev_role in ("heading", "caption") else Pt(7)
            if current_after is None or current_after < min_after:
                prev_p.paragraph_format.space_after = min_after
            if prev_role in ("heading", "caption"):
                prev_p.paragraph_format.keep_with_next = True

        # Element immediately AFTER table
        if i + 1 < len(children):
            next_el = children[i + 1]
            if next_el in para_map:
                next_p = para_map[next_el]
                next_role = _classify_paragraph(next_p)
                current_before = next_p.paragraph_format.space_before
                min_before = Pt(14) if next_role == "heading" else Pt(8)
                if current_before is None or current_before < min_before:
                    next_p.paragraph_format.space_before = min_before
            elif next_el.tag == qn("w:tbl"):
                # Two directly adjacent tables: insert a tiny spacer paragraph between them
                spacer = OxmlElement("w:p")
                pPr = OxmlElement("w:pPr")
                spacing = OxmlElement("w:spacing")
                spacing.set(qn("w:before"), "0")
                spacing.set(qn("w:after"), "120")  # 6 pt
                pPr.append(spacing)
                spacer.append(pPr)
                body.insert(body.index(next_el), spacer)


def _append_field(paragraph, field_code: str, font_name: str, font_size: float, color_hex: str):
    """Append a Word field (PAGE / NUMPAGES) with consistent styling."""
    run = paragraph.add_run()
    _set_run_font(run, font_name, size_pt=font_size, color_hex=color_hex)

    fld_char_begin = OxmlElement("w:fldChar")
    fld_char_begin.set(qn("w:fldCharType"), "begin")

    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = f" {field_code} "

    fld_char_separate = OxmlElement("w:fldChar")
    fld_char_separate.set(qn("w:fldCharType"), "separate")

    fld_char_end = OxmlElement("w:fldChar")
    fld_char_end.set(qn("w:fldCharType"), "end")

    run._r.append(fld_char_begin)
    run._r.append(instr_text)
    run._r.append(fld_char_separate)
    run._r.append(fld_char_end)


def _populate_footer(footer, profile: Dict[str, Any]):
    """Populate a section footer (regular or first-page) with styled page numbers & subtle divider."""
    page_numbers_cfg = profile.get("page_numbers", {})
    if not page_numbers_cfg.get("enabled", True):
        return

    hf_cfg = profile.get("header_footer", {})
    body_font_name = profile.get("fonts", {}).get("body", {}).get("name", "Calibri")
    footer_size = _coerce_float(hf_cfg.get("footer_size", 8.5), 8.5, minimum=6)
    footer_color = _clean_hex(hf_cfg.get("footer_color", "64748B"), "64748B")
    footer_border = bool(hf_cfg.get("footer_border", True))
    divider_color = _clean_hex(profile.get("tables", {}).get("border_color", "E2E8F0"), "E2E8F0")

    position = page_numbers_cfg.get("position", "footer_right")
    number_format = page_numbers_cfg.get("format", "PAGE_SLASH_PAGES")
    custom_text = page_numbers_cfg.get("custom_text", "")

    if "right" in position:
        alignment = WD_ALIGN_PARAGRAPH.RIGHT
    elif "center" in position:
        alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        alignment = WD_ALIGN_PARAGRAPH.LEFT

    paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    paragraph.clear()
    paragraph.alignment = alignment
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.first_line_indent = Pt(0)

    if footer_border:
        _set_paragraph_borders(
            paragraph,
            {"top": {"val": "single", "sz": "4", "space": "4", "color": divider_color}},
        )

    def add_text(txt: str):
        r = paragraph.add_run(txt)
        _set_run_font(r, body_font_name, size_pt=footer_size, color_hex=footer_color)

    if number_format == "PAGE_SLASH_PAGES":
        _append_field(paragraph, "PAGE", body_font_name, footer_size, footer_color)
        add_text(" / ")
        _append_field(paragraph, "NUMPAGES", body_font_name, footer_size, footer_color)
    elif number_format == "PAGE_OF_PAGES":
        _append_field(paragraph, "PAGE", body_font_name, footer_size, footer_color)
        add_text(" of ")
        _append_field(paragraph, "NUMPAGES", body_font_name, footer_size, footer_color)
    elif number_format == "custom" and custom_text:
        parts = re.split(r"(\{PAGE\}|\{NUMPAGES\})", custom_text)
        for part in parts:
            if part == "{PAGE}":
                _append_field(paragraph, "PAGE", body_font_name, footer_size, footer_color)
            elif part == "{NUMPAGES}":
                _append_field(paragraph, "NUMPAGES", body_font_name, footer_size, footer_color)
            elif part:
                add_text(part)
    else:
        _append_field(paragraph, "PAGE", body_font_name, footer_size, footer_color)


def apply_headers_and_footers(doc, profile: Dict[str, Any], running_title: str = ""):
    """Apply styled footers (page numbers) and optional running header from page 2 onward."""
    hf_cfg = profile.get("header_footer", {})
    running_header = bool(hf_cfg.get("running_header", True)) and bool(running_title)
    body_font_name = profile.get("fonts", {}).get("body", {}).get("name", "Calibri")
    header_size = _coerce_float(hf_cfg.get("footer_size", 8.5), 8.5, minimum=6)
    header_color = _clean_hex(hf_cfg.get("footer_color", "64748B"), "64748B")
    divider_color = _clean_hex(profile.get("tables", {}).get("border_color", "E2E8F0"), "E2E8F0")

    for section in doc.sections:
        try:
            section.different_first_page_header_footer = running_header
            _populate_footer(section.footer, profile)

            if running_header:
                # Keep page 1 header clean (title is already at top of page 1), but show page number on page 1 footer
                first_hdr = section.first_page_header
                if first_hdr.paragraphs:
                    first_hdr.paragraphs[0].clear()
                _populate_footer(section.first_page_footer, profile)

                hdr = section.header
                p = hdr.paragraphs[0] if hdr.paragraphs else hdr.add_paragraph()
                p.clear()
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(4)
                p.paragraph_format.first_line_indent = Pt(0)
                _set_paragraph_borders(
                    p,
                    {"bottom": {"val": "single", "sz": "4", "space": "4", "color": divider_color}},
                )
                r = p.add_run(running_title)
                _set_run_font(r, body_font_name, size_pt=header_size, color_hex=header_color)
                r.italic = True
        except FileNotFoundError:
            continue


# Backward-compatible alias
def add_page_numbers(doc, profile: Dict[str, Any]):
    """Add page numbers to footer (backward-compatible wrapper)."""
    apply_headers_and_footers(doc, profile, running_title="")


def adjust_table_column_widths(
    table,
    available_width,
    min_col_width,
    max_col_width,
    header_row,
    header_font_size: float = 9.5,
    pad_h_pt: float = 7.0,
):
    """Distribute table column widths intelligently across full available page width."""
    if not table.columns:
        return

    num_cols = len(table.columns)
    available_width_emu = int(available_width)
    min_col_width_emu = int(min_col_width)
    max_col_width_emu = int(max_col_width)

    header_texts = (
        [get_cell_text(cell) for cell in header_row.cells]
        if header_row
        else [""] * num_cols
    )

    weighted_lengths = []
    per_col_min = []
    char_width_in = (header_font_size / 72.0) * 0.72
    pad_both_in = (pad_h_pt * 2.0) / 72.0

    for col_index in range(num_cols):
        column = table.columns[col_index]
        header = header_texts[col_index] if col_index < len(header_texts) else ""
        texts = [get_cell_text(cell) for cell in column.cells if get_cell_text(cell)]
        data_texts = texts[1:] if (header_row and len(texts) > 1) else texts

        max_len = max((len(t) for t in texts), default=1)
        longest_word = max(
            (len(w) for t in texts for w in re.split(r"\s+", t) if w),
            default=1,
        )
        # Ensure minimum column width fits the header's longest word cleanly without mid-word breaks
        header_longest_word = max(
            (len(w) for w in re.split(r"\s+", header) if w),
            default=1,
        )
        word_based_min_in = min(1.8, max(0.50, header_longest_word * char_width_in + pad_both_in + 0.14))
        col_min_emu = max(min_col_width_emu, int(Inches(word_based_min_in)))

        # Weight balances max content length (capped) and longest unbreakable token
        weight = float(min(max_len, 90)) + 0.35 * min(longest_word, 24)
        header_lower = header.lower()

        if any(key in header_lower for key in ("примеч", "назнач", "описан", "коммент", "description", "comment", "notes", "remark")):
            weight *= 1.5
        elif any(key in header_lower for key in ("параметр", "наименован", "parameter", "name", "устрой", "device")):
            weight *= 1.25
        elif any(key in header_lower for key in ("№", "id", "код", "code", "cmd", "op", "байт", "byte", "бит", "bit")):
            weight *= 0.65

        if data_texts:
            numeric_like = sum(1 for t in data_texts if is_numeric_like(t))
            if numeric_like / len(data_texts) >= 0.7:
                weight *= 0.72

        per_col_min.append(col_min_emu)
        weighted_lengths.append(max(weight, 1.0))

    total_weight = sum(weighted_lengths) or 1.0
    raw_widths = [available_width_emu * (w / total_weight) for w in weighted_lengths]

    clamped_widths = [
        max(per_col_min[i], min(max_col_width_emu, w))
        for i, w in enumerate(raw_widths)
    ]

    # Normalize exactly to available_width_emu so table fits page width cleanly
    total_width = sum(clamped_widths) or available_width_emu
    scale = available_width_emu / total_width
    final_widths = [int(w * scale) for w in clamped_widths]
    if final_widths:
        final_widths[-1] += available_width_emu - sum(final_widths)

    # Write explicit <w:tblGrid> and per-cell <w:tcW> so both Word & LibreOffice match exactly
    tbl = table._tbl
    old_grid = tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl.remove(old_grid)
    tbl_grid = OxmlElement("w:tblGrid")
    dxa_widths = []
    for width_emu in final_widths:
        dxa = max(360, int(round(width_emu / 635)))
        dxa_widths.append(dxa)
        grid_col = OxmlElement("w:gridCol")
        grid_col.set(qn("w:w"), str(dxa))
        tbl_grid.append(grid_col)

    tblPr = tbl.tblPr
    tblPr.addnext(tbl_grid)

    for col_index, width_emu in enumerate(final_widths):
        table.columns[col_index].width = Emu(width_emu)
        dxa_str = str(dxa_widths[col_index])
        for cell in table.columns[col_index].cells:
            cell.width = Emu(width_emu)
            tcPr = cell._tc.get_or_add_tcPr()
            tcW = OxmlElement("w:tcW")
            tcW.set(qn("w:w"), dxa_str)
            tcW.set(qn("w:type"), "dxa")
            _insert_ordered(tcPr, tcW, _TCPR_ORDER)


def align_table_columns(table, header_center: bool = True):
    """Center numeric and very short code columns while keeping text columns left-aligned."""
    if not table.columns:
        return

    for column in table.columns:
        cells = list(column.cells)
        data_cells = cells[1:] if len(cells) > 1 else cells
        texts = [get_cell_text(cell) for cell in data_cells if get_cell_text(cell)]
        if not texts:
            continue

        numeric_like = sum(1 for t in texts if is_numeric_like(t))
        avg_len = sum(len(t) for t in texts) / len(texts)
        should_center = (numeric_like / len(texts) >= 0.7) or avg_len <= 4

        if should_center:
            for cell in data_cells:
                for paragraph in cell.paragraphs:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER


def is_numeric_like(text: str) -> bool:
    """Check if cell text looks like a number, hex literal, unit value, or tolerance."""
    value = text.strip()
    if not value:
        return False
    value = value.replace(",", ".").replace("±", "").replace("−", "-")
    if re.fullmatch(r"[+-]?\d+(\.\d+)?(\s*(%|дБ|dB|кГц|МГц|ГГц|Гц|Hz|kHz|MHz|GHz|мВ|В|мА|А|мВт|Вт|мс|мкс|нс|пс|мм|см|м|°C|K|Ω|Ом))?", value):
        return True
    if re.fullmatch(r"0x[0-9a-fA-F]+", value):
        return True
    if re.fullmatch(r"[0-9a-fA-F]{2,}", value) and any(c.isdigit() for c in value):
        return True
    return False


def set_table_width(table, width_dxa: int, fixed: bool = True):
    """Set explicit table width and layout mode."""
    tblPr = table._tbl.tblPr
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(width_dxa))
    tblW.set(qn("w:type"), "dxa")
    _insert_ordered(tblPr, tblW, _TBLPR_ORDER)

    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed" if fixed else "autofit")
    _insert_ordered(tblPr, tblLayout, _TBLPR_ORDER)


def set_table_cell_margins(table, pad_v_pt: float, pad_h_pt: float):
    """Set default cell padding on the table (w:tblCellMar)."""
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    v_dxa = str(int(round(pad_v_pt * 20)))
    h_dxa = str(int(round(pad_h_pt * 20)))
    for side, val in (("top", v_dxa), ("left", h_dxa), ("bottom", v_dxa), ("right", h_dxa)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), val)
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    _insert_ordered(tblPr, mar, _TBLPR_ORDER)


def set_cell_margins(cell, pad_v_pt: float, pad_h_pt: float):
    """Set explicit cell padding (w:tcMar) so LibreOffice and Word both honor spacing."""
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    v_dxa = str(int(round(pad_v_pt * 20)))
    h_dxa = str(int(round(pad_h_pt * 20)))
    for side, val in (("top", v_dxa), ("left", h_dxa), ("bottom", v_dxa), ("right", h_dxa)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), val)
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    _insert_ordered(tcPr, mar, _TCPR_ORDER)


def set_cell_shading(cell, fill_hex: str):
    """Apply background shading to a table cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), _clean_hex(fill_hex, "E8EEF5"))
    _insert_ordered(tcPr, shd, _TCPR_ORDER)


def set_table_borders(table, tables_config: Dict[str, Any]):
    """Set refined borders for a table based on profile."""
    border_style = tables_config.get("border_style", "single")
    border_width = str(int(_coerce_float(tables_config.get("border_width", 4), 4, minimum=0)))
    border_color = _clean_hex(tables_config.get("border_color", "CBD5E1"), "CBD5E1")

    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), border_style if border_width != "0" else "none")
        element.set(qn("w:sz"), border_width)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), border_color)
        borders.append(element)
    _insert_ordered(tblPr, borders, _TBLPR_ORDER)


def set_cell_borders(cell, tables_config: Dict[str, Any], bottom_override: Optional[tuple] = None):
    """Set borders for an individual table cell, with optional emphasized bottom edge (e.g. header)."""
    border_style = tables_config.get("border_style", "single")
    border_width = str(int(_coerce_float(tables_config.get("border_width", 4), 4, minimum=0)))
    border_color = _clean_hex(tables_config.get("border_color", "CBD5E1"), "CBD5E1")

    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        element = OxmlElement(f"w:{edge}")
        if edge == "bottom" and bottom_override is not None:
            ovr_color, ovr_sz = bottom_override
            element.set(qn("w:val"), border_style if ovr_sz != "0" else "none")
            element.set(qn("w:sz"), str(ovr_sz))
            element.set(qn("w:color"), _clean_hex(ovr_color, border_color))
        else:
            element.set(qn("w:val"), border_style if border_width != "0" else "none")
            element.set(qn("w:sz"), border_width)
            element.set(qn("w:color"), border_color)
        element.set(qn("w:space"), "0")
        borders.append(element)
    _insert_ordered(tcPr, borders, _TCPR_ORDER)


def get_cell_text(cell) -> str:
    """Extract clean plain text from a table cell."""
    parts = []
    for paragraph in cell.paragraphs:
        if paragraph.text:
            parts.append(paragraph.text.strip())
    return " ".join(parts).strip()
