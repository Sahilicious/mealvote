import type { ReactNode } from 'react';

export function Button({ children, className = '', variant = 'primary', ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'danger' }) {
  const variants = {
    primary: 'bg-leaf text-white hover:bg-[#14532d] hover:shadow-sm active:translate-y-px disabled:bg-leaf/45',
    secondary: 'border border-stone-300 bg-white text-ink hover:border-leaf/50 hover:bg-stone-50 disabled:opacity-50',
    danger: 'border border-rose-200 bg-white text-rose-700 hover:bg-rose-50',
  };
  return <button {...props} className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition duration-200 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 disabled:cursor-not-allowed ${variants[variant]} ${className}`}>{children}</button>;
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`card-enter rounded-2xl border border-stone-200 bg-white p-5 shadow-sm sm:p-6 ${className}`}>{children}</section>;
}

export function Field({ label, className = '', ...props }: React.InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return <label className={`block text-sm font-medium text-ink ${className}`}>
    <span className="mb-1.5 block">{label}</span>
    <input {...props} className="min-h-11 w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2.5 text-sm text-ink outline-none transition duration-200 placeholder:text-stone-400 focus:border-leaf focus:ring-2 focus:ring-accent/20" />
  </label>;
}

export function SelectField({ label, children, className = '', ...props }: React.SelectHTMLAttributes<HTMLSelectElement> & { label: string; children: ReactNode }) {
  return <label className={`block text-sm font-medium text-ink ${className}`}>
    <span className="mb-1.5 block">{label}</span>
    <select {...props} className="min-h-11 w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2.5 text-sm outline-none transition duration-200 focus:border-leaf focus:ring-2 focus:ring-accent/20">{children}</select>
  </label>;
}

export function Notice({ children, tone = 'error' }: { children: ReactNode; tone?: 'error' | 'success' | 'info' }) {
  const tones = {
    error: 'border-rose-200 bg-rose-50 text-rose-800',
    success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    info: 'border-sky-200 bg-sky-50 text-sky-900',
  };
  return <div role={tone === 'error' ? 'alert' : 'status'} className={`${tone === 'success' ? 'success-confirmation' : ''} rounded-xl border px-4 py-3 text-sm leading-6 ${tones[tone]}`}>{children}</div>;
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return <div className="flex items-center gap-3 py-8 text-sm text-stone-600" role="status"><span className="h-5 w-5 animate-spin rounded-full border-2 border-stone-300 border-t-leaf" />{label}</div>;
}

export function SectionHeading({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
    <div><h2 className="text-xl font-semibold tracking-tight text-ink">{title}</h2>{description && <p className="mt-1 text-sm text-stone-500">{description}</p>}</div>
    {action}
  </div>;
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'green' | 'amber' | 'red' }) {
  const tones = { neutral: 'bg-stone-100 text-stone-700', green: 'bg-emerald-100 text-emerald-800', amber: 'bg-amber-100 text-amber-800', red: 'bg-rose-100 text-rose-800' };
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${tones[tone]}`}>{children}</span>;
}
