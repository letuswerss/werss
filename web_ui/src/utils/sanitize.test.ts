import assert from 'node:assert/strict'
import test from 'node:test'
import { JSDOM } from 'jsdom'

const dom = new JSDOM('<!doctype html><html><body></body></html>')
Object.assign(globalThis, { window: dom.window, document: dom.window.document })

const { sanitizeArticleHtml } = await import('./sanitize')

test('removes scripts and event handlers from article HTML', () => {
  const cleaned = sanitizeArticleHtml('<p onclick="evil()">hello</p><script>alert(1)</script><img src="x" onerror="evil()">')
  assert.doesNotMatch(cleaned, /script|onclick|onerror/i)
  assert.match(cleaned, /hello/)
})

test('removes javascript URLs but keeps safe links', () => {
  const cleaned = sanitizeArticleHtml('<a href="javascript:alert(1)">bad</a><a href="https://example.com">ok</a>')
  assert.doesNotMatch(cleaned, /javascript:/i)
  assert.match(cleaned, /https:\/\/example.com/)
})

test('keeps safe article markup', () => {
  const cleaned = sanitizeArticleHtml('<h2>Title</h2><p>text <strong>bold</strong></p>')
  assert.match(cleaned, /<h2>Title<\/h2>/)
  assert.match(cleaned, /<strong>bold<\/strong>/)
})
