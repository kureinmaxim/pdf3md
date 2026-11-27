// Markdown → sanitized HTML, optionally with block anchors for scroll sync.
import { marked } from 'marked'
import DOMPurify from 'dompurify'

marked.setOptions({ gfm: true, breaks: false })

// Open links from converted documents in a new tab, safely.
DOMPurify.addHook('afterSanitizeAttributes', (node) => {
  if (node.tagName === 'A' && node.getAttribute('href')) {
    node.setAttribute('target', '_blank')
    node.setAttribute('rel', 'noopener noreferrer')
  }
})

export const normalizeNewlines = (s) => s.replace(/\r\n?/g, '\n')

/**
 * Split Markdown into top-level blocks.
 * Returns { source, blocks: [{ start, end }], html } where start/end are
 * character offsets into `source` (newline-normalized). With anchors=true
 * every block in the HTML is preceded by <div class="md-anchor" data-block="i">.
 */
export function renderMarkdown(markdown, { anchors = false } = {}) {
  const source = normalizeNewlines(markdown || '')
  if (!source.trim()) return { source, blocks: [], html: '' }

  if (!anchors) {
    const raw = marked.parse(source, { async: false })
    return { source, blocks: [], html: DOMPurify.sanitize(raw, { USE_PROFILES: { html: true } }) }
  }

  const tokens = marked.lexer(source)
  const blocks = []
  const parts = []
  let pos = 0
  for (const token of tokens) {
    const raw = token.raw || ''
    // Locate the token in the source; fall back to the running position.
    const found = raw ? source.indexOf(raw, pos) : -1
    const start = found >= 0 ? found : pos
    const end = start + raw.length
    pos = end
    if (token.type === 'space') continue
    const list = [token]
    list.links = tokens.links
    parts.push(`<div class="md-anchor" data-block="${blocks.length}"></div>`)
    parts.push(marked.parser(list))
    blocks.push({ start, end })
  }
  const html = DOMPurify.sanitize(parts.join(''), {
    USE_PROFILES: { html: true },
    ADD_ATTR: ['data-block'],
  })
  return { source, blocks, html }
}
