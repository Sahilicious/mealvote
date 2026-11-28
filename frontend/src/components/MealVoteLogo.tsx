type MealVoteLogoProps = {
  variant?: 'wordmark' | 'icon';
  className?: string;
};

export default function MealVoteLogo({ variant = 'wordmark', className = '' }: MealVoteLogoProps) {
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <svg
        aria-hidden="true"
        focusable="false"
        viewBox="0 0 48 48"
        className="h-10 w-10 shrink-0"
        fill="none"
      >
        <circle cx="24" cy="24" r="21" fill="#166534" />
        <circle cx="24" cy="24" r="14.5" stroke="white" strokeWidth="2" opacity="0.92" />
        <circle cx="24" cy="24" r="9.5" stroke="white" strokeWidth="1.5" opacity="0.45" />
        <path d="m18.5 24.2 3.7 3.7 8-9" stroke="#22C55E" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="36.5" cy="11.5" r="3.5" fill="#22C55E" />
      </svg>
      {variant === 'wordmark' && <span className="text-lg font-bold tracking-tight text-ink">Meal<span className="text-leaf">Vote</span></span>}
    </span>
  );
}
