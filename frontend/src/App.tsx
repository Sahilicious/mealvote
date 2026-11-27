import { Link, Route, Routes } from 'react-router-dom';

function LandingPage() {
  return (
    <main className="min-h-screen overflow-hidden bg-cream text-ink">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-6 lg:px-10">
        <Link to="/" className="flex items-center gap-2 font-bold tracking-tight" aria-label="MealVote home">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-leaf text-lg text-white">M</span>
          <span className="text-xl">MealVote</span>
        </Link>
        <a href="#how-it-works" className="hidden text-sm font-medium text-ink/70 hover:text-leaf sm:block">How it works</a>
        <a href="#get-started" className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-leaf">Get started</a>
      </header>

      <section className="mx-auto grid max-w-7xl items-center gap-12 px-6 pb-20 pt-10 lg:grid-cols-[1.05fr_0.95fr] lg:px-10 lg:pb-28 lg:pt-20">
        <div className="relative z-10">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-leaf/15 bg-white/70 px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.14em] text-leaf">
            <span className="h-2 w-2 rounded-full bg-leaf" /> A better way to plan lunch
          </div>
          <h1 className="max-w-2xl text-5xl font-semibold leading-[1.05] tracking-[-0.05em] sm:text-6xl lg:text-7xl">
            Tomorrow’s lunch, <span className="text-leaf">decided together.</span>
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-8 text-ink/65">
            Let your community choose the next meal. Serve what people want, plan with confidence, and waste less food.
          </p>
          <div id="get-started" className="mt-9 flex flex-wrap items-center gap-4">
            <a href="#how-it-works" className="rounded-full bg-leaf px-6 py-3.5 text-sm font-semibold text-white shadow-lg shadow-leaf/15 transition hover:-translate-y-0.5 hover:bg-[#24553a]">
              See how it works <span aria-hidden="true">↗</span>
            </a>
            <span className="text-sm text-ink/55">Simple for diners. Useful for kitchens.</span>
          </div>
          <div className="mt-14 flex gap-10 border-t border-ink/10 pt-6">
            <div><p className="text-2xl font-semibold tracking-tight">4 choices</p><p className="mt-1 text-sm text-ink/55">A fresh menu each day</p></div>
            <div><p className="text-2xl font-semibold tracking-tight">1 clear winner</p><p className="mt-1 text-sm text-ink/55">Demand made visible</p></div>
          </div>
        </div>

        <div className="relative mx-auto w-full max-w-xl lg:ml-auto">
          <div className="absolute -right-12 -top-16 h-72 w-72 rounded-full bg-citrus/60 blur-3xl" />
          <div className="absolute -bottom-10 -left-12 h-60 w-60 rounded-full bg-[#d7e6d5] blur-3xl" />
          <div className="relative rotate-1 rounded-[2rem] border border-white bg-white/80 p-5 shadow-[0_30px_100px_-35px_rgba(30,42,35,0.28)] backdrop-blur sm:p-7">
            <div className="flex items-start justify-between">
              <div><p className="text-xs font-semibold uppercase tracking-[0.15em] text-leaf">Tomorrow’s menu</p><h2 className="mt-2 text-2xl font-semibold tracking-tight">What sounds good?</h2></div>
              <span className="rounded-full bg-[#f0f4e8] px-3 py-1.5 text-xs font-semibold text-leaf">Voting open</span>
            </div>
            <p className="mt-2 text-sm text-ink/55">Your vote helps the kitchen plan ahead.</p>
            <div className="mt-6 space-y-3">
              {[
                { emoji: '🍛', name: 'Paneer butter masala', note: 'with rice & naan', votes: '32%' },
                { emoji: '🥗', name: 'Chana masala bowl', note: 'fresh, hearty, satisfying', votes: '26%' },
                { emoji: '🍜', name: 'Veg hakka noodles', note: 'with crunchy vegetables', votes: '24%' },
                { emoji: '🥘', name: 'Dal tadka & jeera rice', note: 'a comforting classic', votes: '18%' },
              ].map((dish, index) => (
                <button key={dish.name} type="button" className={`group flex w-full items-center gap-3 rounded-2xl border p-3 text-left transition sm:gap-4 sm:p-4 ${index === 0 ? 'border-leaf bg-[#f4f8ef]' : 'border-ink/8 bg-white hover:border-leaf/40 hover:bg-[#fafbf8]'}`}>
                  <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-cream text-2xl">{dish.emoji}</span>
                  <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold">{dish.name}</span><span className="mt-1 block truncate text-xs text-ink/50">{dish.note}</span></span>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${index === 0 ? 'bg-leaf text-white' : 'bg-cream text-ink/50'}`}>{dish.votes}</span>
                </button>
              ))}
            </div>
            <button type="button" className="mt-5 w-full rounded-xl bg-ink py-3.5 text-sm font-semibold text-white transition hover:bg-leaf">Cast my vote <span aria-hidden="true">→</span></button>
            <div className="mt-4 flex items-center justify-center gap-2 text-xs text-ink/45"><span className="text-leaf">✦</span> One vote per person · Results update live</div>
          </div>
          <div className="absolute -bottom-5 -right-4 hidden rounded-2xl border border-white bg-white px-4 py-3 shadow-xl sm:block">
            <p className="text-xs text-ink/50">Kitchen forecast</p><p className="mt-1 text-sm font-semibold">Plan for what’s popular <span className="text-leaf">↗</span></p>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="border-t border-ink/8 bg-white/60">
        <div className="mx-auto grid max-w-7xl gap-8 px-6 py-12 sm:grid-cols-3 lg:px-10">
          {[
            ['01', 'Publish the menu', 'The kitchen shares four dishes for tomorrow.'],
            ['02', 'Let everyone vote', 'Diners pick the meal they would love to eat.'],
            ['03', 'Cook with confidence', 'The most requested dish guides tomorrow’s prep.'],
          ].map(([number, title, description]) => <article key={number}><p className="text-xs font-bold tracking-[0.15em] text-leaf">{number}</p><h3 className="mt-3 text-lg font-semibold">{title}</h3><p className="mt-2 text-sm leading-6 text-ink/55">{description}</p></article>)}
        </div>
      </section>
      <footer className="mx-auto flex max-w-7xl items-center justify-between px-6 py-6 text-xs text-ink/45 lg:px-10"><span>© 2026 MealVote</span><span>Good food starts with listening.</span></footer>
    </main>
  );
}

export default function App() {
  return <Routes><Route path="/" element={<LandingPage />} /><Route path="*" element={<LandingPage />} /></Routes>;
}
