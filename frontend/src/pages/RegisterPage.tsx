import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AuthFrame } from './LoginPage';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../utils/errors';
import { Button, Field, Notice } from '../components/ui';

export default function RegisterPage() {
  const { signUp } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: '', email: '', password: '', password_confirm: '' });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [busy, setBusy] = useState(false);

  function change(field: keyof typeof form, value: string) { setForm((current) => ({ ...current, [field]: value })); }
  async function submit(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true);
    try { await signUp(form); setSuccess(true); window.setTimeout(() => navigate('/login', { replace: true }), 900); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  return <AuthFrame title="Create your account" subtitle="Customer registration gives you access to canteen menus and voting.">
    <form onSubmit={submit} className="space-y-4">
      {error && <Notice>{error}</Notice>}
      {success && <Notice tone="success">Account created. Redirecting to sign in…</Notice>}
      <Field label="Full name" autoComplete="name" required maxLength={180} value={form.full_name} onChange={(e) => change('full_name', e.target.value)} />
      <Field label="Email address" type="email" autoComplete="email" required value={form.email} onChange={(e) => change('email', e.target.value)} />
      <Field label="Password" type="password" autoComplete="new-password" required minLength={8} value={form.password} onChange={(e) => change('password', e.target.value)} />
      <Field label="Confirm password" type="password" autoComplete="new-password" required value={form.password_confirm} onChange={(e) => change('password_confirm', e.target.value)} />
      <Button type="submit" className="w-full" disabled={busy || success}>{busy ? 'Creating account…' : 'Create customer account'}</Button>
    </form>
    <p className="mt-5 text-center text-sm text-stone-600">Already registered? <Link className="font-semibold text-leaf hover:underline" to="/login">Sign in</Link></p>
  </AuthFrame>;
}
