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
    // Every 10 minutes, as #133 asks: about 144 runs a day.
    // The Hobby plan's 1,000 runs a month are hard capped, so
    // after about a week the check stops by itself, at no
    // charge, or is turned off once the hackathon is judged.
    frequency: Frequency.EVERY_10M,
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
