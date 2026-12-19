"""DOCX formatting profile schema, defaults, and built-in presets."""

import copy
import re
from typing import Dict, Any, Optional, List

PROFILE_SCHEMA_VERSION = "2.0"

_HEX_COLOR_RE = re.compile(r"^[0-9a-fA-F]{6}$")


def _is_hex_color(value: Any) -> bool:
    return isinstance(value, str) and bool(_HEX_COLOR_RE.match(value.lstrip("#")))


# Default profile: Engineering Report & Technical Review (A4, modern readable typography)
DEFAULT_PROFILE: Dict[str, Any] = {
    "name": "Default",
    "description": "Engineering report & review — A4, balanced margins, structured spacing, shaded tables, callouts & code blocks",
    "version": PROFILE_SCHEMA_VERSION,
    "page": {
        "width": 8.27,  # A4 (210 mm)
        "height": 11.69,  # A4 (297 mm)
        "top_margin": 0.79,  # 20 mm
        "bottom_margin": 0.79,  # 20 mm
        "left_margin": 0.98,  # 25 mm
        "right_margin": 0.87,  # 22 mm
        "header_distance": 0.39,  # 10 mm
        "footer_distance": 0.47,  # 12 mm
    },
    "fonts": {
        "body": {"name": "Calibri", "size": 10.5, "color": "1F2937"},
        "heading1": {"name": "Calibri", "size": 18, "bold": True},
        "heading2": {"name": "Calibri", "size": 14, "bold": True},
        "heading3": {"name": "Calibri", "size": 12, "bold": True},
        "heading4": {"name": "Calibri", "size": 11, "bold": True},
        "heading5": {"name": "Calibri", "size": 10.5, "bold": True},
        "heading6": {"name": "Calibri", "size": 10, "bold": True},
        "table_header": {"name": "Calibri", "size": 9.5, "bold": True},
        "table_body": {"name": "Calibri", "size": 9.5, "bold": False},
        "code": {"name": "Consolas", "size": 9},
    },
    "headings": {
        "h1_size": 18,
        "h2_size": 14,
        "h3_size": 12,
        "h4_size": 11,
        "h5_size": 10.5,
        "h6_size": 10,
        "bold": True,
        "color": "1E3A5F",
        "h1_border": True,
        "h2_border": True,
        "space_before_h1": 18,
        "space_after_h1": 8,
        "space_before_h2": 15,
        "space_after_h2": 5,
        "space_before_h3": 12,
        "space_after_h3": 4,
        "space_before_h4": 9,
        "space_after_h4": 3,
        "keep_with_next": True,
    },
    "paragraph": {
        "line_spacing": 1.22,
        "space_before": 0,
        "space_after": 6,
        "first_line_indent": 0.0,  # inches (0 mm for modern block layout)
        "alignment": "left",  # left, justify, center, right
        "widow_control": True,
    },
    "lists": {
        "left_indent": 0.32,  # inches (~8 mm) for level 0
        "level_step": 0.26,  # inches (~6.5 mm) per nested level
        "hanging_indent": 0.18,  # inches (~4.5 mm)
        "item_space_after": 3,  # pt between items
        "list_space_after": 7,  # pt after last item
    },
    "tables": {
        "border_style": "single",
        "border_width": 4,  # eighths of a point (4 = 0.5 pt)
        "border_color": "CBD5E1",
        "header_border_color": "94A3B8",
        "header_bg": "E8EEF5",
        "header_text_color": "1E3A5F",
        "zebra_striping": True,
        "zebra_color": "F8FAFC",
        "cell_padding_v": 5,  # pt
        "cell_padding_h": 7,  # pt
        "header_bold": True,
        "header_center": True,
        "repeat_header": True,
        "prevent_row_split": True,
        "auto_width": True,
        "min_col_width": 0.45,
        "max_col_width": 3.6,
    },
    "blocks": {
        "code_bg": "F4F6F9",
        "code_border_color": "94A3B8",
        "inline_code_bg": "EEF2F6",
        "inline_code_color": "0F172A",
        "quote_bg": "F8FAFC",
        "quote_border_color": "2563EB",
        "quote_text_color": "334155",
        "horizontal_rule_style": "subtle",  # subtle, remove
    },
    "header_footer": {
        "running_header": True,
        "footer_border": True,
        "footer_color": "64748B",
        "footer_size": 8.5,
    },
    "page_numbers": {
        "enabled": True,
        "position": "footer_right",  # footer_left, footer_center, footer_right
        "format": "PAGE_SLASH_PAGES",  # PAGE, PAGE_SLASH_PAGES, PAGE_OF_PAGES, custom
        "custom_text": "",
    },
}


