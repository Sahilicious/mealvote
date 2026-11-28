import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { mealvoteApi } from '../services/mealvoteApi';
import type { Canteen, DailyMenu, MealFeedback, Page, Vote, VoteResults } from '../types/api';
import { getErrorMessage, isNotFound } from '../utils/errors';
import { displayDate, displayDateTime, isPastDate, nextPageNumber } from '../utils/format';
import { Badge, Button, Card, Field, Notice, SectionHeading, Spinner } from '../components/ui';

export default function CustomerDashboard() {
  const [searchParams] = useSearchParams();
  const [canteens, setCanteens] = useState<Page<Canteen> | null>(null);
  const [selected, setSelected] = useState(() => searchParams.get('canteen') ?? '');
  const [query, setQuery] = useState('');
  const [appliedQuery, setAppliedQuery] = useState('');
  const [canteenPage, setCanteenPage] = useState(1);
  const [menuPage, setMenuPage] = useState(1);
  const [menuDate, setMenuDate] = useState('');
  const [menus, setMenus] = useState<Page<DailyMenu> | null>(null);
  const [loading, setLoading] = useState(true);
  const [menusLoading, setMenusLoading] = useState(false);
  const [error, setError] = useState('');
  const [menuError, setMenuError] = useState('');

  useEffect(() => {
    let active = true;
    setLoading(true); setError('');
    mealvoteApi.listCanteens({ search: appliedQuery || undefined, page: canteenPage })
      .then((response) => { if (active) { setCanteens(response); if (!selected && response.results[0]) setSelected(String(response.results[0].id)); } })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [appliedQuery, canteenPage]);

  useEffect(() => {
    if (!selected) { setMenus(null); return; }
    let active = true;
    setMenusLoading(true); setMenuError('');
    mealvoteApi.listMenus(Number(selected), { date: menuDate || undefined, page: menuPage })
      .then((response) => { if (active) setMenus(response); })
      .catch((requestError) => { if (active) setMenuError(getErrorMessage(requestError)); })
      .finally(() => { if (active) setMenusLoading(false); });
    return () => { active = false; };
  }, [selected, menuDate, menuPage]);

  function search(event: FormEvent) { event.preventDefault(); setCanteenPage(1); setSelected(''); setAppliedQuery(query.trim()); }
  const currentCanteen = canteens?.results.find((canteen) => String(canteen.id) === selected);

  return <div className="space-y-8">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><p className="text-sm font-semibold text-leaf">Customer workspace</p><h1 className="mt-1 text-3xl font-semibold tracking-tight">Choose what’s for lunch</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">Browse active canteens, choose a published meal, and help kitchens plan around real demand.</p></div>
      {currentCanteen && <Badge tone="green">Active canteen</Badge>}
    </div>

    <Card>
      <SectionHeading title="Find a canteen" description="Only active canteens are available to customers." />
      <form onSubmit={search} className="grid gap-3 sm:grid-cols-[1fr_auto]">
        <Field aria-label="Search canteens" label="Search by name" placeholder="For example, Main Campus Kitchen" value={query} onChange={(e) => setQuery(e.target.value)} />
        <Button type="submit" className="self-end">Search</Button>
      </form>
      {error && <div className="mt-4"><Notice>{error}</Notice></div>}
      {loading ? <Spinner label="Loading canteens…" /> : canteens?.results.length ? <>
        <div className="mt-5 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {canteens.results.map((canteen) => <button type="button" key={canteen.id} onClick={() => { setSelected(String(canteen.id)); setMenuPage(1); }} aria-pressed={selected === String(canteen.id)} className={`rounded-xl border p-4 text-left transition duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 ${selected === String(canteen.id) ? 'border-leaf bg-[#dcfce7] ring-2 ring-leaf/10' : 'border-stone-200 bg-white hover:border-leaf/40'}`}>
            <span className="flex items-start justify-between gap-3"><span className="font-semibold">{canteen.name}</span><span aria-hidden="true" className="text-leaf">{selected === String(canteen.id) ? '●' : '○'}</span></span>
            <span className="mt-2 block text-sm text-stone-600">{canteen.description || 'Serving the local community.'}</span>
            <span className="mt-3 block text-xs text-stone-500">{canteen.address}</span>
          </button>)}
        </div>
        <Pagination page={canteens} current={canteenPage} onChange={setCanteenPage} />
      </> : <p className="py-8 text-center text-sm text-stone-500">No active canteens match your search.</p>}
    </Card>

    {selected && <section>
      <SectionHeading title={currentCanteen?.name ?? 'Published menus'} description={currentCanteen?.contact_number ? `${currentCanteen.address} · ${currentCanteen.contact_number}` : 'Published menus for your selected canteen.'} />
      <div className="mb-5 flex flex-wrap items-end gap-3">
        <Field label="Menu date" type="date" value={menuDate} onChange={(e) => { setMenuPage(1); setMenuDate(e.target.value); }} className="max-w-xs" />
        {menuDate && <Button variant="secondary" onClick={() => setMenuDate('')}>Clear date</Button>}
      </div>
      {menuError && <Notice>{menuError}</Notice>}
      {menusLoading ? <Spinner label="Loading menus…" /> : menus?.results.length ? <div className="space-y-4">
        {menus.results.map((menu) => <CustomerMenuCard key={menu.id} menu={menu} />)}
        <Pagination page={menus} current={menuPage} onChange={setMenuPage} />
      </div> : !menuError ? <Card><p className="py-5 text-center text-sm text-stone-500">No published menus are available for this date.</p></Card> : null}
    </section>}
  </div>;
}

