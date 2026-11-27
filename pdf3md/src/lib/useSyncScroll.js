// Two-way, block-anchored scroll sync between a Markdown source pane and its
// rendered preview.
//
// Anchors are pairs (sourceY, previewY): the content offset of the start of
// each top-level Markdown block in both panes. A scroll position on one side
// is mapped to the other by linear interpolation between neighbouring anchors
// (plain proportional mapping when there are no anchors). Only the pane the
// user is interacting with drives the other one, so the programmatic scroll
// it causes is not echoed back.
import { useCallback, useEffect, useRef } from 'react'

const ACTIVATE_EVENTS = ['pointerenter', 'pointerdown', 'wheel', 'touchstart', 'keydown', 'focus']

// Content y of an element inside a scroll container.
function contentY(el, container) {
  return el.getBoundingClientRect().top - container.getBoundingClientRect().top + container.scrollTop
}

// Preview anchors: the block element right after each .md-anchor marker
// (its border box; the zero-height marker itself sits inside collapsed margins).
export function previewAnchorOffsets(container) {
  if (!container) return []
  const out = []
  for (const marker of container.querySelectorAll('.md-anchor[data-block]')) {
    const target = marker.nextElementSibling || marker
    out[Number(marker.dataset.block)] = contentY(target, container)
  }
  return out
}

// Source anchors: zero-width <span data-src-block="i"> markers inside an
// element laid out like the source text (the pane itself, or a hidden mirror).
export function sourceMarkerOffsets(markerRoot, container, mirror = false) {
  if (!markerRoot) return []
  const out = []
  const base = mirror ? markerRoot.getBoundingClientRect().top : null
  for (const m of markerRoot.querySelectorAll('[data-src-block]')) {
    out[Number(m.dataset.srcBlock)] = mirror
      ? m.getBoundingClientRect().top - base
      : contentY(m, container)
  }
  return out
}

function maxScroll(el) {
  return Math.max(0, el.scrollHeight - el.clientHeight)
}

// Map y from one axis to the other using sorted anchor pairs.
function interpolate(y, from, to) {
  if (from.length < 2) return 0
  if (y <= from[0]) return to[0]
  for (let i = 1; i < from.length; i++) {
    if (y <= from[i]) {
      const span = from[i] - from[i - 1]
      const t = span > 0 ? (y - from[i - 1]) / span : 0
      return to[i - 1] + t * (to[i] - to[i - 1])
    }
  }
  return to[to.length - 1]
}

/**
 * @param {object} opts
 * @param {boolean} opts.enabled
 * @param {React.RefObject<HTMLElement>} opts.sourceRef  scrollable source pane
 * @param {React.RefObject<HTMLElement>} opts.previewRef scrollable preview pane
 * @param {() => number[]} opts.getSourceOffsets content y of each block in the source
 * @param {any} opts.contentKey changes whenever the content changes (e.g. the text)
 */
export default function useSyncScroll({ enabled, sourceRef, previewRef, getSourceOffsets, contentKey }) {
  const active = useRef('source')
  const anchors = useRef(null) // { s: number[], p: number[] } or null when stale
  const frame = useRef(0)
  const getSourceOffsetsRef = useRef(getSourceOffsets)

  useEffect(() => {
    getSourceOffsetsRef.current = getSourceOffsets
  }, [getSourceOffsets])

  const buildAnchors = useCallback(() => {
    const src = sourceRef.current
    const prev = previewRef.current
    if (!src || !prev) return null
    const sOff = getSourceOffsetsRef.current() || []
    const pOff = previewAnchorOffsets(prev)
    const s = [0]
    const p = [0]
    const n = Math.min(sOff.length, pOff.length)
    for (let i = 0; i < n; i++) {
      const sy = sOff[i]
      const py = pOff[i]
      if (!Number.isFinite(sy) || !Number.isFinite(py)) continue
      // keep both sequences strictly increasing
      if (sy <= s[s.length - 1] || py <= p[p.length - 1]) continue
      s.push(sy)
      p.push(py)
    }
    s.push(Math.max(src.scrollHeight, s[s.length - 1] + 1))
    p.push(Math.max(prev.scrollHeight, p[p.length - 1] + 1))
    return { s, p }
  }, [sourceRef, previewRef])

  const syncFrom = useCallback(
    (side) => {
      const src = sourceRef.current
      const prev = previewRef.current
      if (!src || !prev) return
      if (!anchors.current) anchors.current = buildAnchors()
      const a = anchors.current
      if (!a) return
      const [from, to, fromEl, toEl] =
        side === 'source' ? [a.s, a.p, src, prev] : [a.p, a.s, prev, src]

      let target
      const fromMax = maxScroll(fromEl)
      if (fromEl.scrollTop <= 0) target = 0
      else if (fromMax > 0 && fromEl.scrollTop >= fromMax - 1) target = maxScroll(toEl)
      else target = interpolate(fromEl.scrollTop, from, to)

      target = Math.round(Math.min(maxScroll(toEl), Math.max(0, target)))
      if (Math.abs(toEl.scrollTop - target) > 1) toEl.scrollTop = target // instant, no smooth animation
    },
    [sourceRef, previewRef, buildAnchors]
  )

  const schedule = useCallback(
    (side) => {
      cancelAnimationFrame(frame.current)
      frame.current = requestAnimationFrame(() => syncFrom(side))
    },
    [syncFrom]
  )

  // Scroll + "which pane is the user driving" listeners
  useEffect(() => {
    const src = sourceRef.current
    const prev = previewRef.current
    if (!enabled || !src || !prev) return undefined

    const setSource = () => {
      active.current = 'source'
    }
    const setPreview = () => {
      active.current = 'preview'
    }
    const onSrcScroll = () => {
      if (active.current === 'source') schedule('source')
    }
    const onPrevScroll = () => {
      if (active.current === 'preview') schedule('preview')
    }
    const invalidate = () => {
      anchors.current = null
    }
    const onImgLoad = (e) => {
      if (e.target && e.target.tagName === 'IMG') {
        invalidate()
        schedule(active.current)
      }
    }

    ACTIVATE_EVENTS.forEach((ev) => {
      src.addEventListener(ev, setSource, { passive: true })
      prev.addEventListener(ev, setPreview, { passive: true })
    })
    src.addEventListener('scroll', onSrcScroll, { passive: true })
    prev.addEventListener('scroll', onPrevScroll, { passive: true })
    prev.addEventListener('load', onImgLoad, true)

    const ro = new ResizeObserver(() => {
      invalidate()
      schedule(active.current)
    })
    ro.observe(src)
    ro.observe(prev)

    // Align once when enabled
    invalidate()
    schedule('source')

    return () => {
      ACTIVATE_EVENTS.forEach((ev) => {
        src.removeEventListener(ev, setSource)
        prev.removeEventListener(ev, setPreview)
      })
      src.removeEventListener('scroll', onSrcScroll)
      prev.removeEventListener('scroll', onPrevScroll)
      prev.removeEventListener('load', onImgLoad, true)
      ro.disconnect()
      cancelAnimationFrame(frame.current)
    }
  }, [enabled, sourceRef, previewRef, schedule])

  // Content changed (typing, new file): anchors are stale; keep the preview
  // aligned with the side the user is working in.
  useEffect(() => {
    anchors.current = null
    if (enabled) schedule(active.current)
  }, [contentKey, enabled, schedule])
}
