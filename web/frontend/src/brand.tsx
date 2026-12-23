import icon from "./assets/icon.png";
import mascot from "./assets/mascot.webp";

export function Mascot({ className }: { className: string }) {
  return <img className={className} src={mascot} width={465} height={532} alt="Маскот Шифровичка: жёлтый замочек в очках" />;
}

export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <p className={`flex items-center gap-2 font-display text-lg font-extrabold ${className}`}>
      <img className="size-11" src={icon} width={44} height={44} alt="" />
      Шифровичок
    </p>
  );
}
