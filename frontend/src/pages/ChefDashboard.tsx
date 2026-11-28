import { useEffect, useState } from 'react';
import { mealvoteApi } from '../services/mealvoteApi';
import type { Canteen, DailyMenu, MealFeedback, Page, VoteResults } from '../types/api';
import { getErrorMessage } from '../utils/errors';
import { displayDate, displayDateTime, nextPageNumber } from '../utils/format';
import { Badge, Button, Card, Field, Notice, SectionHeading, SelectField, Spinner } from '../components/ui';
import CanteenAnalyticsPanel from '../components/CanteenAnalyticsPanel';

export default function ChefDashboard() {
  const [canteensPage, setCanteensPage] = useState<Page<Canteen> | null>(null);
  const [canteenPageNumber, setCanteenPageNumber] = useState(1);
  const [selected, setSelected] = useState('');
  const [results, setResults] = useState<Page<VoteResults> | null>(null);
  const [menus, setMenus] = useState<Page<DailyMenu> | null>(null);
  const [menuPageNumber, setMenuPageNumber] = useState(1);
  const [feedback, setFeedback] = useState<Page<MealFeedback> | null>(null);
  const [feedbackPageNumber, setFeedbackPageNumber] = useState(1);
  const [date, setDate] = useState('');
  const [rating, setRating] = useState('');
  const [resultPage, setResultPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    mealvoteApi.listCanteens({ page: canteenPageNumber })
      .then((page) => { if (active) { setCanteensPage(page); setSelected((current) => page.results.some((canteen) => String(canteen.id) === current) ? current : String(page.results[0]?.id ?? '')); } })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [canteenPageNumber]);

  async function loadResults(page = 1) {
    setBusy(true); setError('');
    try { setResults(await mealvoteApi.chefResults({ date: date || undefined, canteen_id: selected ? Number(selected) : undefined, page })); setResultPage(page); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  async function loadWorkspace(menuPageNo = 1, feedbackPageNo = 1) {
    if (!selected) return;
    setBusy(true); setError('');
    try {
      const [menuResponse, feedbackResponse] = await Promise.all([
        mealvoteApi.listMenus(Number(selected), { date: date || undefined, page: menuPageNo }),
        mealvoteApi.canteenFeedback(Number(selected), { date: date || undefined, rating: rating ? Number(rating) : undefined, page: feedbackPageNo }),
      ]);
      setMenus({ ...menuResponse, results: menuResponse.results.filter((menu) => menu.status !== 'draft') }); setMenuPageNumber(menuPageNo); setFeedback(feedbackResponse); setFeedbackPageNumber(feedbackPageNo);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  const canteens = canteensPage?.results ?? [];
  const selectedCanteen = canteens.find((item) => String(item.id) === selected);
  return <div className="space-y-7">
    <div><p className="text-sm font-semibold text-leaf">Kitchen workspace</p><h1 className="mt-1 text-3xl font-semibold tracking-tight">Meal results & feedback</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">Review published menus, customer demand, and meal feedback for canteens assigned to you.</p></div>
    {error && <Notice>{error}</Notice>}
    <Card>
      <SectionHeading title="Assigned canteens" description="The API limits this list to your active chef assignments." />
      {loading ? <Spinner /> : canteens.length ? <><div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{canteens.map((canteen) => <button type="button" key={canteen.id} onClick={() => setSelected(String(canteen.id))} aria-pressed={selected === String(canteen.id)} className={`rounded-xl border p-4 text-left transition duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 ${selected === String(canteen.id) ? 'border-leaf bg-[#dcfce7]' : 'border-stone-200 hover:border-leaf/40'}`}><span className="block font-semibold">{canteen.name}</span><span className="mt-1 block text-sm text-stone-500">{canteen.address}</span></button>)}</div><Pagination page={canteensPage!} current={canteenPageNumber} onChange={setCanteenPageNumber} /></> : <p className="py-6 text-sm text-stone-500">No canteens are currently assigned to your account.</p>}
    </Card>
    {selected && <>
      <Card>
        <SectionHeading title="Menu results" description="Aggregate totals only. Individual customer votes are never shown." />
        <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto]"><Field label="Menu date" type="date" value={date} onChange={(e) => setDate(e.target.value)} /><SelectField label="Canteen" value={selected} onChange={(e) => { setSelected(e.target.value); setMenus(null); setFeedback(null); setResults(null); }}>{canteens.map((canteen) => <option key={canteen.id} value={canteen.id}>{canteen.name}</option>)}</SelectField><Button onClick={() => void loadResults(1)} disabled={busy} className="self-end">Apply filters</Button></div>
        {results?.results.length ? <>
          <div className="space-y-3">{results.results.map((result) => <ResultCard key={result.menu_id} result={result} />)}</div>
          <Pagination page={results} current={resultPage} onChange={(next) => void loadResults(next)} />
        </> : results ? <p className="py-5 text-sm text-stone-500">No published results match these filters.</p> : <p className="py-5 text-sm text-stone-500">Select filters and load menu results.</p>}
      </Card>
      <Card>
        <SectionHeading title={`${selectedCanteen?.name ?? 'Canteen'} · menus and feedback`} description="Open published menu details and load feedback for the same date filter." action={<Button variant="secondary" onClick={() => void loadWorkspace()} disabled={busy}>Load workspace</Button>} />
        {menus?.results.length ? <><div className="space-y-3">{menus.results.map((menu) => <div key={menu.id} className="rounded-xl border border-stone-200 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><strong>{displayDate(menu.menu_date)}</strong><Badge tone={menu.status === 'open' ? 'green' : 'neutral'}>{menu.status}</Badge></div><p className="mt-1 text-xs text-stone-500">Voting deadline {displayDateTime(menu.voting_deadline)}</p><div className="mt-3 flex flex-wrap gap-2">{menu.options.map((option) => <span key={option.id} className="rounded-lg bg-stone-100 px-2.5 py-1.5 text-xs">{option.dish_name}</span>)}</div></div>)}</div><Pagination page={menus} current={menuPageNumber} onChange={(page) => void loadWorkspace(page, feedbackPageNumber)} /></> : menus && <p className="py-4 text-sm text-stone-500">No published menus for this date.</p>}
        {feedback && <div className="mt-5 border-t border-stone-200 pt-5"><div className="mb-3 flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">Customer meal feedback</h3><div className="flex items-center gap-2"><SelectField label="Rating" value={rating} onChange={(e) => setRating(e.target.value)} className="min-w-32"><option value="">All</option>{[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{value} / 5</option>)}</SelectField><Button variant="secondary" onClick={() => void loadWorkspace()} disabled={busy}>Refresh</Button></div></div>
          {feedback.results.length ? <><div className="space-y-3">{feedback.results.map((item) => <article key={item.id} className="rounded-xl bg-stone-50 p-4"><div className="flex justify-between gap-3"><strong className="text-sm">{item.dish_name}</strong><Badge tone="green">{item.rating}/5</Badge></div><p className="mt-1 text-xs text-stone-500">{displayDate(item.meal_date)}</p><p className="mt-3 text-sm leading-6 text-stone-700">{item.comment || 'No written comment.'}</p></article>)}</div><Pagination page={feedback} current={feedbackPageNumber} onChange={(page) => void loadWorkspace(menuPageNumber, page)} /></> : <p className="py-4 text-sm text-stone-500">No feedback matches the selected filters.</p>}
          <p className="mt-3 text-xs text-stone-400">Feedback is shown without customer identities.</p>
        </div>}
      </Card>
      <CanteenAnalyticsPanel canteenId={Number(selected)} />
    </>}
  </div>;
}

function ResultCard({ result }: { result: VoteResults }) {
  return <article className="rounded-xl border border-stone-200 p-4 sm:p-5">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="font-semibold">{result.canteen_name} · {displayDate(result.menu_date)}</h3><p className="mt-1 text-xs text-stone-500">Voting deadline {displayDateTime(result.voting_deadline)}</p></div><div className="flex gap-2"><Badge>{result.menu_status} menu</Badge><Badge tone={result.voting_status === 'open' ? 'green' : 'neutral'}>voting {result.voting_status}</Badge></div></div>
    <div className="mt-4 flex flex-wrap items-center gap-3"><span className="text-sm"><strong>{result.total_vote_count}</strong> total votes</span><Badge tone={result.winner_status === 'winner' ? 'green' : result.winner_status === 'tie' ? 'amber' : 'neutral'}>{result.winner_status.replace('_', ' ')}</Badge></div>
    <div className="mt-4 grid gap-2 sm:grid-cols-2">{result.options.map((option) => <div key={option.option_id} className="flex items-center justify-between gap-3 rounded-lg bg-stone-50 px-3 py-2.5 text-sm"><span>{option.dish_name}{result.winning_options.some((winner) => winner.option_id === option.option_id) && result.winner_status !== 'no_votes' && <span className="ml-2 text-xs font-semibold text-leaf">{result.winner_status === 'tie' ? 'Tied' : 'Winner'}</span>}</span><strong className="tabular-nums">{option.vote_count}</strong></div>)}</div>
  </article>;
}

function Pagination<T>({ page, current, onChange }: { page: Page<T>; current: number; onChange: (next: number) => void }) {
  const previous = nextPageNumber(page.previous); const next = nextPageNumber(page.next);
  return <div className="mt-4 flex items-center justify-between border-t border-stone-100 pt-4 text-xs text-stone-500"><span>{page.count} menus · page {current}</span><span className="flex gap-2"><Button variant="secondary" disabled={!previous} onClick={() => previous && onChange(previous)}>Previous</Button><Button variant="secondary" disabled={!next} onClick={() => next && onChange(next)}>Next</Button></span></div>;
}
