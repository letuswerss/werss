import DOMPurify from 'dompurify'

/** 清理外部文章 HTML，供 React 安全渲染。 */
export function sanitizeArticleHtml(value: unknown): string {
  return DOMPurify.sanitize(String(value ?? ''), {
    USE_PROFILES: { html: true },
    FORBID_TAGS: ['style', 'script', 'iframe', 'object', 'embed'],
    FORBID_ATTR: ['srcdoc'],
  })
}
