// The provisional logo: a terracotta bowl with steam. Also Sazi's avatar in the chat.

/** The bowl with steam, decorative: whoever uses it says what it stands for. */
export function Bowl({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" aria-hidden="true">
      <path d="M4 15h20a10 10 0 0 1-20 0z" fill="var(--clay)" />
      <path
        d="M9 11c0-3 3-3 3-6M14 11c0-3 3-3 3-6M19 11c0-3 3-3 3-6"
        stroke="var(--clay-dark)"
        strokeWidth="1.8"
        fill="none"
        strokeLinecap="round"
      />
    </svg>
  )
}

/** The bowl next to «Grupo Sazón». */
export function Logo() {
  return (
    <span className="logo">
      <Bowl size={28} /> Grupo Sazón
    </span>
  )
}
