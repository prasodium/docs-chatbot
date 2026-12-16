// The Docs ChatBot logo (same artwork as assets/logo.svg) and small UI icons.
export function Logo({ size = 32 }) {
  return <img src="/logo.svg" width={size} height={size} alt="Docs ChatBot" className="logo" />;
}

const stroke = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" };

export function PlusIcon() {
  return <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" {...stroke}><path d="M12 5v14M5 12h14" /></svg>;
}

export function SendIcon() {
  return <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" {...stroke}><path d="M12 19V5M5 12l7-7 7 7" /></svg>;
}

export function UploadIcon() {
  return <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" {...stroke}><path d="M12 16V4M6 10l6-6 6 6M4 20h16" /></svg>;
}

export function RefreshIcon() {
  return <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" {...stroke}><path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7" /></svg>;
}
