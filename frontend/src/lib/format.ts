import type { Budget } from '../types'

export function titleCase(value: string): string {
  return value
    .split(' ')
    .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : part))
    .join(' ')
}

export function budgetLabel(budget: Budget): string {
  if (budget === 'low') return 'Low budget'
  if (budget === 'high') return 'High budget'
  return 'Medium budget'
}
