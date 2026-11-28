import { useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../utils/errors';
import { Button, Card, Field, Notice, Spinner } from '../components/ui';
import MealVoteLogo from '../components/MealVoteLogo';

export default function LoginPage() {
  const { user, loading, signIn } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const requestedNext = searchParams.get('next');
  const nextPath = requestedNext?.startsWith('/app/customer?canteen=') && !requestedNext.startsWith('//') ? requestedNext : '/app';
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  if (loading) return <Spinner />;
  if (user) return <Navigate to={nextPath} replace />;

  async function submit(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true);
    try { await signIn(email, password); navigate(nextPath, { replace: true }); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  return <AuthFrame title="Welcome back" subtitle="Sign in to continue to your MealVote workspace.">
    <form onSubmit={submit} className="space-y-4">
      {error && <Notice>{error}</Notice>}
      <Field label="Email address" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
      <Field label="Password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
      <Button type="submit" disabled={busy} className="w-full">{busy ? 'Signing in…' : 'Sign in'}</Button>
    </form>
    <p className="mt-5 text-center text-sm text-stone-600">New to MealVote? <Link className="font-semibold text-leaf hover:underline" to="/register">Create a customer account</Link></p>
  </AuthFrame>;
}

export function AuthFrame({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return <main className="grid min-h-screen place-items-center bg-cream px-4 py-10">
    <Card className="w-full max-w-md p-7 sm:p-9">
      <Link to="/" className="mb-8 inline-flex rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2" aria-label="MealVote home"><MealVoteLogo /></Link>
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1><p className="mb-6 mt-2 text-sm leading-6 text-stone-500">{subtitle}</p>
      {children}
    </Card>
  </main>;
}
