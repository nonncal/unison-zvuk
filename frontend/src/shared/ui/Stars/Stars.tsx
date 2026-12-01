import { Star } from 'lucide-react'
import './stars.css'
export function StarRating({
  value,
  label,
  onChange,
  disabled = false,
}: {
  value: number | null | undefined
  label: string
  onChange: (stars: number) => void
  disabled?: boolean
}) {
  return (
    <div className="stars" role="radiogroup" aria-label={label}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} из 5`}
          className={(value ?? 0) >= n ? 'on' : ''}
          disabled={disabled}
          onClick={() => onChange(n)}
        >
          <Star size={22} />
        </button>
      ))}
    </div>
  )
}
export function RatingBadge({ total, count }: { total: number; count: number }) {
  if (!count) return null
  return (
    <span className="rating-badge" title={`${count} оценок`}>
      <Star size={12} />
      {(total / count).toFixed(1)}
      <small>{count}</small>
    </span>
  )
}
