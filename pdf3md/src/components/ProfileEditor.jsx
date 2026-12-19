// ProfileEditor component - form for editing DOCX formatting profile settings
import { useState } from 'react';
import { Icon } from './Icons';
import { toast } from './Toaster';
import './ProfileEditor.css';

const TEXT_FONTS = [
    'Calibri',
    'PT Sans',
    'PT Serif',
    'Times New Roman',
    'Arial',
    'Georgia',
    'Cambria',
    'Segoe UI',
    'Helvetica',
    'Verdana',
];

const CODE_FONTS = [
    'Consolas',
    'Courier New',
    'Menlo',
    'PT Mono',
    'DejaVu Sans Mono',
    'JetBrains Mono',
];

const toColorInput = (hex, fallback) => {
    const raw = (hex || fallback || '000000').replace(/^#/, '');
    return `#${/^[0-9a-fA-F]{6}$/.test(raw) ? raw : fallback}`;
};

function ProfileEditor({ profile, onSave, onCancel }) {
    const [formData, setFormData] = useState(profile);
    const [activeTab, setActiveTab] = useState('page');
    const [saving, setSaving] = useState(false);
    const CM_PER_INCH = 2.54;
    const MM_PER_INCH = 25.4;

    const roundTo = (value, decimals = 2) => {
        const factor = 10 ** decimals;
        return Math.round(value * factor) / factor;
    };

    const inchesToCm = (inches) => roundTo(inches * CM_PER_INCH, 2);
    const cmToInches = (cm) => roundTo(cm / CM_PER_INCH, 4);
    const inchesToMm = (inches) => roundTo(inches * MM_PER_INCH, 1);
    const mmToInches = (mm) => roundTo(mm / MM_PER_INCH, 4);

    const toNumber = (value, fallback) => {
        const parsed = parseFloat(value);
        return Number.isFinite(parsed) ? parsed : fallback;
    };

    const handleChange = (section, field, value) => {
        setFormData(prev => ({
            ...prev,
            [section]: {
                ...(prev[section] || {}),
                [field]: value,
            },
        }));
    };

    const handleTopLevelChange = (field, value) => {
        setFormData(prev => ({
            ...prev,
            [field]: value,
        }));
    };

    const handleFontChange = (fontType, field, value) => {
        setFormData(prev => ({
            ...prev,
            fonts: {
                ...(prev.fonts || {}),
                [fontType]: {
                    ...(prev.fonts?.[fontType] || {}),
                    [field]: value,
                },
            },
        }));
    };

    const applyPagePreset = (preset) => {
        if (preset === 'a4') {
            setFormData(prev => ({
                ...prev,
                page: { ...(prev.page || {}), width: 8.27, height: 11.69 },
            }));
        } else if (preset === 'letter') {
            setFormData(prev => ({
                ...prev,
                page: { ...(prev.page || {}), width: 8.5, height: 11.0 },
            }));
        }
    };

    const handleSave = async () => {
        if (!formData.name?.trim()) {
            toast('Profile name is required', 'error');
            return;
        }
        setSaving(true);
        try {
            await onSave(formData);
        } finally {
            setSaving(false);
        }
    };

    const tabs = [
        { id: 'page', label: 'Page' },
        { id: 'fonts', label: 'Fonts' },
        { id: 'headings', label: 'Headings' },
        { id: 'paragraph', label: 'Paragraph & Lists' },
        { id: 'tables', label: 'Tables' },
        { id: 'blocks', label: 'Blocks' },
        { id: 'pageNumbers', label: 'Header & Footer' },
    ];

    const renderFontOptions = (current, list = TEXT_FONTS) => {
        const options = current && !list.includes(current) ? [current, ...list] : list;
        return options.map(font => (
            <option key={font} value={font}>{font}</option>
        ));
    };

    return (
        <div className="modal-overlay">
            <div
                className="modal profile-editor-modal"
                role="dialog"
                aria-modal="true"
                aria-labelledby="pe-title"
                onKeyDown={(e) => { if (e.key === 'Escape' && !saving) onCancel(); }}
            >
                <div className="modal-header pe-header">
                    <h2 id="pe-title">{profile.name === 'New Profile' ? 'New profile' : `Edit profile: ${profile.name}`}</h2>
                    <button type="button" className="icon-btn sm" onClick={onCancel} aria-label="Close"><Icon name="x" /></button>
                </div>

                <div className="pe-info">
                    <div className="pe-field">
                        <label>Profile Name</label>
                        <input
                            type="text"
                            value={formData.name || ''}
                            onChange={(e) => handleTopLevelChange('name', e.target.value)}
                            placeholder="Enter profile name"
                        />
                    </div>
                    <div className="pe-field">
                        <label>Description</label>
                        <input
                            type="text"
                            value={formData.description || ''}
                            onChange={(e) => handleTopLevelChange('description', e.target.value)}
                            placeholder="Brief description"
                        />
                    </div>
                </div>

                <div className="pe-tabs" role="tablist" aria-label="Profile sections">
                    {tabs.map(tab => (
                        <button
                            key={tab.id}
                            type="button"
                            role="tab"
                            aria-selected={activeTab === tab.id}
                            className={`pe-tab ${activeTab === tab.id ? 'active' : ''}`}
                            onClick={() => setActiveTab(tab.id)}
                        >
                            {tab.label}
                        </button>
                    ))}
                </div>

                <div className="pe-content">
                    {activeTab === 'page' && (
                        <div className="pe-section">
                            <h3>Page Dimensions</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Paper Preset</label>
                                    <select
                                        value={
                                            Math.abs((formData.page?.width ?? 8.27) - 8.27) < 0.05 &&
                                            Math.abs((formData.page?.height ?? 11.69) - 11.69) < 0.05
                                                ? 'a4'
                                                : Math.abs((formData.page?.width ?? 8.27) - 8.5) < 0.05 &&
                                                  Math.abs((formData.page?.height ?? 11.69) - 11.0) < 0.05
                                                    ? 'letter'
                                                    : 'custom'
                                        }
                                        onChange={(e) => applyPagePreset(e.target.value)}
                                    >
                                        <option value="a4">A4 (21.0 × 29.7 cm)</option>
                                        <option value="letter">US Letter (21.6 × 27.9 cm)</option>
                                        <option value="custom">Custom</option>
                                    </select>
                                </div>
                                <div className="pe-field">
                                    <label>Width (cm)</label>
                                    <input
                                        type="number"
                                        step="0.1"
                                        min="1"
                                        value={inchesToCm(formData.page?.width ?? 8.27)}
                                        onChange={(e) => handleChange('page', 'width', cmToInches(toNumber(e.target.value, 21)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Height (cm)</label>
                                    <input
                                        type="number"
                                        step="0.1"
                                        min="1"
                                        value={inchesToCm(formData.page?.height ?? 11.69)}
                                        onChange={(e) => handleChange('page', 'height', cmToInches(toNumber(e.target.value, 29.7)))}
                                    />
                                </div>
                            </div>

                            <h3>Margins (mm)</h3>
                            <div className="pe-grid four">
                                <div className="pe-field">
                                    <label>Top (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        value={inchesToMm(formData.page?.top_margin ?? 0.79)}
                                        onChange={(e) => handleChange('page', 'top_margin', mmToInches(toNumber(e.target.value, 0)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Bottom (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        value={inchesToMm(formData.page?.bottom_margin ?? 0.79)}
                                        onChange={(e) => handleChange('page', 'bottom_margin', mmToInches(toNumber(e.target.value, 0)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Left (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        value={inchesToMm(formData.page?.left_margin ?? 0.98)}
                                        onChange={(e) => handleChange('page', 'left_margin', mmToInches(toNumber(e.target.value, 0)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Right (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        value={inchesToMm(formData.page?.right_margin ?? 0.87)}
                                        onChange={(e) => handleChange('page', 'right_margin', mmToInches(toNumber(e.target.value, 0)))}
                                    />
                                </div>
                            </div>

                            <h3>Header / Footer Distance</h3>
                            <div className="pe-grid">
                                <div className="pe-field">
                                    <label>Header Distance (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        value={inchesToMm(formData.page?.header_distance ?? 0.39)}
                                        onChange={(e) => handleChange('page', 'header_distance', mmToInches(toNumber(e.target.value, 0)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Footer Distance (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        value={inchesToMm(formData.page?.footer_distance ?? 0.47)}
                                        onChange={(e) => handleChange('page', 'footer_distance', mmToInches(toNumber(e.target.value, 0)))}
                                    />
                                </div>
                            </div>
                        </div>
                    )}

                    {activeTab === 'fonts' && (
                        <div className="pe-section">
                            <h3>Body Font</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Font Name</label>
                                    <select
                                        value={formData.fonts?.body?.name || 'Calibri'}
                                        onChange={(e) => handleFontChange('body', 'name', e.target.value)}
                                    >
                                        {renderFontOptions(formData.fonts?.body?.name || 'Calibri')}
                                    </select>
                                </div>
                                <div className="pe-field">
                                    <label>Size (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="7"
                                        max="24"
                                        value={formData.fonts?.body?.size ?? 10.5}
                                        onChange={(e) => handleFontChange('body', 'size', toNumber(e.target.value, 10.5))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Text Color</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.fonts?.body?.color, '1F2937')}
                                        onChange={(e) => handleFontChange('body', 'color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                            </div>

                            <h3>Code Font (Monospace)</h3>
                            <div className="pe-grid">
                                <div className="pe-field">
                                    <label>Font Name</label>
                                    <select
                                        value={formData.fonts?.code?.name || 'Consolas'}
                                        onChange={(e) => handleFontChange('code', 'name', e.target.value)}
                                    >
                                        {renderFontOptions(formData.fonts?.code?.name || 'Consolas', CODE_FONTS)}
                                    </select>
                                </div>
                                <div className="pe-field">
                                    <label>Block Size (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="7"
                                        max="18"
                                        value={formData.fonts?.code?.size ?? 9}
                                        onChange={(e) => handleFontChange('code', 'size', toNumber(e.target.value, 9))}
                                    />
                                </div>
                            </div>

                            <h3>Table Header Font</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Font Name</label>
                                    <select
                                        value={formData.fonts?.table_header?.name || 'Calibri'}
                                        onChange={(e) => handleFontChange('table_header', 'name', e.target.value)}
                                    >
                                        {renderFontOptions(formData.fonts?.table_header?.name || 'Calibri')}
                                    </select>
                                </div>
                                <div className="pe-field">
                                    <label>Size (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="7"
                                        max="20"
                                        value={formData.fonts?.table_header?.size ?? 9.5}
                                        onChange={(e) => handleFontChange('table_header', 'size', toNumber(e.target.value, 9.5))}
                                    />
                                </div>
                                <div className="pe-field checkbox">
                                    <label>
                                        <input
                                            type="checkbox"
                                            checked={formData.fonts?.table_header?.bold !== false}
                                            onChange={(e) => handleFontChange('table_header', 'bold', e.target.checked)}
                                        />
                                        Bold
                                    </label>
                                </div>
                            </div>

                            <h3>Table Body Font</h3>
                            <div className="pe-grid">
                                <div className="pe-field">
                                    <label>Font Name</label>
                                    <select
                                        value={formData.fonts?.table_body?.name || 'Calibri'}
                                        onChange={(e) => handleFontChange('table_body', 'name', e.target.value)}
                                    >
                                        {renderFontOptions(formData.fonts?.table_body?.name || 'Calibri')}
                                    </select>
                                </div>
                                <div className="pe-field">
                                    <label>Size (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="7"
                                        max="20"
                                        value={formData.fonts?.table_body?.size ?? 9.5}
                                        onChange={(e) => handleFontChange('table_body', 'size', toNumber(e.target.value, 9.5))}
                                    />
                                </div>
                            </div>
                        </div>
                    )}

                    {activeTab === 'headings' && (
                        <div className="pe-section">
                            <h3>Style & Accents</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Accent Color</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.headings?.color, '1E3A5F')}
                                        onChange={(e) => handleChange('headings', 'color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field checkbox">
                                    <label>
                                        <input
                                            type="checkbox"
                                            checked={formData.headings?.bold !== false}
                                            onChange={(e) => handleChange('headings', 'bold', e.target.checked)}
                                        />
                                        Bold Headings
                                    </label>
                                </div>
                                <div className="pe-field checkbox">
                                    <label>
                                        <input
                                            type="checkbox"
                                            checked={formData.headings?.keep_with_next !== false}
                                            onChange={(e) => handleChange('headings', 'keep_with_next', e.target.checked)}
                                        />
                                        Keep with Next
                                    </label>
                                </div>
                            </div>
                            <div className="pe-checkboxes">
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.headings?.h1_border !== false}
                                        onChange={(e) => handleChange('headings', 'h1_border', e.target.checked)}
                                    />
                                    H1 Bottom Accent Line
                                </label>
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.headings?.h2_border !== false}
                                        onChange={(e) => handleChange('headings', 'h2_border', e.target.checked)}
                                    />
                                    H2 Subtle Section Divider
                                </label>
                            </div>

                            <h3>Heading Sizes (pt)</h3>
                            <div className="pe-grid three">
                                {[1, 2, 3, 4, 5, 6].map((lvl) => (
                                    <div key={lvl} className="pe-field">
                                        <label>{`H${lvl} Size`}</label>
                                        <input
                                            type="number"
                                            step="0.5"
                                            min="8"
                                            max="36"
                                            value={formData.headings?.[`h${lvl}_size`] ?? 12}
                                            onChange={(e) => handleChange('headings', `h${lvl}_size`, toNumber(e.target.value, 12))}
                                        />
                                    </div>
                                ))}
                            </div>

                            <h3>Heading Fonts</h3>
                            <div className="pe-grid three">
                                {[1, 2, 3, 4, 5, 6].map((lvl) => (
                                    <div key={lvl} className="pe-field">
                                        <label>{`H${lvl} Font`}</label>
                                        <select
                                            value={formData.fonts?.[`heading${lvl}`]?.name || 'Calibri'}
                                            onChange={(e) => handleFontChange(`heading${lvl}`, 'name', e.target.value)}
                                        >
                                            {renderFontOptions(formData.fonts?.[`heading${lvl}`]?.name || 'Calibri')}
                                        </select>
                                    </div>
                                ))}
                            </div>

                            <h3>Vertical Rhythm (pt)</h3>
                            <div className="pe-grid four">
                                <div className="pe-field">
                                    <label>H1 Before</label>
                                    <input
                                        type="number"
                                        step="1"
                                        min="0"
                                        max="48"
                                        value={formData.headings?.space_before_h1 ?? 18}
                                        onChange={(e) => handleChange('headings', 'space_before_h1', toNumber(e.target.value, 18))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>H1 After</label>
                                    <input
                                        type="number"
                                        step="1"
                                        min="0"
                                        max="36"
                                        value={formData.headings?.space_after_h1 ?? 8}
                                        onChange={(e) => handleChange('headings', 'space_after_h1', toNumber(e.target.value, 8))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>H2 Before</label>
                                    <input
                                        type="number"
                                        step="1"
                                        min="0"
                                        max="48"
                                        value={formData.headings?.space_before_h2 ?? 15}
                                        onChange={(e) => handleChange('headings', 'space_before_h2', toNumber(e.target.value, 15))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>H2 After</label>
                                    <input
                                        type="number"
                                        step="1"
                                        min="0"
                                        max="36"
                                        value={formData.headings?.space_after_h2 ?? 5}
                                        onChange={(e) => handleChange('headings', 'space_after_h2', toNumber(e.target.value, 5))}
                                    />
                                </div>
                            </div>
                        </div>
                    )}

                    {activeTab === 'paragraph' && (
                        <div className="pe-section">
                            <h3>Paragraph Layout</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Alignment</label>
                                    <select
                                        value={formData.paragraph?.alignment || 'left'}
                                        onChange={(e) => handleChange('paragraph', 'alignment', e.target.value)}
                                    >
                                        <option value="left">Left</option>
                                        <option value="justify">Justify</option>
                                        <option value="center">Center</option>
                                        <option value="right">Right</option>
                                    </select>
                                </div>
                                <div className="pe-field">
                                    <label>First-Line Indent (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        max="40"
                                        value={inchesToMm(formData.paragraph?.first_line_indent ?? 0)}
                                        onChange={(e) => handleChange('paragraph', 'first_line_indent', mmToInches(toNumber(e.target.value, 0)))}
                                    />
                                </div>
                                <div className="pe-field checkbox">
                                    <label>
                                        <input
                                            type="checkbox"
                                            checked={formData.paragraph?.widow_control !== false}
                                            onChange={(e) => handleChange('paragraph', 'widow_control', e.target.checked)}
                                        />
                                        Widow/Orphan Control
                                    </label>
                                </div>
                            </div>

                            <h3>Paragraph Spacing</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Line Spacing (x)</label>
                                    <input
                                        type="number"
                                        step="0.05"
                                        min="0.8"
                                        max="3"
                                        value={formData.paragraph?.line_spacing ?? 1.22}
                                        onChange={(e) => handleChange('paragraph', 'line_spacing', toNumber(e.target.value, 1.22))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Space Before (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        max="72"
                                        value={formData.paragraph?.space_before ?? 0}
                                        onChange={(e) => handleChange('paragraph', 'space_before', toNumber(e.target.value, 0))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Space After (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        max="72"
                                        value={formData.paragraph?.space_after ?? 6}
                                        onChange={(e) => handleChange('paragraph', 'space_after', toNumber(e.target.value, 6))}
                                    />
                                </div>
                            </div>

                            <h3>List Indentation & Spacing</h3>
                            <div className="pe-grid four">
                                <div className="pe-field">
                                    <label>Base Indent (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="2"
                                        max="30"
                                        value={inchesToMm(formData.lists?.left_indent ?? 0.32)}
                                        onChange={(e) => handleChange('lists', 'left_indent', mmToInches(toNumber(e.target.value, 8)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Nesting Step (mm)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="2"
                                        max="25"
                                        value={inchesToMm(formData.lists?.level_step ?? 0.26)}
                                        onChange={(e) => handleChange('lists', 'level_step', mmToInches(toNumber(e.target.value, 6.5)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Item Gap (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        max="24"
                                        value={formData.lists?.item_space_after ?? 3}
                                        onChange={(e) => handleChange('lists', 'item_space_after', toNumber(e.target.value, 3))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>After List (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        max="36"
                                        value={formData.lists?.list_space_after ?? 7}
                                        onChange={(e) => handleChange('lists', 'list_space_after', toNumber(e.target.value, 7))}
                                    />
                                </div>
                            </div>
                        </div>
                    )}

                    {activeTab === 'tables' && (
                        <div className="pe-section">
                            <h3>Borders & Colors</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Border Style</label>
                                    <select
                                        value={formData.tables?.border_style || 'single'}
                                        onChange={(e) => handleChange('tables', 'border_style', e.target.value)}
                                    >
                                        <option value="single">Single</option>
                                        <option value="double">Double</option>
                                        <option value="dotted">Dotted</option>
                                        <option value="dashed">Dashed</option>
                                    </select>
                                </div>
                                <div className="pe-field">
                                    <label>Border Width (1/8 pt)</label>
                                    <input
                                        type="number"
                                        min="0"
                                        max="24"
                                        value={formData.tables?.border_width ?? 4}
                                        onChange={(e) => handleChange('tables', 'border_width', parseInt(e.target.value, 10) || 0)}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Border Color</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.tables?.border_color, 'CBD5E1')}
                                        onChange={(e) => handleChange('tables', 'border_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                            </div>

                            <div className="pe-grid three" style={{ marginTop: 12 }}>
                                <div className="pe-field">
                                    <label>Header Fill</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.tables?.header_bg, 'E8EEF5')}
                                        onChange={(e) => handleChange('tables', 'header_bg', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Header Text</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.tables?.header_text_color, '1E3A5F')}
                                        onChange={(e) => handleChange('tables', 'header_text_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Zebra Row Fill</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.tables?.zebra_color, 'F8FAFC')}
                                        onChange={(e) => handleChange('tables', 'zebra_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                            </div>

                            <h3>Table Behavior</h3>
                            <div className="pe-checkboxes">
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.tables?.header_bold !== false}
                                        onChange={(e) => handleChange('tables', 'header_bold', e.target.checked)}
                                    />
                                    Bold Header
                                </label>
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.tables?.header_center !== false}
                                        onChange={(e) => handleChange('tables', 'header_center', e.target.checked)}
                                    />
                                    Center Header
                                </label>
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.tables?.zebra_striping !== false}
                                        onChange={(e) => handleChange('tables', 'zebra_striping', e.target.checked)}
                                    />
                                    Zebra Striping
                                </label>
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.tables?.repeat_header !== false}
                                        onChange={(e) => handleChange('tables', 'repeat_header', e.target.checked)}
                                    />
                                    Repeat Header on New Page
                                </label>
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.tables?.prevent_row_split !== false}
                                        onChange={(e) => handleChange('tables', 'prevent_row_split', e.target.checked)}
                                    />
                                    Prevent Row Split
                                </label>
                            </div>

                            <h3>Padding (pt) & Column Width (cm)</h3>
                            <div className="pe-grid four">
                                <div className="pe-field">
                                    <label>Pad Vertical (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        max="20"
                                        value={formData.tables?.cell_padding_v ?? 5}
                                        onChange={(e) => handleChange('tables', 'cell_padding_v', toNumber(e.target.value, 5))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Pad Horizontal (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="0"
                                        max="24"
                                        value={formData.tables?.cell_padding_h ?? 7}
                                        onChange={(e) => handleChange('tables', 'cell_padding_h', toNumber(e.target.value, 7))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Min Col (cm)</label>
                                    <input
                                        type="number"
                                        step="0.1"
                                        min="0.5"
                                        max="10"
                                        value={inchesToCm(formData.tables?.min_col_width ?? 0.45)}
                                        onChange={(e) => handleChange('tables', 'min_col_width', cmToInches(toNumber(e.target.value, 1.1)))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Max Col (cm)</label>
                                    <input
                                        type="number"
                                        step="0.1"
                                        min="1"
                                        max="20"
                                        value={inchesToCm(formData.tables?.max_col_width ?? 3.6)}
                                        onChange={(e) => handleChange('tables', 'max_col_width', cmToInches(toNumber(e.target.value, 9.1)))}
                                    />
                                </div>
                            </div>
                        </div>
                    )}

                    {activeTab === 'blocks' && (
                        <div className="pe-section">
                            <h3>Code Blocks & Inline Code</h3>
                            <div className="pe-grid four">
                                <div className="pe-field">
                                    <label>Code Fill</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.blocks?.code_bg, 'F4F6F9')}
                                        onChange={(e) => handleChange('blocks', 'code_bg', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Code Accent</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.blocks?.code_border_color, '94A3B8')}
                                        onChange={(e) => handleChange('blocks', 'code_border_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Inline Code Fill</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.blocks?.inline_code_bg, 'EEF2F6')}
                                        onChange={(e) => handleChange('blocks', 'inline_code_bg', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Inline Code Text</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.blocks?.inline_code_color, '0F172A')}
                                        onChange={(e) => handleChange('blocks', 'inline_code_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                            </div>

                            <h3>Blockquotes / Callouts</h3>
                            <div className="pe-grid three">
                                <div className="pe-field">
                                    <label>Callout Fill</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.blocks?.quote_bg, 'F8FAFC')}
                                        onChange={(e) => handleChange('blocks', 'quote_bg', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Left Accent Bar</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.blocks?.quote_border_color, '2563EB')}
                                        onChange={(e) => handleChange('blocks', 'quote_border_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Text Color</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.blocks?.quote_text_color, '334155')}
                                        onChange={(e) => handleChange('blocks', 'quote_text_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                            </div>

                            <h3>Horizontal Rules (---)</h3>
                            <div className="pe-grid">
                                <div className="pe-field">
                                    <label>Divider Style</label>
                                    <select
                                        value={formData.blocks?.horizontal_rule_style || 'subtle'}
                                        onChange={(e) => handleChange('blocks', 'horizontal_rule_style', e.target.value)}
                                    >
                                        <option value="subtle">Subtle hairline divider</option>
                                        <option value="remove">Remove horizontal rules</option>
                                    </select>
                                </div>
                            </div>
                        </div>
                    )}

                    {activeTab === 'pageNumbers' && (
                        <div className="pe-section">
                            <h3>Running Header & Footer Style</h3>
                            <div className="pe-checkboxes">
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.header_footer?.running_header !== false}
                                        onChange={(e) => handleChange('header_footer', 'running_header', e.target.checked)}
                                    />
                                    Running Header (title on pages 2+)
                                </label>
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.header_footer?.footer_border !== false}
                                        onChange={(e) => handleChange('header_footer', 'footer_border', e.target.checked)}
                                    />
                                    Footer Top Divider
                                </label>
                            </div>

                            <div className="pe-grid" style={{ marginTop: 12 }}>
                                <div className="pe-field">
                                    <label>Header / Footer Size (pt)</label>
                                    <input
                                        type="number"
                                        step="0.5"
                                        min="7"
                                        max="14"
                                        value={formData.header_footer?.footer_size ?? 8.5}
                                        onChange={(e) => handleChange('header_footer', 'footer_size', toNumber(e.target.value, 8.5))}
                                    />
                                </div>
                                <div className="pe-field">
                                    <label>Header / Footer Color</label>
                                    <input
                                        type="color"
                                        value={toColorInput(formData.header_footer?.footer_color, '64748B')}
                                        onChange={(e) => handleChange('header_footer', 'footer_color', e.target.value.slice(1).toUpperCase())}
                                    />
                                </div>
                            </div>

                            <h3>Page Numbers</h3>
                            <div className="pe-field checkbox">
                                <label>
                                    <input
                                        type="checkbox"
                                        checked={formData.page_numbers?.enabled !== false}
                                        onChange={(e) => handleChange('page_numbers', 'enabled', e.target.checked)}
                                    />
                                    Enable Page Numbers
                                </label>
                            </div>

                            {formData.page_numbers?.enabled !== false && (
                                <div className="pe-grid" style={{ marginTop: 8 }}>
                                    <div className="pe-field">
                                        <label>Position</label>
                                        <select
                                            value={formData.page_numbers?.position || 'footer_right'}
                                            onChange={(e) => handleChange('page_numbers', 'position', e.target.value)}
                                        >
                                            <option value="footer_left">Footer Left</option>
                                            <option value="footer_center">Footer Center</option>
                                            <option value="footer_right">Footer Right</option>
                                        </select>
                                    </div>
                                    <div className="pe-field">
                                        <label>Format</label>
                                        <select
                                            value={formData.page_numbers?.format || 'PAGE_SLASH_PAGES'}
                                            onChange={(e) => handleChange('page_numbers', 'format', e.target.value)}
                                        >
                                            <option value="PAGE_SLASH_PAGES">1 / N (Compact)</option>
                                            <option value="PAGE">Page Number Only</option>
                                            <option value="PAGE_OF_PAGES">Page of Pages</option>
                                            <option value="custom">Custom</option>
                                        </select>
                                    </div>
                                    {formData.page_numbers?.format === 'custom' && (
                                        <div className="pe-field">
                                            <label>Custom Text</label>
                                            <input
                                                type="text"
                                                value={formData.page_numbers?.custom_text || ''}
                                                onChange={(e) => handleChange('page_numbers', 'custom_text', e.target.value)}
                                                placeholder="Use {PAGE} and {NUMPAGES}"
                                            />
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    )}
                </div>

                <div className="modal-footer pe-footer">
                    <button type="button" className="btn" onClick={onCancel} disabled={saving}>
                        Cancel
                    </button>
                    <button type="button" className="btn btn-primary" onClick={handleSave} disabled={saving}>
                        {saving ? 'Saving…' : 'Save profile'}
                    </button>
                </div>
            </div>
        </div>
    );
}

export default ProfileEditor;
