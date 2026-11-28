import { Link, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import AppLayout from './layouts/AppLayout';
import { ProtectedRoute, RoleHome } from './components/ProtectedRoute';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import CustomerDashboard from './pages/CustomerDashboard';
import OwnerDashboard from './pages/OwnerDashboard';
import ChefDashboard from './pages/ChefDashboard';
import PublicCanteenPage from './pages/PublicCanteenPage';
import MealVoteLogo from './components/MealVoteLogo';
import type { ReactNode } from 'react';

function RequireRole({ roles, children }: { roles: Array<'platform_admin' | 'canteen_owner' | 'chef' | 'customer'>; children: ReactNode }) {
  const { user } = useAuth();
  return user && roles.includes(user.role) ? children : <Navigate to="/app" replace />;
}

function LandingPage() {
  const { user } = useAuth();
  return <main className="min-h-screen bg-cream text-ink">
    <header className="mx-auto flex max-w-7xl items-center justify-between px-5 py-5 sm:px-8">
      <Link to="/" className="rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2" aria-label="MealVote home"><MealVoteLogo /></Link>
      <div className="flex items-center gap-2">{user ? <Link to="/app" className="rounded-xl bg-leaf px-4 py-2.5 text-sm font-semibold text-white">Open workspace</Link> : <><Link to="/login" className="rounded-xl px-4 py-2.5 text-sm font-semibold text-ink hover:bg-white">Sign in</Link><Link to="/register" className="rounded-xl bg-leaf px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#14532d]">Create account</Link></>}</div>
    </header>
    <section className="mx-auto grid max-w-7xl items-center gap-10 px-5 pb-16 pt-10 sm:px-8 lg:grid-cols-[1fr_0.8fr] lg:py-24">
      <div><div className="inline-flex items-center gap-2 rounded-full border border-leaf/15 bg-white px-3 py-1.5 text-xs font-semibold uppercase tracking-wider text-leaf"><span className="h-2 w-2 rounded-full bg-leaf" /> Meal planning with your community</div>
        <h1 className="mt-6 max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">Serve what people want. <span className="text-leaf">Plan with confidence.</span></h1>
        <p className="mt-5 max-w-xl text-base leading-7 text-stone-600 sm:text-lg">MealVote helps canteens share tomorrow’s menu, hear from diners, and make decisions with clear demand and feedback.</p>
        <div className="mt-8 flex flex-wrap gap-3"><Link to={user ? '/app' : '/register'} className="rounded-xl bg-leaf px-5 py-3 text-sm font-semibold text-white hover:bg-[#14532d]">{user ? 'Go to workspace' : 'Get started'}</Link>{!user && <Link to="/login" className="rounded-xl border border-stone-300 bg-white px-5 py-3 text-sm font-semibold hover:border-leaf/50">Sign in</Link>}</div>
      </div>
      <div className="card-enter rounded-3xl border border-stone-200 bg-white p-6 shadow-sm sm:p-8">
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-leaf">One simple routine</p>
        <div className="mt-6 space-y-5">{[['01', 'Publish four options', 'The canteen shares a menu for an upcoming meal.'], ['02', 'Let customers vote', 'Each customer chooses one option and can update before the deadline.'], ['03', 'Plan from real feedback', 'Teams review totals, winners, ties, and meal ratings.']].map(([number, title, text]) => <div key={number} className="flex gap-4"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-[#dcfce7] text-xs font-bold text-leaf">{number}</span><div><h2 className="font-semibold">{title}</h2><p className="mt-1 text-sm leading-6 text-stone-500">{text}</p></div></div>)}</div>
        <div className="mt-7 rounded-2xl bg-stone-50 p-4 text-sm leading-6 text-stone-600">Customer identities stay private in feedback and vote results are shown only when the API permits them.</div>
      </div>
    </section>
    <footer className="mx-auto max-w-7xl border-t border-stone-200 px-5 py-6 text-xs text-stone-400 sm:px-8">MealVote · Better meal planning starts by listening.</footer>
  </main>;
}

export default function App() {
  return <AuthProvider><Routes>
    <Route path="/" element={<LandingPage />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/register" element={<RegisterPage />} />
    <Route path="/canteens/:canteenId" element={<PublicCanteenPage />} />
    <Route element={<ProtectedRoute />}>
      <Route element={<AppLayout />}>
        <Route path="/app" element={<RoleHome />} />
        <Route path="/app/customer" element={<RequireRole roles={['customer']}><CustomerDashboard /></RequireRole>} />
        <Route path="/app/owner" element={<RequireRole roles={['canteen_owner']}><OwnerDashboard /></RequireRole>} />
        <Route path="/app/chef" element={<RequireRole roles={['chef']}><ChefDashboard /></RequireRole>} />
        <Route path="/app/admin" element={<RequireRole roles={['platform_admin']}><OwnerDashboard isAdmin /></RequireRole>} />
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></AuthProvider>;
}
