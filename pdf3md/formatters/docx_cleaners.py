"""DOCX document cleanup utilities."""

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

_MATH_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_VML_NS = "urn:schemas-microsoft-com:vml"
_OFFICE_NS = "urn:schemas-microsoft-com:office:office"
_DRAWINGML_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"


def delete_paragraph(paragraph):
    """Delete a paragraph from the document."""
    p = paragraph._element
    parent = p.getparent()
    if parent is not None:
        parent.remove(p)
    paragraph._p = paragraph._element = None


def has_image(paragraph) -> bool:
    """Return True if the paragraph contains an embedded raster/vector image."""
    el = paragraph._element
    if el.findall(f".//{{{_DRAWINGML_NS}}}blip"):
        return True
    if el.findall(f".//{{{_PIC_NS}}}pic"):
        return True
    if el.findall(f".//{{{_VML_NS}}}imagedata"):
        return True
    return False


def has_math(paragraph) -> bool:
    """Return True if the paragraph contains OOXML math equations."""
    el = paragraph._element
    return bool(
        el.findall(f".//{{{_MATH_NS}}}oMath")
        or el.findall(f".//{{{_MATH_NS}}}oMathPara")
    )


def has_vml_horizontal_rule(paragraph) -> bool:
    """Check if a paragraph contains Pandoc's VML horizontal rule (<v:rect o:hr='t'/>)."""
    el = paragraph._element
    for rect in el.findall(f".//{{{_VML_NS}}}rect"):
        if rect.get(f"{{{_OFFICE_NS}}}hr") in ("t", "true", "1"):
            return True
    return False


def has_horizontal_rule(paragraph) -> bool:
    """Check if a paragraph is a horizontal rule (border-based or Pandoc VML-based)."""
    if has_vml_horizontal_rule(paragraph):
        return True
    if paragraph.text.strip():
        return False
    p_pr = paragraph._element.find(qn("w:pPr"))
    if p_pr is None:
        return False
    p_borders = p_pr.find(qn("w:pBdr"))
    if p_borders is None:
        return False
    for edge in ("top", "bottom", "left", "right"):
        element = p_borders.find(qn(f"w:{edge}"))
        if element is not None and element.get(qn("w:val")) not in (None, "none", "nil"):
            return True
    return False


def is_horizontal_rule_element(p_element) -> bool:
    """Check whether a raw w:p XML element is a styled or VML horizontal rule."""
    # Check VML HR
    for rect in p_element.findall(f".//{{{_VML_NS}}}rect"):
        if rect.get(f"{{{_OFFICE_NS}}}hr") in ("t", "true", "1"):
            return True
    # Check marker attribute set by process_horizontal_rules
    if p_element.get("data-pdf3md-hr") == "1":
        return True
    return False


def remove_leading_metadata(doc):
    """Remove leading Obsidian/frontmatter metadata artifacts before document content."""
    paragraphs = list(doc.paragraphs)
    if not paragraphs:
        return

    to_delete = []
    for paragraph in paragraphs[:5]:
        text = paragraph.text.strip()
        if text.startswith("[[") and "#" in text:
            to_delete.append(paragraph)
            continue
        if text in {"---", "***", "___"}:
            to_delete.append(paragraph)
            continue
        # Only strip a horizontal rule if it appears BEFORE any real text
        if not to_delete and has_horizontal_rule(paragraph) and paragraph is paragraphs[0]:
            to_delete.append(paragraph)
            continue
        if text:
            break

    for paragraph in to_delete:
        delete_paragraph(paragraph)


def _clear_header_footer_rules(doc):
    """Clean up stray horizontal rules and default empty header text in sections."""
    for section in doc.sections:
        try:
            section.header.is_linked_to_previous = False
            section.footer.is_linked_to_previous = False
            for paragraph in list(section.header.paragraphs):
                if has_horizontal_rule(paragraph):
                    delete_paragraph(paragraph)
                else:
                    paragraph.clear()
            for paragraph in list(section.footer.paragraphs):
                if has_horizontal_rule(paragraph):
                    delete_paragraph(paragraph)
        except FileNotFoundError:
            continue


