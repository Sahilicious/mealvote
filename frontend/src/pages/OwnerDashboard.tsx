import { useEffect, useState, type FormEvent } from 'react';
import { mealvoteApi } from '../services/mealvoteApi';
import type { Canteen, CanteenMember, CanteenPayload, CanteenQrCode, DailyMenu, MealFeedback, Page, VoteResults } from '../types/api';
import { getErrorMessage } from '../utils/errors';
import { displayDate, displayDateTime, nextPageNumber } from '../utils/format';
import { Badge, Button, Card, Field, Notice, SectionHeading, SelectField, Spinner } from '../components/ui';
import CanteenAnalyticsPanel from '../components/CanteenAnalyticsPanel';

export default function OwnerDashboard({ isAdmin = false }: { isAdmin?: boolean }) {
  const [canteens, setCanteens] = useState<Page<Canteen> | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [search, setSearch] = useState('');
  const [searchValue, setSearchValue] = useState('');
  const [pageNumber, setPageNumber] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState<CanteenPayload>({ name: '', description: '', address: '', contact_number: '' });

  async function reloadCanteens() {
    setLoading(true); setError('');
    try {
      const response = await mealvoteApi.listCanteens({ search: searchValue || undefined, page: pageNumber });
      setCanteens(response);
      if (!selectedId && response.results[0]) setSelectedId(response.results[0].id);
      if (selectedId && !response.results.some((canteen) => canteen.id === selectedId) && !searchValue) setSelectedId(response.results[0]?.id ?? null);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setLoading(false); }
  }

  useEffect(() => { void reloadCanteens(); }, [searchValue, pageNumber]);

  async function createCanteen(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setSuccess('');
    try {
      const created = await mealvoteApi.createCanteen(createForm);
      setCreateForm({ name: '', description: '', address: '', contact_number: '' }); setCreateOpen(false);
      setSuccess('Canteen created.'); await reloadCanteens(); setSelectedId(created.id);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  const selected = canteens?.results.find((canteen) => canteen.id === selectedId) ?? null;
  return <div className="space-y-7">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div><p className="text-sm font-semibold text-leaf">{isAdmin ? 'Platform workspace' : 'Owner workspace'}</p><h1 className="mt-1 text-3xl font-semibold tracking-tight">{isAdmin ? 'Canteen operations' : 'Your canteens'}</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">Manage canteen details, build four-option menus, publish voting, and review demand and meal feedback.</p></div>
      <Button onClick={() => setCreateOpen((open) => !open)}>{createOpen ? 'Close form' : 'Add canteen'}</Button>
    </div>
    {error && <Notice>{error}</Notice>}{success && <Notice tone="success">{success}</Notice>}
    {createOpen && <Card><SectionHeading title="Create a canteen" description="Your account will be recorded as the canteen owner by the API." />
      <form onSubmit={createCanteen} className="grid gap-4 sm:grid-cols-2">
        <Field label="Canteen name" required value={createForm.name} onChange={(e) => setCreateForm({ ...createForm, name: e.target.value })} />
        <Field label="Contact number" required value={createForm.contact_number} onChange={(e) => setCreateForm({ ...createForm, contact_number: e.target.value })} />
        <Field label="Address" required value={createForm.address} onChange={(e) => setCreateForm({ ...createForm, address: e.target.value })} className="sm:col-span-2" />
        <Field label="Description" value={createForm.description} onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })} className="sm:col-span-2" />
        <Button type="submit" disabled={busy} className="sm:col-span-2 sm:w-fit">{busy ? 'Creating…' : 'Create canteen'}</Button>
      </form>
    </Card>}

    <Card>
      <SectionHeading title="Canteen list" description="Select a canteen to manage its staff and menus." />
      <form onSubmit={(event) => { event.preventDefault(); setPageNumber(1); setSearchValue(search.trim()); }} className="mb-4 grid gap-3 sm:grid-cols-[1fr_auto]">
        <Field label="Search canteens" placeholder="Search by name" value={search} onChange={(e) => setSearch(e.target.value)} />
        <Button type="submit" className="self-end">Search</Button>
      </form>
      {loading ? <Spinner label="Loading canteens…" /> : canteens?.results.length ? <>
        <div className="flex gap-2 overflow-x-auto pb-2">{canteens.results.map((canteen) => <button type="button" key={canteen.id} onClick={() => setSelectedId(canteen.id)} aria-pressed={selectedId === canteen.id} className={`min-w-52 rounded-xl border px-4 py-3 text-left transition duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 ${selectedId === canteen.id ? 'border-leaf bg-[#dcfce7]' : 'border-stone-200 hover:border-leaf/40'}`}><span className="block truncate text-sm font-semibold">{canteen.name}</span><span className="mt-1 block text-xs text-stone-500">{canteen.address}</span></button>)}</div>
        <PageControls data={canteens} current={pageNumber} onChange={setPageNumber} />
      </> : <p className="py-6 text-sm text-stone-500">No canteens found. Create one to get started.</p>}
    </Card>
    {selected && <CanteenWorkspace key={selected.id} canteen={selected} onChanged={() => { void reloadCanteens(); }} />}
  </div>;
}

