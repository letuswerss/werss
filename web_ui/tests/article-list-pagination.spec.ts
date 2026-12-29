import { test, expect } from '@playwright/test'

test('article list resets and clamps pagination when filters shrink the result set', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('token', 'mock-token')
    localStorage.setItem('token_expire', String(Date.now() + 3_600_000))
  })

  let shrinkResults = false
  const articleRequests: URL[] = []

  await page.route('http://localhost:8001/api/v1/**', async route => {
    const url = new URL(route.request().url())

    if (url.pathname.endsWith('/wx/articles')) {
      articleRequests.push(url)
      const total = shrinkResults ? 1 : 100
      const offset = Number(url.searchParams.get('offset') || 0)
      const limit = Number(url.searchParams.get('limit') || 20)
      const list = Array.from({ length: Math.max(0, Math.min(limit, total - offset)) }, (_, index) => ({
        id: offset + index + 1,
        title: `Article ${offset + index + 1}`,
        content: '',
        mp_name: 'Test Feed',
        publish_time: new Date(1_700_000_000_000 + (offset + index) * 1000).toISOString(),
        status: 1,
        link: '',
        created_at: new Date().toISOString(),
        ai_filter_status: 'keep',
      }))
      await route.fulfill({ json: { code: 0, data: { list, total } } })
      return
    }

    if (url.pathname.endsWith('/wx/mps')) {
      await route.fulfill({ json: { code: 0, data: { list: [], total: 0 } } })
      return
    }

    if (url.pathname.endsWith('/wx/user')) {
      await route.fulfill({
        json: {
          code: 0,
          data: { username: 'tester', nickname: 'Tester', avatar: '', role: 'admin', is_active: true },
        },
      })
      return
    }

    if (url.pathname.endsWith('/wx/sys/info')) {
      await route.fulfill({ json: { code: 0, data: { version: 'test' } } })
      return
    }

    await route.fulfill({ json: { code: 0, data: {} } })
  })

  await page.goto('http://localhost:5174/articles')
  const pageInput = page.locator('input[type="number"]')
  await expect(pageInput).toHaveValue('1')

  await pageInput.fill('3')
  await pageInput.press('Enter')
  await expect(pageInput).toHaveValue('3')
  await expect.poll(() => articleRequests.some(url => url.searchParams.get('offset') === '40')).toBe(true)

  shrinkResults = true
  await page.getByRole('button', { name: /下一页|Next/ }).click()
  await expect(pageInput).toHaveCount(0)
  await expect.poll(() => articleRequests.at(-1)?.searchParams.get('offset')).toBe('0')

  shrinkResults = false
  await page.getByRole('switch').first().click()
  await expect(pageInput).toHaveValue('1')
  await expect.poll(() => articleRequests.at(-1)?.searchParams.get('offset')).toBe('0')

  await pageInput.fill('3')
  await pageInput.press('Enter')
  await expect(pageInput).toHaveValue('3')
  await expect.poll(() => articleRequests.some(url => url.searchParams.get('offset') === '40')).toBe(true)
  await page.getByRole('switch').first().click()
  await expect(pageInput).toHaveValue('1')
  await expect.poll(() => articleRequests.at(-1)?.searchParams.get('offset')).toBe('0')
})

test('stale article list responses cannot overwrite the latest page', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('token', 'mock-token')
    localStorage.setItem('token_expire', String(Date.now() + 3_600_000))
  })

  let releaseOldPage: (() => void) | undefined
  const articleRequests: URL[] = []

  await page.route('http://localhost:8001/api/v1/**', async route => {
    const url = new URL(route.request().url())

    if (url.pathname.endsWith('/wx/articles')) {
      articleRequests.push(url)
      const offset = Number(url.searchParams.get('offset') || 0)
      const limit = Number(url.searchParams.get('limit') || 20)
      if (offset === 40) {
        await new Promise<void>(resolve => { releaseOldPage = resolve })
        await route.fulfill({ json: { code: 0, data: { list: [], total: 21 } } })
        return
      }
      const total = 100
      const list = Array.from({ length: Math.max(0, Math.min(limit, total - offset)) }, (_, index) => ({
        id: offset + index + 1,
        title: `Article ${offset + index + 1}`,
        content: '',
        mp_name: 'Test Feed',
        publish_time: new Date(1_700_000_000_000 + (offset + index) * 1000).toISOString(),
        status: 1,
        link: '',
        created_at: new Date().toISOString(),
        ai_filter_status: 'keep',
      }))
      await route.fulfill({ json: { code: 0, data: { list, total } } })
      return
    }

    if (url.pathname.endsWith('/wx/mps')) {
      await route.fulfill({ json: { code: 0, data: { list: [], total: 0 } } })
      return
    }

    if (url.pathname.endsWith('/wx/user')) {
      await route.fulfill({
        json: {
          code: 0,
          data: { username: 'tester', nickname: 'Tester', avatar: '', role: 'admin', is_active: true },
        },
      })
      return
    }

    if (url.pathname.endsWith('/wx/sys/info')) {
      await route.fulfill({ json: { code: 0, data: { version: 'test' } } })
      return
    }

    await route.fulfill({ json: { code: 0, data: {} } })
  })

  await page.goto('http://localhost:5174/articles')
  const pageInput = page.locator('input[type="number"]')
  await expect(pageInput).toHaveValue('1')

  await pageInput.fill('3')
  await pageInput.press('Enter')
  await expect.poll(() => typeof releaseOldPage).toBe('function')

  await page.getByRole('switch').first().click()
  await expect(pageInput).toHaveValue('1')
  await expect.poll(() => articleRequests.at(-1)?.searchParams.get('offset')).toBe('0')
  await expect(page.getByText('Article 1', { exact: true })).toBeVisible()

  releaseOldPage?.()
  await page.waitForTimeout(300)
  await expect(pageInput).toHaveValue('1')
  await expect.poll(() => articleRequests.at(-1)?.searchParams.get('offset')).toBe('0')
  await expect(page.getByText('Article 1', { exact: true })).toBeVisible()
})
