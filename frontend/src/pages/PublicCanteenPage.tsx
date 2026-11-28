import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { mealvoteApi } from '../services/mealvoteApi';
import MealVoteLogo from '../components/MealVoteLogo';
import type { DailyMenu, Page, PublicCanteen } from '../types/api';
import { getErrorMessage } from '../utils/errors';
import { displayDate, displayDateTime } from '../utils/format';
import { Badge, Card, Notice, Spinner } from '../components/ui';

export default function PublicCanteenPage() {
  const { canteenId } = useParams();
  const id = Number(canteenId);
  const [canteen, setCanteen] = useState<PublicCanteen | null>(null);
  const [menus, setMenus] = useState<Page<DailyMenu> | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    if (!Number.isInteger(id) || id < 1) { setError('This canteen link is invalid.'); setLoading(false); return; }
    Promise.all([mealvoteApi.publicCanteen(id), mealvoteApi.publicMenus(id)])
      .then(([place, menuPage]) => { if (active) { setCanteen(place); setMenus(menuPage); } })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [id]);

  if (loading) return <main className="min-h-screen bg-cream px-5 py-12"><Spinner label="Loading canteen…" /></main>;
  if (error || !canteen) return <main className="mx-auto min-h-screen max-w-3xl bg-cream px-5 py-12"><Link to="/" aria-label="MealVote home"><MealVoteLogo /></Link><div className="mt-8"><Notice>{error || 'Canteen not found.'}</Notice></div></main>;

  const target = `/app/customer?canteen=${canteen.id}`;
  return <main className="min-h-screen bg-cream text-ink">
    <header className="mx-auto flex max-w-5xl items-center justify-between px-5 py-5"><Link to="/" aria-label="MealVote home"><MealVoteLogo /></Link><Link to={`/login?next=${encodeURIComponent(target)}`} className="rounded-xl bg-leaf px-4 py-2.5 text-sm font-semibold text-white transition duration-200 hover:bg-[#14532d] focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2">Sign in to vote</Link></header>
    <div className="mx-auto max-w-5xl space-y-7 px-5 pb-16 pt-5">
      <Card><div className="flex flex-wrap items-start justify-between gap-4"><div><Badge tone="green">Active canteen</Badge><h1 className="mt-3 text-3xl font-semibold tracking-tight">{canteen.name}</h1><p className="mt-2 text-sm text-stone-600">{canteen.description || 'Serving the local community.'}</p><p className="mt-3 text-sm text-stone-500">{canteen.address} · {canteen.contact_number}</p></div><Link to={`/login?next=${encodeURIComponent(target)}`} className="rounded-xl bg-leaf px-5 py-3 text-sm font-semibold text-white">Sign in to vote</Link></div></Card>
      <section><h2 className="mb-4 text-xl font-semibold">Published menus</h2>{menus?.results.length ? <div className="grid gap-4 md:grid-cols-2">{menus.results.map((menu) => <Card key={menu.id}><div className="flex items-center justify-between gap-3"><h3 className="font-semibold">{displayDate(menu.menu_date)}</h3><Badge tone={menu.status === 'open' ? 'green' : 'neutral'}>{menu.status === 'open' ? 'Voting open' : 'Voting closed'}</Badge></div><p className="mt-1 text-xs text-stone-500">Voting deadline: {displayDateTime(menu.voting_deadline)}</p><ol className="mt-4 space-y-2">{menu.options.map((option) => <li key={option.id} className="rounded-lg bg-stone-50 px-3 py-2 text-sm">{option.dish_name}</li>)}</ol><Link className="mt-4 inline-block text-sm font-semibold text-leaf hover:underline" to={`/login?next=${encodeURIComponent(target)}`}>Sign in to choose a dish →</Link></Card>)}</div> : <Card><p className="text-sm text-stone-500">No published menus are available right now.</p></Card>}</section>
      <p className="text-center text-xs text-stone-400">Scan this canteen’s QR code to return to this page.</p>
    </div>
  </main>;
}
