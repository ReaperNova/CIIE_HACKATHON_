// The product runs on India time, whatever the device is set to. India has no daylight saving.
const IST_OFFSET_MINUTES = 330

const formatter = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  day: 'numeric',
  month: 'short',
  hour: 'numeric',
  minute: '2-digit',
  hour12: true,
})

export const formatTime = (iso: string) => formatter.format(new Date(iso))

/** Value for a datetime-local input, in India time. */
export const toInputTime = (date: Date) =>
  new Date(date.getTime() + IST_OFFSET_MINUTES * 60_000).toISOString().slice(0, 16)

/** Read a datetime-local input as India time. */
export const fromInputTime = (value: string) => `${value}:00+05:30`
