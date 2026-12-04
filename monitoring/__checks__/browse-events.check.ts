// The scheduled check: event browsing on the preview.
import * as path from 'path'
import { BrowserCheck, Frequency } from 'checkly/constructs'
import { email } from './alerts'

const url = process.env.PREVIEW_URL
if (!url) {
  throw new Error('Set PREVIEW_URL, such as '
    + 'https://app.otahque.tech, to deploy the checks.')
}

new BrowserCheck('browse-events', {
  name: 'Preview: a visitor finds and opens an event',
  code: { entrypoint: path.join(__dirname,
    'browse-events.spec.ts') },
  environmentVariables: [{ key: 'PREVIEW_URL', value: url }],
  alertChannels: [email],
})

// The controlled failure (#133): deployed only when
// TEMPORARY_FAILURE=1, with the same alert route, looking for
// an event that does not exist. Deploy again without it to
// delete it.
if (process.env.TEMPORARY_FAILURE === '1') {
  new BrowserCheck('temporary-failure', {
    name: 'TEMPORARY alert test: an event that does not exist',
    code: { entrypoint: path.join(__dirname,
      'browse-events.spec.ts') },
    environmentVariables: [
      { key: 'PREVIEW_URL', value: url },
      { key: 'EVENT_TITLE', value: 'No such event (alert test)' },
    ],
    alertChannels: [email],
    tags: ['temporary'],
    // Every 2 minutes, so the alert test is over quickly. It
    // lives only until the next deploy without the variable.
    frequency: Frequency.EVERY_2M,
  })
}