def _build_preset(overrides: Dict[str, Any]) -> Dict[str, Any]:
    """Create a complete preset profile by overlaying overrides on DEFAULT_PROFILE."""
    return merge_with_defaults(overrides)


def get_builtin_presets() -> List[Dict[str, Any]]:
    """Return curated built-in preset profiles for research & engineering workflows."""
    research_review = _build_preset(
        {
            "name": "Research Review",
            "description": "Peer-review & annotation layout — wide 38 mm right margin for notes, 1.35x spacing, 10 mm paragraph indent, justified text",
            "page": {
                "left_margin": 0.87,  # 22 mm
                "right_margin": 1.50,  # 38 mm margin for review notes
                "top_margin": 0.79,  # 20 mm
                "bottom_margin": 0.79,  # 20 mm
            },
            "paragraph": {
                "line_spacing": 1.35,
                "space_before": 0,
                "space_after": 5,
                "first_line_indent": 0.39,  # 10 mm red-line indent
                "alignment": "justify",
                "widow_control": True,
            },
            "headings": {
                "h1_size": 17,
                "h2_size": 13.5,
                "h3_size": 11.5,
                "h4_size": 10.5,
                "color": "1E3A5F",
                "h1_border": True,
                "h2_border": True,
            },
            "tables": {
                "header_bg": "E8EEF5",
                "header_text_color": "1E3A5F",
                "zebra_striping": True,
                "max_col_width": 3.0,
            },
            "header_footer": {
                "running_header": True,
                "footer_border": True,
            },
            "page_numbers": {
                "enabled": True,
                "position": "footer_right",
                "format": "PAGE_SLASH_PAGES",
            },
        }
    )

    gost_academic = _build_preset(
        {
            "name": "GOST Academic",
            "description": "Classic academic / Russian technical standard — A4, Times New Roman 12pt, 1.5x spacing, 12.5 mm first-line indent, GOST margins",
            "page": {
                "width": 8.27,
                "height": 11.69,
                "top_margin": 0.79,  # 20 mm
                "bottom_margin": 0.79,  # 20 mm
                "left_margin": 1.18,  # 30 mm
                "right_margin": 0.59,  # 15 mm
                "header_distance": 0.39,
                "footer_distance": 0.39,
            },
            "fonts": {
                "body": {"name": "Times New Roman", "size": 12, "color": "000000"},
                "heading1": {"name": "Times New Roman", "size": 15, "bold": True},
                "heading2": {"name": "Times New Roman", "size": 14, "bold": True},
                "heading3": {"name": "Times New Roman", "size": 13, "bold": True},
                "heading4": {"name": "Times New Roman", "size": 12, "bold": True},
                "heading5": {"name": "Times New Roman", "size": 12, "bold": True},
                "heading6": {"name": "Times New Roman", "size": 12, "bold": True},
                "table_header": {"name": "Times New Roman", "size": 10.5, "bold": True},
                "table_body": {"name": "Times New Roman", "size": 10.5, "bold": False},
                "code": {"name": "Courier New", "size": 10},
            },
            "headings": {
                "h1_size": 15,
                "h2_size": 14,
                "h3_size": 13,
                "h4_size": 12,
                "h5_size": 12,
                "h6_size": 12,
                "bold": True,
                "color": "111827",
                "h1_border": False,
                "h2_border": False,
                "space_before_h1": 16,
                "space_after_h1": 8,
                "space_before_h2": 14,
                "space_after_h2": 6,
                "space_before_h3": 10,
                "space_after_h3": 4,
                "space_before_h4": 8,
                "space_after_h4": 3,
            },
            "paragraph": {
                "line_spacing": 1.5,
                "space_before": 0,
                "space_after": 3,
                "first_line_indent": 0.49,  # 12.5 mm GOST standard
                "alignment": "justify",
                "widow_control": True,
            },
            "lists": {
                "left_indent": 0.49,  # aligns with 12.5 mm paragraph indent
                "level_step": 0.25,
                "hanging_indent": 0.20,
                "item_space_after": 2,
                "list_space_after": 6,
            },
            "tables": {
                "border_style": "single",
                "border_width": 4,
                "border_color": "334155",
                "header_border_color": "0F172A",
                "header_bg": "F1F5F9",
                "header_text_color": "000000",
                "zebra_striping": False,
                "cell_padding_v": 4,
                "cell_padding_h": 6,
            },
            "blocks": {
                "code_bg": "F8FAFC",
                "code_border_color": "64748B",
                "inline_code_bg": "F1F5F9",
                "inline_code_color": "000000",
                "quote_bg": "F8FAFC",
                "quote_border_color": "475569",
                "quote_text_color": "1F2937",
                "horizontal_rule_style": "subtle",
            },
            "header_footer": {
                "running_header": False,
                "footer_border": False,
                "footer_color": "334155",
                "footer_size": 10,
            },
            "page_numbers": {
                "enabled": True,
                "position": "footer_center",
                "format": "PAGE",
            },
        }
    )

    return [research_review, gost_academic]


