/** Значки в одной манере с маскотом: толстая скруглённая линия. */
const PATHS = {
  sub: "M7 10.5V8a5 5 0 0 1 10 0v2.500M6 10.5h12a2 2 0 0 1 2 2V19a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-6.500a2 2 0 0 1 2-2ZM12 15v2",
  devices: "M9 2.500h6a2 2 0 0 1 2 2v15a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2v-15a2 2 0 0 1 2-2ZM11 18.500h2",
  payments: "M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM3 10h18M7 15h3",
  referral: "M4 11h16v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2ZM3 7h18v4H3ZM12 7v14M12 7c-1-6-8-4-5-1 1 1 3 1 5 1Zm0 0c1-6 8-4 5-1-1 1-3 1-5 1Z",
  account: "M12 12a4.500 4.500 0 1 0 0-9 4.500 4.500 0 0 0 0 9ZM4 21c.8-4 4-6 8-6s7.200 2 8 6",
  done: "M4 12.500 9.500 18 20 6.500",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, className = "size-6" }: { name: IconName; className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
