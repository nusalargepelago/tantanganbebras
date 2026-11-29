import { i18n } from '@/app/i18n'

export function fmtDwellMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return '—'
  const seconds = ms / 1000
  return i18n.global.t('insights.seconds', {
    n: seconds < 10 ? seconds.toFixed(1) : Math.round(seconds),
  })
}

export function fmtPctValue(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return i18n.global.t('insights.percent', { n: value })
}