def remove_horizontal_rules(doc):
    """Remove all horizontal rules from document (legacy API kept for compatibility)."""
    for paragraph in list(doc.paragraphs):
        if has_horizontal_rule(paragraph):
            delete_paragraph(paragraph)
    _clear_header_footer_rules(doc)


def process_horizontal_rules(doc, style: str = "subtle", color: str = "CBD5E1"):
    """Either style Markdown horizontal rules as clean dividers or remove them.

    Args:
        doc: Document object
        style: 'subtle' to render as thin refined divider, 'remove' to delete
        color: 6-digit hex color for subtle divider
    """
    clean_color = color.lstrip("#") if isinstance(color, str) else "CBD5E1"

    for paragraph in list(doc.paragraphs):
        if not has_horizontal_rule(paragraph):
            continue

        if style == "remove":
            delete_paragraph(paragraph)
            continue

        # Convert VML / Pandoc HR into a crisp, subtle paragraph bottom border
        p_el = paragraph._element
        for child in list(p_el):
            if child.tag != qn("w:pPr"):
                p_el.remove(child)

        p_pr = p_el.find(qn("w:pPr"))
        if p_pr is None:
            p_pr = OxmlElement("w:pPr")
            p_el.insert(0, p_pr)

        existing_bdr = p_pr.find(qn("w:pBdr"))
        if existing_bdr is not None:
            p_pr.remove(existing_bdr)

        p_bdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")  # 0.75 pt subtle hairline
        bottom.set(qn("w:space"), "4")
        bottom.set(qn("w:color"), clean_color)
        p_bdr.append(bottom)
        p_pr.append(p_bdr)

        paragraph.paragraph_format.space_before = Pt(6)
        paragraph.paragraph_format.space_after = Pt(10)
        paragraph.paragraph_format.line_spacing = 1.0
        paragraph.paragraph_format.first_line_indent = Pt(0)
        paragraph.paragraph_format.left_indent = Pt(0)
        paragraph.paragraph_format.right_indent = Pt(0)
        run = paragraph.add_run("")
        run.font.size = Pt(2)
        p_el.set("data-pdf3md-hr", "1")

    _clear_header_footer_rules(doc)


def remove_shape_lines(doc):
    """Remove empty paragraphs containing stray non-image decorative shapes only.

    Preserves embedded images, math equations, and styled horizontal dividers.
    """
    for paragraph in list(doc.paragraphs):
        if paragraph.text.strip():
            continue
        if has_image(paragraph) or has_math(paragraph):
            continue
        if is_horizontal_rule_element(paragraph._element):
            continue

        has_drawing = paragraph._element.findall(
            ".//w:drawing", namespaces=paragraph._element.nsmap
        )
        has_pict = paragraph._element.findall(
            ".//w:pict", namespaces=paragraph._element.nsmap
        )
        if has_drawing or has_pict:
            delete_paragraph(paragraph)


def collapse_empty_paragraphs(doc):
    """Remove stray empty paragraphs that break vertical rhythm (excluding code/HR/images)."""
    for paragraph in list(doc.paragraphs):
        style_name = paragraph.style.name if paragraph.style else ""
        if style_name in ("Source Code", "Preformatted Text"):
            continue
        if paragraph.text.strip():
            continue
        if has_image(paragraph) or has_math(paragraph):
            continue
        if is_horizontal_rule_element(paragraph._element):
            continue
        # Keep paragraphs containing explicit page breaks
        if paragraph._element.findall(".//" + qn("w:br")):
            brs = paragraph._element.findall(".//" + qn("w:br"))
            if any(br.get(qn("w:type")) == "page" for br in brs):
                continue
        delete_paragraph(paragraph)
