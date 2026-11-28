import { Link, NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { Button } from '../components/ui';

export default function AppLayout() {
  const { user, signOut } = useAuth();
  const home = user?.role === 'customer' ? '/app/customer' : user?.role === 'chef' ? '/app/chef' : user?.role === 'platform_admin' ? '/app/admin' : '/app/owner';
  const title = user?.role === 'platform_admin' ? 'Platform admin' : user?.role === 'canteen_owner' ? 'Canteen owner' : user?.role === 'chef' ? 'Kitchen team' : 'Customer';
  return <div className="min-h-screen bg-cream text-ink">
    <header className="sticky top-0 z-20 border-b border-stone-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
        <Link to={home} className="flex items-center gap-2.5" aria-label="MealVote dashboard">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-leaf font-bold text-white">M</span>
          <span className="font-semibold tracking-tight">MealVote</span>
          <span className="hidden rounded-full bg-stone-100 px-2.5 py-1 text-xs text-stone-600 sm:inline">{title}</span>
        </Link>
        <div className="flex items-center gap-3">
          <div className="hidden text-right sm:block"><p className="text-sm font-medium">{user?.full_name}</p><p className="text-xs capitalize text-stone-500">{user?.role.replace('_', ' ')}</p></div>
          <Button variant="secondary" onClick={() => void signOut()} className="min-h-9 px-3">Sign out</Button>
        </div>
      </div>
      <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-4 pb-2 sm:px-6 lg:px-8" aria-label="Main navigation">
        <NavLink to={home} className={({ isActive }) => `whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium ${isActive ? 'bg-[#edf4e9] text-leaf' : 'text-stone-600 hover:bg-stone-100'}`}>Overview</NavLink>
      </nav>
    </header>
    <main className="mx-auto max-w-7xl px-4 py-7 sm:px-6 sm:py-9 lg:px-8"><Outlet /></main>
    <footer className="mx-auto max-w-7xl px-4 pb-8 text-xs text-stone-400 sm:px-6 lg:px-8">MealVote · Plan meals with your community</footer>
  </div>;
}
