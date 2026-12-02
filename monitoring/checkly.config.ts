// The Otahque preview's synthetic monitoring (#133, Day 20).
// A NONPRODUCTION preview of the book's code; see README.md.
import { defineConfig } from 'checkly'
import { Frequency } from 'checkly/constructs'

export default defineConfig({
  projectName: 'Otahque preview (nonproduction)',
  logicalId: 'otahque-preview',
  repoUrl: 'https://github.com/pydata-indore/otahque',
  checks: {
    // Playwright 1.58.2 on Node 24, as package.json pins.
    runtimeId: '2026.04',
    // The Hobby plan allows 1,000 browser runs a month, hard
    // capped: hourly from one place is about 720, every 30
    // minutes (about 1,440) would stop before month-end.
    frequency: Frequency.EVERY_1H,
    // Near Zerops' Prague region.
    locations: ['eu-central-1'],
    tags: ['otahque', 'preview', 'nonproduction'],
    // Only *.check.ts files make checks; the spec they run
    // is never picked up on its own.
    checkMatch: '__checks__/**/*.check.ts',
  },
  cli: {
    runLocation: 'eu-central-1',
  },
})
