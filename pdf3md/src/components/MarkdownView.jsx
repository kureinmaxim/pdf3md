// Renders Markdown as sanitized HTML (marked + DOMPurify).
// With `anchors`, each top-level block is preceded by an invisible
// <div class="md-anchor" data-block="i"> used for scroll sync.
import { useMemo } from 'react'
import { renderMarkdown } from '../lib/markdown'
import './MarkdownView.css'

export default function MarkdownView({ markdown, html: prerendered, anchors = false, className = '' }) {
  const html = useMemo(
    () => prerendered ?? renderMarkdown(markdown, { anchors }).html,
    [prerendered, markdown, anchors]
  )

  return (
    <div
      className={`md-view ${className}`}
      // Content is sanitized by DOMPurify in renderMarkdown.
      dangerouslySetInnerHTML={{ __html: html }}
    />
  )
}
