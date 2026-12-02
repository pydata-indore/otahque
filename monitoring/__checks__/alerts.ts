// Where failures go. The address is given when deploying,
// as ALERT_EMAIL, so it is never written in the repository.
import { EmailAlertChannel } from 'checkly/constructs'

const address = process.env.ALERT_EMAIL
if (!address) {
  throw new Error('Set ALERT_EMAIL to deploy the checks.')
}

export const email = new EmailAlertChannel('preview-email', {
  address,
  sendFailure: true,
  sendRecovery: true,
})
