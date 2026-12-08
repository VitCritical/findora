interface LogoProps {
  showSubtitle?: boolean;
  size?: "sm" | "md";
}

export function Logo({ showSubtitle = false, size = "md" }: LogoProps) {
  const boxClass = size === "sm" ? "w-8 h-8 rounded-lg" : "w-9 h-9 rounded-xl";
  const iconClass = size === "sm" ? "w-5 h-5" : "w-6 h-6";

  return (
    <div className="inline-flex items-center gap-2.5">
      <div
        className={`${boxClass} bg-zinc-900 border border-amber-500/30 flex items-center justify-center shrink-0 shadow-sm`}
      >
        <svg
          viewBox="0 0 64 64"
          fill="none"
          className={iconClass}
          aria-hidden="true"
        >
          <circle cx="28" cy="27" r="14" stroke="#FBBF24" strokeWidth="4.5" />
          <path d="M28 19.5L32.5 27L28 34.5L23.5 27L28 19.5Z" fill="#F59E0B" />
          <circle cx="28" cy="27" r="2" fill="#09090B" />
          <path
            d="M38.5 37.5L49 48"
            stroke="#FBBF24"
            strokeWidth="5"
            strokeLinecap="round"
          />
        </svg>
      </div>
      <div className="flex items-baseline gap-2">
        <span className="font-semibold tracking-tight text-zinc-100 text-base">
          Fin<span className="text-amber-400">Dora</span>
        </span>
        {showSubtitle && (
          <span className="text-zinc-500 font-normal text-xs hidden sm:inline">
            Lost &amp; Found Detective
          </span>
        )}
      </div>
    </div>
  );
}

