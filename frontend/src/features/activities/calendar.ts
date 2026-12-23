import type { Activity } from '@/types/api'

/** An activity with no end is put in a calendar as one hour long (the owners' ticket, 31 Oct 2026). */
const DEFAULT_LENGTH_MS = 60 * 60 * 1000

/** `20261105T160000Z`: the UTC form both Google Calendar and iCalendar read. */
function utcStamp(date: Date): string {
  return date.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')
}

function span(activity: Activity): { start: Date; end: Date } | null {
  if (!activity.starts_at) return null
  const start = new Date(activity.starts_at)
  const end = activity.ends_at
    ? new Date(activity.ends_at)
    : new Date(start.getTime() + DEFAULT_LENGTH_MS)
  return { start, end }
}

/** Google Calendar's own "add event" page, filled in; nothing is sent until the visitor saves it. */
/**
 * What only someone who signed up is given (15 Dec 2026): the session's link
 * becomes the event's place, and both links lead its description.
 */
export interface PrivateLinks {
  meeting?: string | null
  feedback?: string | null
}

function describe(activity: Activity, pageUrl: string, links?: PrivateLinks): string {
  return [links?.meeting, activity.summary, links?.feedback, pageUrl].filter(Boolean).join('\n\n')
}

export function googleCalendarHref(
  activity: Activity,
  pageUrl: string,
  links?: PrivateLinks,
): string | null {
  const when = span(activity)
  if (!when) return null
  const details = describe(activity, pageUrl, links)
  const params = new URLSearchParams({
    action: 'TEMPLATE',
    text: activity.title,
    dates: `${utcStamp(when.start)}/${utcStamp(when.end)}`,
    details,
  })
  const where = links?.meeting ?? activity.location
  if (where) params.set('location', where)
  return `https://calendar.google.com/calendar/render?${params.toString()}`
}

/**
 * Outlook on the web / Office 365's own compose page, filled in. Times are
 * sent as UTC ISO strings, which Outlook shows in the visitor's own zone --
 * so an activity in Beirut appears at its Beirut time to someone there.
 */
export function outlookCalendarHref(
  activity: Activity,
  pageUrl: string,
  links?: PrivateLinks,
): string | null {
  const when = span(activity)
  if (!when) return null
  const params = new URLSearchParams({
    path: '/calendar/action/compose',
    rru: 'addevent',
    subject: activity.title,
    startdt: when.start.toISOString(),
    enddt: when.end.toISOString(),
    body: describe(activity, pageUrl, links),
  })
  const where = links?.meeting ?? activity.location
  if (where) params.set('location', where)
  return `https://outlook.office.com/calendar/0/deeplink/compose?${params.toString()}`
}

/** RFC 5545 text: backslash, semicolon, comma and newline escaped. */
function icsText(value: string): string {
  return value.replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n')
}

/**
 * The activity as an `.ics` file, built in the browser: Apple Calendar,
 * Outlook and most phones open it straight into their own calendar.
 */
export function icsFile(activity: Activity, pageUrl: string, links?: PrivateLinks): Blob | null {
  const when = span(activity)
  if (!when) return null
  const where = links?.meeting ?? activity.location
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Janoubona//Activities//EN',
    'CALSCALE:GREGORIAN',
    'BEGIN:VEVENT',
    `UID:${activity.id}@janoubona`,
    `DTSTAMP:${utcStamp(new Date())}`,
    `DTSTART:${utcStamp(when.start)}`,
    `DTEND:${utcStamp(when.end)}`,
    `SUMMARY:${icsText(activity.title)}`,
    `DESCRIPTION:${icsText(describe(activity, pageUrl, links))}`,
    `URL:${pageUrl}`,
    ...(where ? [`LOCATION:${icsText(where)}`] : []),
    'END:VEVENT',
    'END:VCALENDAR',
  ]
  return new Blob([lines.join('\r\n') + '\r\n'], { type: 'text/calendar;charset=utf-8' })
}

/** Hands the `.ics` file to the browser as a download. */
export function downloadIcs(activity: Activity, pageUrl: string, links?: PrivateLinks): void {
  const blob = icsFile(activity, pageUrl, links)
  if (!blob) return
  const href = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = href
  link.download = `${activity.slug}.ics`
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(href), 1000)
}