function CustomerMenuCard({ menu }: { menu: DailyMenu }) {
  const [vote, setVote] = useState<Vote | null>(null);
  const [results, setResults] = useState<VoteResults | null>(null);
  const [feedback, setFeedback] = useState<MealFeedback | null>(null);
  const [selection, setSelection] = useState<number | null>(null);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const voteClosed = menu.status !== 'open' || new Date(menu.voting_deadline).getTime() <= Date.now();
  const pastMeal = isPastDate(menu.menu_date);

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.allSettled([mealvoteApi.myVote(menu.id), mealvoteApi.voteResults(menu.id), mealvoteApi.myFeedback(menu.id)])
      .then(([voteResult, resultResult, feedbackResult]) => {
        if (!active) return;
        if (voteResult.status === 'fulfilled') { setVote(voteResult.value); setSelection(voteResult.value.menu_option_id); }
        if (resultResult.status === 'fulfilled') setResults(resultResult.value);
        if (feedbackResult.status === 'fulfilled') { setFeedback(feedbackResult.value); setRating(feedbackResult.value.rating); setComment(feedbackResult.value.comment); }
        const failures = [voteResult, resultResult, feedbackResult].filter((item) => item.status === 'rejected');
        const networkFailure = failures.find((item) => item.status === 'rejected' && !isNotFound(item.reason) && !(item.reason && typeof item.reason === 'object' && 'response' in item.reason && (item.reason as { response?: { status?: number } }).response?.status === 403));
        if (networkFailure?.status === 'rejected') setError(getErrorMessage(networkFailure.reason));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [menu.id]);

  async function castVote() {
    if (!selection) return;
    setBusy(true); setError(''); setNotice('');
    try {
      const nextVote = await mealvoteApi.vote(menu.id, selection);
      setVote(nextVote); setNotice('Your vote is saved. You can change it before voting closes.');
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  async function saveFeedback(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('');
    try {
      const updated = feedback
        ? await mealvoteApi.updateFeedback(menu.id, { rating, comment })
        : await mealvoteApi.submitFeedback(menu.id, { menu_option_id: vote!.menu_option_id, rating, comment });
      setFeedback(updated); setNotice('Your feedback has been saved.');
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  return <Card>
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h3 className="text-lg font-semibold">{displayDate(menu.menu_date)}</h3><p className="mt-1 text-sm text-stone-500">Voting deadline: {displayDateTime(menu.voting_deadline)}</p></div>
      <Badge tone={voteClosed ? 'neutral' : 'green'}>{voteClosed ? 'Voting closed' : 'Voting open'}</Badge>
    </div>
    {loading ? <Spinner label="Loading your vote…" /> : <>
      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {menu.options.map((option) => <label key={option.id} data-selected={selection === option.id} className={`vote-option flex cursor-pointer items-center gap-3 rounded-xl border p-4 ${selection === option.id ? 'border-leaf bg-[#dcfce7]' : 'border-stone-200 hover:border-leaf/40'} ${voteClosed ? 'cursor-default' : ''}`}>
          <input type="radio" name={`menu-${menu.id}`} value={option.id} checked={selection === option.id} disabled={voteClosed} onChange={() => setSelection(option.id)} className="h-4 w-4 accent-leaf" />
          <span className="min-w-0 flex-1"><span className="block font-medium">{option.dish_name}</span><span className="mt-0.5 block text-xs text-stone-500">Option {option.display_order}</span></span>
          {vote?.menu_option_id === option.id && <Badge tone="green">Your vote</Badge>}
        </label>)}
      </div>
      {!voteClosed && <div className="mt-4 flex flex-wrap items-center gap-3"><Button onClick={() => void castVote()} disabled={busy || !selection}>{vote ? 'Update my vote' : 'Cast my vote'}</Button><span className="text-xs text-stone-500">One active vote per menu. Changes are allowed until the deadline.</span></div>}
      {voteClosed && <p className="mt-4 text-sm text-stone-500">Voting is closed for this menu.</p>}
      {notice && <div className="mt-4"><Notice tone="success">{notice}</Notice></div>}
      {error && <div className="mt-4"><Notice>{error}</Notice></div>}
      {results && <div className="mt-6 rounded-xl bg-stone-50 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3"><h4 className="font-semibold">Community results</h4><Badge tone={results.winner_status === 'winner' ? 'green' : results.winner_status === 'tie' ? 'amber' : 'neutral'}>{results.winner_status.replace('_', ' ')}</Badge></div>
        <p className="mt-1 text-xs text-stone-500">{results.total_vote_count} total votes</p>
        <div className="mt-3 space-y-2">{results.options.map((option) => { const isWinner = results.winning_options.some((winner) => winner.option_id === option.option_id) && results.winner_status !== 'no_votes'; return <div key={option.option_id} className={`flex items-center justify-between gap-3 rounded-lg px-2 py-1.5 text-sm ${isWinner ? 'winner-highlight bg-white font-medium' : ''}`}><span>{option.dish_name}{isWinner ? <span className="ml-2 text-xs font-semibold text-leaf">{results.winner_status === 'tie' ? 'Tied option' : 'Winner'}</span> : null}</span><span className="font-semibold tabular-nums">{option.vote_count}</span></div>; })}</div>
      </div>}
      {voteClosed && !results && !error && <p className="mt-5 rounded-xl bg-stone-50 px-4 py-3 text-sm text-stone-600">Aggregate results will appear here when the backend makes them available.</p>}
      {pastMeal && vote && <div className="mt-6 border-t border-stone-200 pt-5">
        <h4 className="font-semibold">Meal feedback</h4><p className="mt-1 text-sm text-stone-500">Rate {vote.dish_name} after your meal.</p>
        <form onSubmit={saveFeedback} className="mt-4 grid gap-3 sm:grid-cols-[150px_1fr_auto] sm:items-end">
          <label className="block text-sm font-medium">Rating
            <select value={rating} onChange={(e) => setRating(Number(e.target.value))} className="mt-1.5 min-h-11 w-full rounded-xl border border-stone-300 bg-white px-3 text-sm focus:border-leaf focus:outline-none">{[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{value} / 5</option>)}</select>
          </label>
          <label className="block text-sm font-medium">Comment <span className="font-normal text-stone-400">(optional)</span>
            <input maxLength={2000} value={comment} onChange={(e) => setComment(e.target.value)} placeholder="What did you think?" className="mt-1.5 min-h-11 w-full rounded-xl border border-stone-300 px-3 text-sm focus:border-leaf focus:outline-none" />
          </label>
          <Button type="submit" disabled={busy}>{feedback ? 'Update feedback' : 'Send feedback'}</Button>
        </form>
        {feedback && <p className="mt-2 text-xs text-stone-500">Your previous rating: {feedback.rating}/5. Only you can view or edit this feedback.</p>}
      </div>}
    </>}
  </Card>;
}

function Pagination({ page, current, onChange }: { page: Page<unknown>; current: number; onChange: (next: number) => void }) {
  const previous = nextPageNumber(page.previous);
  const next = nextPageNumber(page.next);
  return <div className="mt-4 flex items-center justify-between gap-3 border-t border-stone-100 pt-4">
    <p className="text-xs text-stone-500">{page.count} total · page {current}</p>
    <div className="flex gap-2"><Button variant="secondary" disabled={!previous} onClick={() => previous && onChange(previous)}>Previous</Button><Button variant="secondary" disabled={!next} onClick={() => next && onChange(next)}>Next</Button></div>
  </div>;
}
