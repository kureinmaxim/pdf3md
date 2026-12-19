# Changelog

## 1.2.0 — 2026-12-19

### Added
- Engineering & research-review DOCX formatting engine (profile schema v2.0): semantic styling for headings (accent colors, optional H1/H2 bottom dividers, `keep_with_next`, contextual top spacing), body paragraphs (alignment, first-line indent, widow/orphan control, comfortable line & paragraph spacing), nested lists with uniform hanging indents and group spacing, blockquote callout cards, syntax-preserving code blocks, shaded inline code (`Verbatim Char`), centered figures/equations, styled captions, subtle horizontal dividers, running page headers (pages 2+), and compact `1 / N` page footers.
- Two curated built-in DOCX formatting presets seeded automatically alongside the upgraded `Default` profile:
  - **Research Review** — wide 38 mm right margin for annotations, 1.35× line spacing, 10 mm first-line indent, justified prose, running header.
  - **GOST Academic** — A4 with GOST margins (30/15/20/20 mm), Times New Roman 12 pt, 1.5× line spacing, 12.5 mm first-line indent, monochrome-friendly tables.
- Expanded Profile Editor UI with paper presets (A4 / US Letter), monospace code font, heading accents/borders/rhythm, paragraph alignment & first-line indent, list indentation/spacing, table header/zebra colors & cell padding, code/callout block styling, and running header/footer controls.
- Automated unit and integration tests for DOCX formatting and profile management (`tests/test_docx_formatting.py`).

### Changed
- Upgraded the `Default` DOCX profile to A4 with balanced engineering margins (20/20/25/22 mm), clear visual hierarchy, shaded repeating table headers, zebra row striping, cell padding, and non-splitting table rows. Existing v1.0 `default.json` profiles are automatically upgraded while custom v1.0 profiles remain backward-compatible.

### Fixed
- Body font formatting now applies to Pandoc's `First Paragraph`, `Body Text`, `Compact`, and `Block Text` styles without overwriting inline code or hyperlink styling.
- Paragraph spacing no longer overwrites headings, lists, blockquotes, or code blocks to `0 pt` / single spacing.
- Embedded images (`<a:blip>` / `<pic:pic>`) are no longer stripped by `remove_shape_lines`.
- Removed legacy hardcoded table header rewriting (`"4-7 ?байт"`) and improved column width estimation to prevent mid-word breaks in Cyrillic/bold headers.

## 1.1.2 — 2026-11-28

### Added
- Markdown → Word: the editor and the preview scroll together in both directions, anchored to Markdown blocks (headings, paragraphs, lists, tables, code, images), so the same place stays in view in long documents and while typing. The same sync works in the Split view of conversion results. A "Sync scroll" switch in the preview header turns it off; the choice is remembered.

## 1.1.1 — 2026-11-27

### Added
- macOS installer: the DMG opens as a drag-to-install window (PDF3MD.app, Applications alias, background with an arrow, volume icon).

### Fixed
- `macos/stop.sh` no longer kills an unrelated process from a stale pidfile: the PID must be alive and belong to the PDF3MD server; otherwise the pidfile is removed. Falls back to the PDF3MD process on port 6201.
- The macOS launcher writes and cleans up its pidfile and does not start a second copy when PDF3MD is already running.
- Same safety checks in `pdf3md/stop_server.sh` and the Windows start/stop scripts.

## 1.1.0 — 2026-11-27

### Added
- New interface: mode tabs (PDF → Markdown, Word → Markdown, Markdown → Word), large keyboard-accessible drop zone, file cards with progress and retry, result view with Preview / Markdown / Split, copy and `.md` download.
- Dark theme: follows the system setting, with a System / Light / Dark switch that is remembered.
- Markdown → Word editor with live preview, opening and dropping `.md` files, file name field.
- Toast notifications (with undo for history deletions) instead of browser alerts.
- New app icon for macOS (`.icns`, DMG volume icon), Windows (`.exe`, installer) and the web favicon; `scripts/build_icons.sh` regenerates all of them.

### Changed
- Frontend updated to React 19 and Vite 7; Node.js 20.19+ is required for development.
- Backend and frontend dependencies updated.
- All `eslint-plugin-react-hooks` 7 recommended rules enabled.
- Documentation moved to `doc/`.

### Fixed
- Generated DOCX files no longer start with a `PROFILE DEBUG` line or carry it in the page header.
