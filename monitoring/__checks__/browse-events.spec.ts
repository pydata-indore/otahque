// A visitor finds a published event and reads when and where.
// Read only: no sign-in, no registration, nothing to clean up.
import { expect, test } from '@playwright/test'

const BASE = process.env.PREVIEW_URL ?? ''
// seed_demo's one upcoming event on the preview: it starts
// 28 days after the first deployment (seed 41).
const TITLE = process.env.EVENT_TITLE ?? 'Django evening 2'
const VENUE = process.env.EVENT_VENUE ?? 'Manchester Hub'

test('a visitor finds an event and reads when and where',
  async ({ page }) => {
    const list = await page.goto(`${BASE}/events/`)
    expect(list?.status()).toBe(200)

    const link = page.locator('a.event-title', { hasText: TITLE })
    await expect(link).toHaveCount(1)
    await link.click()

    await expect(page.getByRole('heading', { level: 1 }))
      .toHaveText(TITLE)
    // Such as "Wednesday 30 December 2026, 18:00 GMT".
    await expect(page.locator('dt:text-is("Starts") + dd'))
      .toHaveText(/\d{1,2} \w+ \d{4}, \d{2}:\d{2}/)
    // The venue is followed by the format, such as
    // "In person".
    await expect(page.locator('dt:text-is("Where") + dd'))
      .toContainText(VENUE)
  })
