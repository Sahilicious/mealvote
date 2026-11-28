import { useEffect, useState, type FormEvent } from 'react';
import { mealvoteApi } from '../services/mealvoteApi';
import type { CanteenAnalytics, DemandOptionEstimate } from '../types/api';
import { getErrorMessage } from '../utils/errors';
import { displayDate } from '../utils/format';
import { Badge, Button, Card, Field, Notice, SectionHeading, Spinner } from './ui';

export default function CanteenAnalyticsPanel({ canteenId }: { canteenId: number }) {
  const [startDate, setStartDate] = useState(() => dateOffset(-89));
  const [endDate, setEndDate] = useState(() => dateOffset(30));
  const [analytics, setAnalytics] = useState<CanteenAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function load(from = startDate, to = endDate) {
    setLoading(true); setError('');
    try { setAnalytics(await mealvoteApi.canteenAnalytics(canteenId, { start_date: from, end_date: to })); }
    catch (requestError) { setError(getErrorMessage(requestError)); }
    finally { setLoading(false); }
  }

  useEffect(() => { void load(); }, [canteenId]);
  function apply(event: FormEvent) { event.preventDefault(); void load(startDate, endDate); }

  return <Card>
    <SectionHeading title="Demand & meal analytics" description="Historical votes are actual customer choices. Estimates are a separate, uncertain popularity signal." />
    <form onSubmit={apply} className="mb-5 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
      <Field label="From date" type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} required />
      <Field label="Through date" type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} required />
      <Button type="submit" disabled={loading}>Apply dates</Button>
    </form>
    {error && <Notice>{error}</Notice>}
    {loading && !analytics ? <Spinner label="Loading analytics…" /> : analytics && <div aria-live="polite" className="space-y-6">
      {loading && <Spinner label="Refreshing analytics…" />}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label="Average votes per completed menu" value={analytics.average_voting_participation == null ? '—' : analytics.average_voting_participation.toFixed(1)} note={`${analytics.completed_menu_count} completed menus`} />
        <Metric label="Customer satisfaction" value={analytics.customer_satisfaction.average_rating == null ? '—' : `${analytics.customer_satisfaction.average_rating.toFixed(1)} / 5`} note={`${analytics.customer_satisfaction.rating_count} submitted ratings`} />
        <Metric label="Clear winners" value={String(analytics.winner_trends.outcomes.winner)} note={`${analytics.winner_trends.outcomes.tie} ties · ${analytics.winner_trends.outcomes.no_votes} no-vote menus`} />
        <Metric label="Upcoming menus estimated" value={String(analytics.demand_estimates.length)} note="Published menus within the next 30 days" />
      </div>

      <section><h3 className="mb-3 font-semibold">Historical votes by meal date</h3>
        {analytics.historical_votes_by_date.length ? <BarList items={analytics.historical_votes_by_date.slice(-14).map((item) => ({ label: displayDate(item.date), value: item.vote_count }))} /> : <Empty>No completed menu voting in this date range.</Empty>}
      </section>

      <section><h3 className="mb-3 font-semibold">Most selected dishes</h3>
        {analytics.popular_dishes.length ? <div className="space-y-2">{analytics.popular_dishes.slice(0, 8).map((dish) => <div key={dish.dish_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-stone-50 px-3 py-2.5 text-sm"><span className="font-medium">{dish.dish_name} <span className="text-xs font-normal text-stone-500">· {dish.category}</span></span><span className="flex items-center gap-3 text-stone-600"><strong>{dish.vote_count} votes</strong><span>{dish.average_rating == null ? 'No rating' : `${dish.average_rating.toFixed(1)} / 5 (${dish.rating_count})`}</span></span></div>)}</div> : <Empty>No votes were recorded for this period.</Empty>}
      </section>

      <section><h3 className="mb-3 font-semibold">Upcoming demand estimates</h3>
        {analytics.demand_estimates.length ? <div className="space-y-3">{analytics.demand_estimates.map((menu) => <article key={menu.menu_id} className="rounded-xl border border-stone-200 p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div><h4 className="font-semibold">{displayDate(menu.menu_date)}</h4><p className="mt-1 text-xs text-stone-500">Estimated option interest · {menu.total_estimated_votes.toFixed(1)} total votes</p></div><Badge>Estimate</Badge></div><div className="mt-3 space-y-3">{menu.options.map((option) => <EstimateRow key={option.option_id} option={option} />)}</div><p className="mt-3 text-xs leading-5 text-stone-500">{menu.interpretation}</p></article>)}</div> : <Empty>No published menus fall in the upcoming estimate window.</Empty>}
      </section>

      <section><h3 className="mb-3 font-semibold">Actual option vote comparison</h3>
        {analytics.recent_option_distribution.length ? <div className="space-y-4">{groupOptions(analytics.recent_option_distribution).map((group) => <div key={group.menuId} className="rounded-xl bg-stone-50 p-4"><h4 className="mb-3 text-sm font-semibold">{displayDate(group.menuDate)}</h4><BarList items={group.options.map((option) => ({ label: option.dish_name, value: option.vote_count }))} /></div>)}</div> : <Empty>No published menu option votes are available for this date range.</Empty>}
      </section>

      <section><h3 className="mb-3 font-semibold">Estimated versus actual votes</h3>
        {analytics.estimate_vs_actual.some((menu) => menu.options.length) ? <div className="overflow-x-auto rounded-xl border border-stone-200"><table className="w-full min-w-[520px] text-left text-sm"><thead className="bg-stone-50 text-xs uppercase tracking-wide text-stone-500"><tr><th className="px-3 py-2">Meal date</th><th className="px-3 py-2">Dish</th><th className="px-3 py-2">Estimate</th><th className="px-3 py-2">Actual votes</th><th className="px-3 py-2">Confidence</th></tr></thead><tbody>{analytics.estimate_vs_actual.flatMap((menu) => menu.options.map((option) => <tr key={`${menu.menu_id}-${option.option_id}`} className="border-t border-stone-100"><td className="px-3 py-2">{displayDate(menu.menu_date)}</td><td className="px-3 py-2">{option.dish_name}</td><td className="px-3 py-2">{option.estimated_votes.toFixed(1)}</td><td className="px-3 py-2">{option.actual_votes}</td><td className="px-3 py-2 capitalize">{option.confidence}</td></tr>))}</tbody></table></div> : <Empty>Not enough completed menu history to compare estimates yet.</Empty>}
      </section>
      <p className="rounded-xl bg-amber-50 px-4 py-3 text-xs leading-5 text-amber-900">{analytics.estimation_method.note} Estimates use the previous {analytics.estimation_method.history_days} days only. They do not represent attendance, servings, or food quantities.</p>
    </div>}
  </Card>;
}

function EstimateRow({ option }: { option: DemandOptionEstimate }) {
  return <div><div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-sm"><span className="font-medium">{option.dish_name}</span><span className="flex items-center gap-2 text-xs text-stone-500"><strong className="text-ink">{option.estimated_votes.toFixed(1)} expected votes</strong><Badge tone={option.confidence === 'high' ? 'green' : option.confidence === 'medium' ? 'amber' : 'neutral'}>{option.confidence} confidence</Badge></span></div><p className="text-xs text-stone-500">{option.explanation}</p></div>;
}

function groupOptions(rows: CanteenAnalytics['recent_option_distribution']) {
  const groups = new Map<number, { menuId: number; menuDate: string; options: typeof rows }>();
  rows.forEach((row) => {
    if (!groups.has(row.menu_id)) groups.set(row.menu_id, { menuId: row.menu_id, menuDate: row.menu_date, options: [] });
    groups.get(row.menu_id)!.options.push(row);
  });
  return [...groups.values()];
}

function BarList({ items }: { items: Array<{ label: string; value: number }> }) {
  const max = Math.max(...items.map((item) => item.value), 1);
  return <div className="space-y-2">{items.map((item, index) => <div key={`${item.label}-${index}`} className="grid grid-cols-[86px_1fr_32px] items-center gap-2 text-xs"><span className="truncate text-stone-500">{item.label}</span><div className="h-3 overflow-hidden rounded-full bg-stone-100"><div className="h-full rounded-full bg-leaf" style={{ width: `${item.value / max * 100}%` }} /></div><strong className="text-right tabular-nums">{item.value}</strong></div>)}</div>;
}

function Metric({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="rounded-xl bg-stone-50 p-4"><p className="text-xs font-medium text-stone-500">{label}</p><p className="mt-2 text-2xl font-semibold tabular-nums">{value}</p><p className="mt-1 text-xs text-stone-500">{note}</p></div>;
}

function Empty({ children }: { children: string }) {
  return <p className="rounded-xl bg-stone-50 px-4 py-5 text-sm text-stone-500">{children}</p>;
}

function dateOffset(days: number) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}
