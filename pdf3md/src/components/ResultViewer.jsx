// Shows a converted Markdown document: preview / raw / split + copy & download.
import { useCallback, useMemo, useRef, useState } from 'react'
import { Icon } from './Icons'
import MarkdownView from './MarkdownView'
import { toast } from './Toaster'
import { useStoredState } from '../lib/hooks'
import { renderMarkdown } from '../lib/markdown'
import useSyncScroll, { sourceMarkerOffsets } from '../lib/useSyncScroll'
import { copyText, downloadBlob, formatBytes, markdownFilename } from '../lib/format'
import './ResultViewer.css'

const VIEWS = [
  { id: 'preview', label: 'Preview', icon: 'eye' },
  { id: 'raw', label: 'Markdown', icon: 'code' },
  { id: 'split', label: 'Split', icon: 'columns' },
]

export default function ResultViewer({ result, onClose }) {
  const [view, setView] = useStoredState('pdf3md-result-view', 'preview', (v) =>
    VIEWS.some((x) => x.id === v)
  )
  const [copied, setCopied] = useState(false)
  const { markdown = '', filename, pageCount, fileSize } = result
  const rawRef = useRef(null)
  const previewRef = useRef(null)
  const split = view === 'split'

  // In split view the raw pane carries zero-width markers at each block start
  // and the preview carries matching anchors, so both scroll together.
  const rendered = useMemo(
    () => (split ? renderMarkdown(markdown, { anchors: true }) : null),
    [split, markdown]
  )
  const rawContent = useMemo(() => {
    if (!rendered) return markdown
    const out = []
    let last = 0
    rendered.blocks.forEach((b, i) => {
      out.push(rendered.source.slice(last, b.start))
      out.push(<span key={i} data-src-block={i} />)
      last = b.start
    })
    out.push(rendered.source.slice(last))
    return out
  }, [rendered, markdown])
  const getSourceOffsets = useCallback(
    () => sourceMarkerOffsets(rawRef.current, rawRef.current),
    []
  )
  useSyncScroll({
    enabled: split,
    sourceRef: rawRef,
    previewRef,
    getSourceOffsets,
    contentKey: rendered,
  })

  const handleCopy = async () => {
    try {
      await copyText(markdown)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch (err) {
      toast(`Could not copy: ${err.message}`, 'error')
    }
  }

  const handleDownload = () => {
    downloadBlob(
      new Blob([markdown], { type: 'text/markdown;charset=utf-8' }),
      markdownFilename(filename)
    )
  }

  const words = markdown.trim() ? markdown.trim().split(/\s+/).length : 0

  return (
    <section className="result card" aria-label="Conversion result">
      <header className="result-header">
        <div className="result-title">
          <span className="result-icon" aria-hidden="true">
            <Icon name="docText" />
          </span>
          <div className="result-title-text">
            <h2 title={filename}>{filename || 'Converted document'}</h2>
            <p className="result-meta">
              {[
                fileSize ? formatBytes(fileSize) : null,
                pageCount ? `${pageCount} pages` : null,
                `${words.toLocaleString()} words`,
              ]
                .filter(Boolean)
                .join(' · ')}
            </p>
          </div>
        </div>

        <div className="result-actions">
          <div className="segmented sm" role="radiogroup" aria-label="View mode">
            {VIEWS.map((v) => (
              <button
                key={v.id}
                type="button"
                role="radio"
                aria-checked={view === v.id}
                className={`seg-btn ${view === v.id ? 'active' : ''} ${v.id === 'split' ? 'hide-narrow' : ''}`}
                onClick={() => setView(v.id)}
                title={v.label}
              >
                <Icon name={v.icon} />
                <span className="seg-label">{v.label}</span>
              </button>
            ))}
          </div>
          <button type="button" className="btn btn-sm" onClick={handleCopy}>
            <Icon name={copied ? 'check' : 'copy'} />
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button type="button" className="btn btn-sm btn-primary" onClick={handleDownload}>
            <Icon name="download" />
            .md
          </button>
          {onClose && (
            <button
              type="button"
              className="icon-btn sm"
              onClick={onClose}
              aria-label="Close result"
              title="Close"
            >
              <Icon name="x" />
            </button>
          )}
        </div>
      </header>

      <div className={`result-body view-${view}`}>
        {(view === 'raw' || view === 'split') && (
          <pre ref={rawRef} className="result-raw" tabIndex={0} aria-label="Markdown source">
            {rawContent}
          </pre>
        )}
        {(view === 'preview' || view === 'split') && (
          <div ref={previewRef} className="result-preview" tabIndex={0} aria-label="Rendered preview">
            {rendered ? <MarkdownView html={rendered.html} /> : <MarkdownView markdown={markdown} />}
          </div>
        )}
      </div>
    </section>
  )
}