def validate_profile(
    profile_data: Dict[str, Any], strict: bool = True
) -> tuple[bool, Optional[str]]:
    """Validate a profile dictionary against required schema.

    Args:
        profile_data: Profile dictionary to validate
        strict: If True, require all core fields to be present

    Returns:
        Tuple of (is_valid, error_message)
    """
    required_fields = ["name", "version", "page", "fonts", "headings", "tables"]

    for field in required_fields:
        if field not in profile_data:
            if strict:
                return False, f"Missing required field: {field}"
            continue

    if not isinstance(profile_data.get("name"), str) or not profile_data["name"].strip():
        return False, "Profile name must be a non-empty string"

    def _is_number(value: Any) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    # Validate page settings
    page = profile_data.get("page", {})
    required_page_fields = [
        "width",
        "height",
        "top_margin",
        "bottom_margin",
        "left_margin",
        "right_margin",
    ]
    for field in required_page_fields:
        if field not in page:
            if strict:
                return False, f"Missing required page field: {field}"
            continue
        if not _is_number(page[field]) or page[field] < 0:
            return False, f"Invalid page.{field}: must be a non-negative number"

    # Validate fonts
    fonts = profile_data.get("fonts", {})
    required_fonts = [
        "body",
        "heading1",
        "heading2",
        "heading3",
        "heading4",
        "heading5",
        "heading6",
        "table_header",
        "table_body",
    ]
    for font_key in required_fonts:
        if font_key not in fonts:
            if strict:
                return False, f"Missing required font: {font_key}"
            continue
        font = fonts[font_key]
        if not isinstance(font, dict) or "name" not in font or "size" not in font:
            return False, f"Font '{font_key}' missing 'name' or 'size'"
        if not _is_number(font["size"]) or font["size"] <= 0:
            return False, f"Font '{font_key}' size must be positive"
        if "color" in font and not _is_hex_color(font["color"]):
            return False, f"Font '{font_key}' color must be a 6-digit hex code"

    if "code" in fonts:
        code_font = fonts["code"]
        if not isinstance(code_font, dict) or "name" not in code_font or "size" not in code_font:
            return False, "Font 'code' missing 'name' or 'size'"
        if not _is_number(code_font["size"]) or code_font["size"] <= 0:
            return False, "Font 'code' size must be positive"

    # Validate headings
    headings = profile_data.get("headings", {})
    required_heading_fields = [
        "h1_size",
        "h2_size",
        "h3_size",
        "h4_size",
        "h5_size",
        "h6_size",
    ]
    for field in required_heading_fields:
        if field not in headings:
            if strict:
                return False, f"Missing required heading field: {field}"
            continue
        if not _is_number(headings[field]) or headings[field] <= 0:
            return False, f"Invalid headings.{field}: must be positive"

    if "color" in headings and not _is_hex_color(headings["color"]):
        return False, "headings.color must be a 6-digit hex code"
    for bfield in ("h1_border", "h2_border", "keep_with_next", "bold"):
        if bfield in headings and not isinstance(headings[bfield], bool):
            return False, f"headings.{bfield} must be boolean"
    for sfield in (
        "space_before_h1",
        "space_after_h1",
        "space_before_h2",
        "space_after_h2",
        "space_before_h3",
        "space_after_h3",
        "space_before_h4",
        "space_after_h4",
    ):
        if sfield in headings and (not _is_number(headings[sfield]) or headings[sfield] < 0):
            return False, f"headings.{sfield} must be non-negative"

    # Validate tables
    tables = profile_data.get("tables", {})
    if "border_width" in tables:
        if not _is_number(tables["border_width"]) or tables["border_width"] < 0:
            return False, "tables.border_width must be non-negative"
    for cfield in ("border_color", "header_border_color", "header_bg", "header_text_color", "zebra_color"):
        if cfield in tables and not _is_hex_color(tables[cfield]):
            return False, f"tables.{cfield} must be a 6-digit hex code"
    for bfield in ("auto_width", "header_bold", "header_center", "zebra_striping", "repeat_header", "prevent_row_split"):
        if bfield in tables and not isinstance(tables[bfield], bool):
            return False, f"tables.{bfield} must be boolean"
    for nfield in ("min_col_width", "max_col_width"):
        if nfield in tables and (not _is_number(tables[nfield]) or tables[nfield] <= 0):
            return False, f"tables.{nfield} must be positive"
    for pfield in ("cell_padding_v", "cell_padding_h"):
        if pfield in tables and (not _is_number(tables[pfield]) or tables[pfield] < 0):
            return False, f"tables.{pfield} must be non-negative"

    # Validate paragraph settings
    paragraph = profile_data.get("paragraph", {})
    if "line_spacing" in paragraph:
        if not _is_number(paragraph["line_spacing"]) or paragraph["line_spacing"] <= 0:
            return False, "paragraph.line_spacing must be positive"
    for field in ("space_before", "space_after", "first_line_indent"):
        if field in paragraph:
            if not _is_number(paragraph[field]) or paragraph[field] < 0:
                return False, f"paragraph.{field} must be non-negative"
    if "alignment" in paragraph and paragraph["alignment"] not in ("left", "justify", "center", "right"):
        return False, "paragraph.alignment must be one of left, justify, center, right"
    if "widow_control" in paragraph and not isinstance(paragraph["widow_control"], bool):
        return False, "paragraph.widow_control must be boolean"

    # Validate lists
    lists_cfg = profile_data.get("lists", {})
    for field in ("left_indent", "level_step", "hanging_indent", "item_space_after", "list_space_after"):
        if field in lists_cfg and (not _is_number(lists_cfg[field]) or lists_cfg[field] < 0):
            return False, f"lists.{field} must be non-negative"

    # Validate blocks
    blocks = profile_data.get("blocks", {})
    for cfield in (
        "code_bg",
        "code_border_color",
        "inline_code_bg",
        "inline_code_color",
        "quote_bg",
        "quote_border_color",
        "quote_text_color",
    ):
        if cfield in blocks and not _is_hex_color(blocks[cfield]):
            return False, f"blocks.{cfield} must be a 6-digit hex code"
    if "horizontal_rule_style" in blocks and blocks["horizontal_rule_style"] not in ("subtle", "remove"):
        return False, "blocks.horizontal_rule_style must be 'subtle' or 'remove'"

    # Validate header_footer
    hf = profile_data.get("header_footer", {})
    for bfield in ("running_header", "footer_border"):
        if bfield in hf and not isinstance(hf[bfield], bool):
            return False, f"header_footer.{bfield} must be boolean"
    if "footer_color" in hf and not _is_hex_color(hf["footer_color"]):
        return False, "header_footer.footer_color must be a 6-digit hex code"
    if "footer_size" in hf and (not _is_number(hf["footer_size"]) or hf["footer_size"] <= 0):
        return False, "header_footer.footer_size must be positive"

    # Validate page numbers
    page_numbers = profile_data.get("page_numbers", {})
    if "enabled" in page_numbers and not isinstance(page_numbers["enabled"], bool):
        return False, "page_numbers.enabled must be boolean"
    if "position" in page_numbers:
        if page_numbers["position"] not in ("footer_left", "footer_center", "footer_right"):
            return False, "page_numbers.position is invalid"
    if "format" in page_numbers:
        if page_numbers["format"] not in ("PAGE", "PAGE_SLASH_PAGES", "PAGE_OF_PAGES", "custom"):
            return False, "page_numbers.format is invalid"
    if "custom_text" in page_numbers and not isinstance(page_numbers["custom_text"], str):
        return False, "page_numbers.custom_text must be string"

    return True, None


def merge_with_defaults(profile_data: Dict[str, Any]) -> Dict[str, Any]:
    """Merge a profile with default values for missing fields.

    Args:
        profile_data: Partial or complete profile dictionary

    Returns:
        Complete profile with defaults filled in
    """
    merged = copy.deepcopy(DEFAULT_PROFILE)

    def deep_merge(base: dict, overlay: dict) -> dict:
        for key, value in overlay.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                base[key] = deep_merge(base[key], value)
            else:
                base[key] = copy.deepcopy(value)
        return base

    return deep_merge(merged, profile_data)


def get_profile_template(name: str, description: str = "") -> Dict[str, Any]:
    """Get a profile template with the given name and description.

    Args:
        name: Profile name
        description: Profile description

    Returns:
        Profile dictionary based on default template
    """
    template = copy.deepcopy(DEFAULT_PROFILE)
    template["name"] = name
    template["description"] = description or f"Custom profile: {name}"
    return template
