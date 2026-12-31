const whole = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 })

export const rupees = (value) => `₹${whole.format(Math.round(value))}`

export function shortRupees(value) {
  if (value >= 1e5) return `₹${+(value / 1e5).toFixed(1)}L`
  if (value >= 1e3) return `₹${+(value / 1e3).toFixed(1)}K`
  return `₹${Math.round(value)}`
}

const asDate = (iso) => new Date(`${iso.length === 7 ? `${iso}-01` : iso}T00:00:00`)
export const monthName = (iso) => asDate(iso).toLocaleDateString('en-IN', { month: 'long' })
export const monthYear = (iso) => asDate(iso).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })
export const dayMonth = (iso) => asDate(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })

export function daysAway(days) {
  if (days < 0) return `${-days} day${days === -1 ? '' : 's'} late`
  if (days === 0) return 'Today'
  if (days === 1) return 'Tomorrow'
  return `In ${days} days`
}
