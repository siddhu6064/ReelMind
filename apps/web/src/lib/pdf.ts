/**
 * PDF export for ReelMind notes.
 * Generates a structured PDF from a NoteDocument using @react-pdf/renderer.
 * Called from NoteDetailPage when the user clicks "Export PDF".
 */
import { createElement } from 'react'
import {
  pdf,
  Document,
  Page,
  Text,
  View,
  StyleSheet,
  Link,
} from '@react-pdf/renderer'
import type { Note } from '@reelmind/shared'

const s = StyleSheet.create({
  page:    { padding: 48, fontFamily: 'Helvetica', fontSize: 11, lineHeight: 1.6, color: '#1e293b' },
  header:  { marginBottom: 24, paddingBottom: 16, borderBottom: '1.5 solid #e2e8f0' },
  appName: { fontSize: 9, color: '#4538d1', fontFamily: 'Helvetica-Bold', letterSpacing: 1.5, textTransform: 'uppercase', marginBottom: 8 },
  title:   { fontSize: 20, fontFamily: 'Helvetica-Bold', lineHeight: 1.2, marginBottom: 6 },
  meta:    { fontSize: 9, color: '#64748b', flexDirection: 'row', gap: 12 },
  section: { marginBottom: 18 },
  secHead: { fontSize: 9, fontFamily: 'Helvetica-Bold', color: '#4538d1', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 8, paddingBottom: 4, borderBottom: '0.5 solid #e0e7ff' },
  tldr:    { fontSize: 12, lineHeight: 1.7, color: '#334155', backgroundColor: '#eef2ff', padding: '10 14', borderRadius: 6 },
  bullet:  { flexDirection: 'row', gap: 8, marginBottom: 6 },
  tsChip:  { fontSize: 9, color: '#4538d1', fontFamily: 'Helvetica-Bold', backgroundColor: '#eef2ff', padding: '2 6', borderRadius: 4, minWidth: 40, textAlign: 'center' },
  bText:   { flex: 1, fontSize: 11, color: '#334155', lineHeight: 1.5 },
  aiItem:  { flexDirection: 'row', gap: 6, marginBottom: 5 },
  check:   { fontSize: 9, color: '#4538d1', marginTop: 1 },
  quote:   { paddingLeft: 12, borderLeft: '2.5 solid #c7d2fe', marginBottom: 8 },
  qText:   { fontSize: 11, color: '#334155', fontStyle: 'italic', lineHeight: 1.6 },
  qMeta:   { fontSize: 9, color: '#94a3b8', marginTop: 2 },
  tagWrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 },
  tag:     { fontSize: 9, backgroundColor: '#eef2ff', color: '#4538d1', padding: '2 8', borderRadius: 100 },
  footer:  { position: 'absolute', bottom: 32, left: 48, right: 48, flexDirection: 'row', justifyContent: 'space-between' },
  fText:   { fontSize: 8, color: '#94a3b8' },
})

function NotePDF({ note }: { note: Note }) {
  const date = new Date(note.created_at).toLocaleDateString('en-US', {
    year: 'numeric', month: 'long', day: 'numeric',
  })

  return createElement(Document, { title: note.title, author: 'ReelMind' },
    createElement(Page, { size: 'A4', style: s.page },
      // Header
      createElement(View, { style: s.header },
        createElement(Text, { style: s.appName }, 'ReelMind Note'),
        createElement(Text, { style: s.title }, note.title),
        createElement(View, { style: s.meta },
          createElement(Text, {}, note.platform.toUpperCase()),
          createElement(Text, {}, '·'),
          createElement(Text, {}, date),
          note.duration_formatted && createElement(Text, {}, '·') || null,
          note.duration_formatted ? createElement(Text, {}, note.duration_formatted) : null,
        ),
      ),

      // TL;DR
      createElement(View, { style: s.section },
        createElement(Text, { style: s.secHead }, 'TL;DR'),
        createElement(Text, { style: s.tldr }, note.tldr),
      ),

      // Key Points
      note.key_points.length > 0 && createElement(View, { style: s.section },
        createElement(Text, { style: s.secHead }, 'Key Points'),
        ...note.key_points.map(kp =>
          createElement(View, { style: s.bullet, key: kp.timestamp },
            createElement(Text, { style: s.tsChip }, kp.timestamp),
            createElement(Text, { style: s.bText }, kp.text),
          )
        ),
      ) || null,

      // Action Items
      note.action_items.length > 0 && createElement(View, { style: s.section },
        createElement(Text, { style: s.secHead }, 'Action Items'),
        ...note.action_items.map((ai, i) =>
          createElement(View, { style: s.aiItem, key: i },
            createElement(Text, { style: s.check }, ai.completed ? '☑' : '☐'),
            createElement(Text, { style: s.bText }, ai.text),
          )
        ),
      ) || null,

      // Quotes
      note.quotes.length > 0 && createElement(View, { style: s.section },
        createElement(Text, { style: s.secHead }, 'Notable Quotes'),
        ...note.quotes.map((q, i) =>
          createElement(View, { style: s.quote, key: i },
            createElement(Text, { style: s.qText }, `"${q.text}"`),
            (q.speaker || q.timestamp) && createElement(Text, { style: s.qMeta },
              [q.speaker && `— ${q.speaker}`, q.timestamp && `[${q.timestamp}]`].filter(Boolean).join('  ')
            ) || null,
          )
        ),
      ) || null,

      // Tags
      note.tags.length > 0 && createElement(View, { style: s.section },
        createElement(Text, { style: s.secHead }, 'Tags'),
        createElement(View, { style: s.tagWrap },
          ...note.tags.map(t => createElement(Text, { style: s.tag, key: t }, `#${t}`)),
        ),
      ) || null,

      // Personal notes
      note.user_notes && createElement(View, { style: s.section },
        createElement(Text, { style: s.secHead }, 'My Notes'),
        createElement(Text, { style: s.bText }, note.user_notes),
      ) || null,

      // Footer
      createElement(View, { style: s.footer, fixed: true },
        createElement(Link, { src: note.source_url, style: s.fText }, note.source_url.slice(0, 60)),
        createElement(Text, { style: s.fText }, 'Generated by ReelMind'),
      ),
    )
  )
}

export async function downloadNotePDF(note: Note): Promise<void> {
  const doc = createElement(NotePDF, { note })
  const blob = await pdf(doc as any).toBlob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${note.title.replace(/[^a-z0-9]/gi, '_').slice(0, 60)}.pdf`
  a.click()
  URL.revokeObjectURL(url)
}