function CanteenWorkspace({ canteen, onChanged }: { canteen: Canteen; onChanged: () => void }) {
  const [details, setDetails] = useState<CanteenPayload>({ name: canteen.name, description: canteen.description, address: canteen.address, contact_number: canteen.contact_number });
  const [members, setMembers] = useState<CanteenMember[]>([]);
  const [menus, setMenus] = useState<Page<DailyMenu> | null>(null);
  const [menuPageNumber, setMenuPageNumber] = useState(1);
  const [feedback, setFeedback] = useState<Page<MealFeedback> | null>(null);
  const [feedbackPageNumber, setFeedbackPageNumber] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [chefId, setChefId] = useState('');
  const [editing, setEditing] = useState<DailyMenu | null>(null);
  const [results, setResults] = useState<Record<number, VoteResults>>({});
  const [feedbackDate, setFeedbackDate] = useState('');
  const [feedbackRating, setFeedbackRating] = useState('');
  const [qrCode, setQrCode] = useState<CanteenQrCode | null>(null);

  async function reload(menuPage = 1) {
    setLoading(true); setError('');
    try {
      const [memberPage, menusPage] = await Promise.all([mealvoteApi.listMembers(canteen.id), mealvoteApi.listMenus(canteen.id, { page: menuPage })]);
      setMembers(memberPage.results); setMenus(menusPage); setMenuPageNumber(menuPage);
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setLoading(false); }
  }
  useEffect(() => { void reload(); }, [canteen.id]);
  useEffect(() => {
    let active = true;
    mealvoteApi.canteenQrCode(canteen.id).then((result) => { if (active) setQrCode(result); }).catch((requestError) => { if (active) setError(getErrorMessage(requestError)); });
    return () => { active = false; };
  }, [canteen.id, canteen.is_active]);

  async function saveDetails(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('');
    try { await mealvoteApi.updateCanteen(canteen.id, details); setMessage('Canteen details updated.'); onChanged(); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  async function toggleActive() {
    setBusy(true); setError('');
    try { await mealvoteApi.setCanteenActive(canteen.id, !canteen.is_active); onChanged(); setMessage(canteen.is_active ? 'Canteen deactivated.' : 'Canteen activated.'); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  async function assignChef(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('');
    try { await mealvoteApi.assignChef(canteen.id, Number(chefId)); setChefId(''); setMessage('Chef assigned.'); await reload(); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  async function removeChef(id: number) {
    setBusy(true); setError('');
    try { await mealvoteApi.removeChef(canteen.id, id); setMessage('Chef assignment removed.'); await reload(); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  async function publish(menu: DailyMenu) {
    setBusy(true); setError(''); setMessage('');
    try { await mealvoteApi.publishMenu(menu.id); setMessage('Menu published for voting.'); await reload(); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  async function loadResults(menu: DailyMenu) {
    setError('');
    try { const result = await mealvoteApi.voteResults(menu.id); setResults((current) => ({ ...current, [menu.id]: result })); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
  }
  async function loadFeedback(page = 1) {
    setBusy(true); setError('');
    try { setFeedback(await mealvoteApi.canteenFeedback(canteen.id, { date: feedbackDate || undefined, rating: feedbackRating ? Number(feedbackRating) : undefined, page })); setFeedbackPageNumber(page); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }

  return <div className="space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-2xl font-semibold">{canteen.name}</h2><p className="mt-1 text-sm text-stone-500">{canteen.address} · {canteen.contact_number}</p></div><div className="flex items-center gap-2"><Badge tone={canteen.is_active ? 'green' : 'red'}>{canteen.is_active ? 'Active' : 'Inactive'}</Badge><Button variant="secondary" disabled={busy} onClick={() => void toggleActive()}>{canteen.is_active ? 'Deactivate' : 'Activate'}</Button></div></div>
    {error && <Notice>{error}</Notice>}{message && <Notice tone="success">{message}</Notice>}
    <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
      <div className="space-y-6">
        <Card><SectionHeading title="Canteen details" /><form onSubmit={saveDetails} className="space-y-3">
          <Field label="Name" required value={details.name} onChange={(e) => setDetails({ ...details, name: e.target.value })} />
          <Field label="Address" required value={details.address} onChange={(e) => setDetails({ ...details, address: e.target.value })} />
          <Field label="Contact number" required value={details.contact_number} onChange={(e) => setDetails({ ...details, contact_number: e.target.value })} />
          <Field label="Description" value={details.description} onChange={(e) => setDetails({ ...details, description: e.target.value })} />
          <Button type="submit" disabled={busy}>Save details</Button>
        </form></Card>
        <Card><SectionHeading title="Canteen QR code" description="Customers can scan this stable link to open the public menu page." />
          {qrCode?.image_data_url ? <div className="flex flex-wrap items-center gap-4"><img src={qrCode.image_data_url} alt={`QR code for ${canteen.name}`} className="h-36 w-36 rounded-xl border border-stone-200 p-2" /><div className="min-w-0"><p className="break-all text-sm text-stone-600">{qrCode.url}</p><a href={qrCode.image_data_url} download={`mealvote-canteen-${canteen.id}-qr.png`} className="mt-3 inline-flex min-h-10 items-center rounded-xl bg-leaf px-4 py-2 text-sm font-semibold text-white">Download PNG</a></div></div> : qrCode ? <p className="text-sm text-stone-500">Activate this canteen to generate its customer QR code.</p> : <Spinner label="Preparing QR code…" />}
        </Card>
        <Card><SectionHeading title="Kitchen team" description="Assign using the chef’s existing user ID." />
          <form onSubmit={assignChef} className="grid gap-3 sm:grid-cols-[1fr_auto]"><Field label="Chef user ID" type="number" min="1" required value={chefId} onChange={(e) => setChefId(e.target.value)} placeholder="Example: 12" /><Button type="submit" disabled={busy} className="self-end">Assign chef</Button></form>
          {loading ? <Spinner label="Loading team…" /> : members.length ? <div className="mt-4 divide-y divide-stone-100">{members.map((member) => <div key={member.id} className="flex items-center justify-between gap-3 py-3"><div><p className="text-sm font-medium">{member.full_name}</p><p className="text-xs text-stone-500">User #{member.user_id} · {member.role}</p></div>{member.role === 'chef' && <Button variant="danger" className="min-h-9 px-3" disabled={busy} onClick={() => void removeChef(member.user_id)}>Remove</Button>}</div>)}</div> : <p className="mt-4 text-sm text-stone-500">No team members yet.</p>}
        </Card>
      </div>
      <div className="space-y-6">
        <Card><SectionHeading title="Daily menus" description="Draft, edit, and publish a four-option menu." action={<Button onClick={() => setEditing(editing ? null : ({} as DailyMenu))}>{editing ? 'Close menu form' : 'Create menu'}</Button>} />
          {editing && <div className="card-enter mb-5 rounded-xl bg-stone-50 p-4"><MenuForm canteenId={canteen.id} menu={editing.id ? editing : null} onCancel={() => setEditing(null)} onSaved={async () => { setEditing(null); setMessage('Menu saved as a draft.'); await reload(); }} /></div>}
          {loading ? <Spinner label="Loading menus…" /> : menus?.results.length ? <><div className="space-y-3">{menus.results.map((menu) => <article key={menu.id} className="rounded-xl border border-stone-200 p-4">
            <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-semibold">{displayDate(menu.menu_date)}</h3><p className="mt-1 text-xs text-stone-500">Voting deadline: {displayDateTime(menu.voting_deadline)}</p></div><Badge tone={menu.status === 'open' ? 'green' : menu.status === 'draft' ? 'amber' : 'neutral'}>{menu.status}</Badge></div>
            <div className="mt-3 flex flex-wrap gap-2">{menu.options.map((option) => <span key={option.id} className="rounded-lg bg-stone-100 px-2.5 py-1.5 text-xs">{option.dish_name} <span className="text-stone-400">(ID {option.dish})</span></span>)}</div>
            <div className="mt-4 flex flex-wrap gap-2">{menu.status === 'draft' && <><Button variant="secondary" onClick={() => setEditing(menu)}>Edit draft</Button><Button disabled={busy} onClick={() => void publish(menu)}>Publish</Button></>}{menu.status !== 'draft' && <Button variant="secondary" onClick={() => void loadResults(menu)}>View results</Button>}</div>
            {results[menu.id] && <VoteSummary result={results[menu.id]} />}
          </article>)}</div><PageControls data={menus} current={menuPageNumber} onChange={(page) => void reload(page)} /></> : <p className="py-6 text-sm text-stone-500">No menus yet. Create a draft to plan the next meal.</p>}
        </Card>
        <Card><SectionHeading title="Meal feedback" description="Review ratings and comments from meals served here." action={<Button variant="secondary" onClick={() => void loadFeedback()} disabled={busy}>Load feedback</Button>} />
          <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_1fr]"><Field label="Meal date" type="date" value={feedbackDate} onChange={(e) => setFeedbackDate(e.target.value)} /><SelectField label="Rating" value={feedbackRating} onChange={(e) => setFeedbackRating(e.target.value)}><option value="">All ratings</option>{[5, 4, 3, 2, 1].map((rating) => <option key={rating} value={rating}>{rating} / 5</option>)}</SelectField></div>
          {feedback?.results.length ? <><div className="space-y-3">{feedback.results.map((item) => <div key={item.id} className="rounded-xl bg-stone-50 p-4"><div className="flex justify-between gap-3"><strong className="text-sm">{item.dish_name}</strong><Badge tone="green">{item.rating} / 5</Badge></div><p className="mt-1 text-xs text-stone-500">{displayDate(item.meal_date)}</p><p className="mt-3 text-sm leading-6 text-stone-700">{item.comment || 'No written comment.'}</p></div>)}</div><PageControls data={feedback} current={feedbackPageNumber} onChange={(page) => void loadFeedback(page)} /></> : feedback && <p className="py-5 text-sm text-stone-500">No feedback matches these filters.</p>}
        </Card>
      </div>
    </div>
    <CanteenAnalyticsPanel canteenId={canteen.id} />
  </div>;
}

function MenuForm({ canteenId, menu, onCancel, onSaved }: { canteenId: number; menu: DailyMenu | null; onCancel: () => void; onSaved: () => Promise<void> }) {
  const tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate() + 1);
  const defaultDate = `${tomorrow.getFullYear()}-${String(tomorrow.getMonth() + 1).padStart(2, '0')}-${String(tomorrow.getDate()).padStart(2, '0')}`;
  const defaultDeadline = new Date(Date.now() + 60 * 60 * 1000);
  const localDeadline = new Date(defaultDeadline.getTime() - defaultDeadline.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
  const toLocalDeadline = (value: string) => {
    if (!value) return localDeadline;
    const date = new Date(value);
    return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
  };
  const [menuDate, setMenuDate] = useState(menu?.menu_date ?? defaultDate);
  const [deadline, setDeadline] = useState(menu ? toLocalDeadline(menu.voting_deadline) : localDeadline);
  const [dishIds, setDishIds] = useState<string[]>(menu ? menu.options.map((option) => String(option.dish)) : ['', '', '', '']);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  function setDish(index: number, value: string) { setDishIds((current) => current.map((item, i) => i === index ? value : item)); }
  async function submit(event: FormEvent) {
    event.preventDefault(); setError('');
    const options = dishIds.map(Number);
    if (dishIds.some((id) => !id || Number(id) < 1) || new Set(options).size !== 4) { setError('Enter four different, existing dish IDs. The API will validate that each dish exists.'); return; }
    setBusy(true);
    try {
      const payload = { menu_date: menuDate, voting_deadline: new Date(deadline).toISOString(), options };
      if (menu) await mealvoteApi.updateMenu(menu.id, payload);
      else await mealvoteApi.createMenu(canteenId, payload);
      await onSaved();
    } catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setBusy(false); }
  }
  return <form onSubmit={submit} className="space-y-3">
    <h3 className="font-semibold">{menu ? 'Edit draft menu' : 'New draft menu'}</h3>
    {error && <Notice>{error}</Notice>}
    <div className="grid gap-3 sm:grid-cols-2"><Field label="Meal date" type="date" required value={menuDate} onChange={(e) => setMenuDate(e.target.value)} /><Field label="Voting deadline" type="datetime-local" required value={deadline} onChange={(e) => setDeadline(e.target.value)} /></div>
    <div className="grid gap-3 sm:grid-cols-2">{dishIds.map((dishId, index) => <Field key={index} label={`Dish option ${index + 1} · dish ID`} type="number" min="1" required value={dishId} onChange={(e) => setDish(index, e.target.value)} placeholder="Enter existing dish ID" />)}</div>
    <p className="text-xs leading-5 text-stone-500">The backend has no dish catalogue API yet, so enter four existing dish IDs. Dish records must already exist in the database.</p>
    <div className="flex gap-2"><Button type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save draft'}</Button><Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button></div>
  </form>;
}

function VoteSummary({ result }: { result: VoteResults }) {
  return <div className="mt-4 rounded-xl bg-[#f3f7ef] p-4"><div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-semibold">{result.total_vote_count} votes</p><Badge tone={result.winner_status === 'winner' ? 'green' : result.winner_status === 'tie' ? 'amber' : 'neutral'}>{result.winner_status.replace('_', ' ')}</Badge></div>
    <div className="mt-3 space-y-2">{result.options.map((option) => <div className="flex justify-between gap-3 text-sm" key={option.option_id}><span>{option.dish_name}{result.winning_options.some((winner) => winner.option_id === option.option_id) && result.winner_status !== 'no_votes' ? ' · leading' : ''}</span><strong>{option.vote_count}</strong></div>)}</div>
  </div>;
}

function PageControls<T>({ data, current, onChange }: { data: Page<T>; current: number; onChange: (page: number) => void }) {
  const previous = nextPageNumber(data.previous); const next = nextPageNumber(data.next);
  return <div className="mt-3 flex items-center justify-between text-xs text-stone-500"><span>{data.count} canteens · page {current}</span><span className="flex gap-2"><Button variant="secondary" disabled={!previous} onClick={() => previous && onChange(previous)}>Previous</Button><Button variant="secondary" disabled={!next} onClick={() => next && onChange(next)}>Next</Button></span></div>;
}
