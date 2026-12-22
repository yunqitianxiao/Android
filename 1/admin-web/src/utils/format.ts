/** 时间与格式化工具 */

/** ISO 8601 → YYYY-MM-DD HH:mm */
export function formatDateTime(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** 百分比展示：null/undefined → '—'（严禁把 null 当 0） */
export function formatPercent(v?: number | null): string {
  if (v === null || v === undefined) return '—'
  return `${(v * 100).toFixed(1)}%`
}

/** 权重展示 0.25 → 25% */
export function formatWeight(v: number): string {
  return `${Math.round(v * 100)}%`
}
