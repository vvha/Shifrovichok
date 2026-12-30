import icon from "./assets/icon.png";
import mascot from "./assets/mascot.webp";

export function Mascot({ className }: { className: string }) {
  return <img className={className} src={mascot} width={465} height={532} alt="Маскот Шифровичка: жёлтый замочек в очках" />;
}

/** compact - в узком боковом меню на компьютере остаётся только значок. */
export function Wordmark({ className = "", compact = false }: { className?: string; compact?: boolean }) {
  return (
    <p className={`flex items-center gap-2 font-display text-lg font-extrabold ${className}`}>
      <img className={`size-11 ${compact ? "lg:size-16" : ""}`} src={icon} width={64} height={64} alt="" />
      <span className={compact ? "lg:sr-only" : ""}>Шифровичок</span>
    </p>
  );
}
