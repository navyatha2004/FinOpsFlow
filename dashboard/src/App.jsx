import { useEffect, useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const COLORS = {
  Compute: '#6b8afd',
  Databases: '#42c7a5',
  Free: '#9b8afb',
  Pro: '#4aa9f5',
  Enterprise: '#f3ad5c',
  Untagged: '#9aa8b8',
};

const money = (value, digits = 2) => new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', maximumFractionDigits: digits,
}).format(Number(value || 0));

function summarize(rows, categoryFilter) {
  const selected = categoryFilter === 'All'
    ? rows
    : rows.filter((row) => row.service_category === categoryFilter);
  const dateMap = new Map();
  const tierMap = new Map();
  const dailyTierSeen = new Set();
  const dailyCostSeen = new Set();

  for (const row of selected) {
    const day = dateMap.get(row.usage_day) || {
      usage_day: row.usage_day,
      compute_cost: 0,
      database_cost: 0,
      daily_active_users: 0,
      allocated_cost: 0,
      release_tag: row.release_tag,
    };
    const costKey = `${row.usage_day}|${row.service_category}`;
    if (!dailyCostSeen.has(costKey)) {
      if (row.service_category === 'Compute') day.compute_cost += Number(row.shared_effective_cost || 0);
      if (row.service_category === 'Databases') day.database_cost += Number(row.shared_effective_cost || 0);
      dailyCostSeen.add(costKey);
    }
    if (row.plan_tier && row.tier_active_users != null) {
      const tierKey = `${row.usage_day}|${row.plan_tier}`;
      if (!dailyTierSeen.has(tierKey)) {
        day.daily_active_users += Number(row.tier_active_users || 0);
        dailyTierSeen.add(tierKey);
      }
    }
    if (row.allocation_status === 'allocated' && row.plan_tier) {
      const tier = tierMap.get(row.plan_tier) || { plan_tier: row.plan_tier, allocated_cost: 0 };
      tier.allocated_cost += Number(row.allocated_effective_cost || 0);
      tierMap.set(row.plan_tier, tier);
      day.allocated_cost += Number(row.allocated_effective_cost || 0);
    }
    dateMap.set(row.usage_day, day);
  }

  const daily = [...dateMap.values()].sort((a, b) => a.usage_day.localeCompare(b.usage_day));
  return { daily, tiers: [...tierMap.values()].sort((a, b) => a.plan_tier.localeCompare(b.plan_tier)) };
}

function MetricCard({ label, value, detail, accent }) {
  return (
    <article className="metric-card">
      <div className="metric-top"><span className={`metric-dot ${accent}`} />{label}</div>
      <strong>{value}</strong>
      <small>{detail}</small>
    </article>
  );
}

export default function App() {
  const [rows, setRows] = useState([]);
  const [category, setCategory] = useState('All');
  const [state, setState] = useState({ loading: true, error: '' });

  useEffect(() => {
    let active = true;
    fetch('/api/unit-economics')
      .then(async (response) => {
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.error || 'The dashboard API request failed.');
        return payload.rows;
      })
      .then((data) => {
        if (active) {
          setRows(data);
          setState({ loading: false, error: '' });
        }
      })
      .catch((error) => {
        if (active) setState({ loading: false, error: error.message });
      });
    return () => { active = false; };
  }, []);

  const { daily, tiers } = useMemo(() => summarize(rows, category), [rows, category]);
  const totals = useMemo(() => {
    const spend = daily.reduce((sum, day) => sum + day.compute_cost + day.database_cost, 0);
    const activeUserDays = daily.reduce((sum, day) => sum + day.daily_active_users, 0);
    const allocated = daily.reduce((sum, day) => sum + day.allocated_cost, 0);
    return {
      spend,
      activeUserDays,
      allocated,
      costPerUser: activeUserDays ? spend / activeUserDays : 0,
      unallocated: Math.max(0, spend - allocated),
    };
  }, [daily]);

  const tableRows = useMemo(() => {
    const unique = new Map();
    for (const row of rows) {
      if (category !== 'All' && row.service_category !== category) continue;
      const key = `${row.usage_day}|${row.service_category}`;
      const current = unique.get(key) || {
        usage_day: row.usage_day,
        service_category: row.service_category,
        shared_effective_cost: Number(row.shared_effective_cost || 0),
        cost_per_active_user: row.cost_per_active_user,
        total_active_users: row.total_active_users,
        allocation_status: row.allocation_status,
      };
      if (row.allocation_status === 'allocated') current.allocation_status = 'allocated';
      unique.set(key, current);
    }
    return [...unique.values()].sort((a, b) => b.usage_day.localeCompare(a.usage_day));
  }, [rows, category]);

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#top" aria-label="FinOpsFlow home">
          <span className="brand-mark">F</span>
          <span>FinOps<span className="brand-light">Flow</span></span>
        </a>
        <div className="topbar-right"><span className="live-dot" />LOCAL MOCK DATA</div>
      </header>

      <section className="intro" id="top">
        <div>
          <p className="eyebrow">UNIT ECONOMICS / WEEK 3</p>
          <h1>Infrastructure cost,<br /><span>per active user.</span></h1>
          <p className="intro-copy">A daily view of shared compute and database spend allocated across your active users.</p>
        </div>
        <label className="filter">
          <span>Service category</span>
          <select value={category} onChange={(event) => setCategory(event.target.value)}>
            <option>All</option>
            <option>Compute</option>
            <option>Databases</option>
          </select>
        </label>
      </section>

      {state.loading && <div className="notice">Loading unit-economics mart…</div>}
      {state.error && <div className="notice error"><strong>Dashboard data unavailable</strong><br />{state.error}</div>}
      {!state.loading && !state.error && rows.length === 0 && (
        <div className="notice">The dbt mart is available but contains no compute or database cost rows.</div>
      )}

      {!state.loading && !state.error && rows.length > 0 && (
        <>
          <section className="metrics" aria-label="Summary metrics">
            <MetricCard label="Shared infrastructure spend" value={money(totals.spend)} detail="Compute + Databases" accent="blue" />
            <MetricCard label="Active user-days" value={totals.activeUserDays.toLocaleString()} detail="Sum of daily active users" accent="green" />
            <MetricCard label="Cost per active user-day" value={money(totals.costPerUser, 4)} detail="Shared spend ÷ active user-days" accent="purple" />
            <MetricCard label="Unallocated spend" value={money(totals.unallocated)} detail="Days without usable DAU" accent="orange" />
          </section>

          <section className="chart-grid">
            <article className="panel chart-panel">
              <div className="panel-heading">
                <div><p className="eyebrow">DAILY TREND</p><h2>Shared infrastructure spend</h2></div>
                <span className="panel-meta">USD / day</span>
              </div>
              <div className="chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={daily} margin={{ top: 12, right: 8, left: 4, bottom: 0 }}>
                    <defs>
                      <linearGradient id="computeFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={COLORS.Compute} stopOpacity={0.3} /><stop offset="95%" stopColor={COLORS.Compute} stopOpacity={0} /></linearGradient>
                      <linearGradient id="databaseFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={COLORS.Databases} stopOpacity={0.3} /><stop offset="95%" stopColor={COLORS.Databases} stopOpacity={0} /></linearGradient>
                    </defs>
                    <CartesianGrid stroke="#253143" strokeDasharray="4 5" vertical={false} />
                    <XAxis dataKey="usage_day" tickFormatter={(value) => value.slice(5)} tickLine={false} axisLine={false} />
                    <YAxis tickFormatter={(value) => `$${value}`} tickLine={false} axisLine={false} width={54} />
                    <Tooltip contentStyle={{ background: '#182231', border: '1px solid #2d3c51', borderRadius: 10 }} formatter={(value) => money(value)} labelFormatter={(value) => `Day: ${value}`} />
                    <Legend />
                    <Area type="monotone" dataKey="compute_cost" name="Compute" stroke={COLORS.Compute} fill="url(#computeFill)" strokeWidth={2} />
                    <Area type="monotone" dataKey="database_cost" name="Databases" stroke={COLORS.Databases} fill="url(#databaseFill)" strokeWidth={2} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </article>

            <article className="panel chart-panel">
              <div className="panel-heading">
                <div><p className="eyebrow">ALLOCATION</p><h2>Spend allocated by plan tier</h2></div>
                <span className="panel-meta">USD / period</span>
              </div>
              <div className="chart-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={tiers} margin={{ top: 14, right: 8, left: 4, bottom: 0 }}>
                    <CartesianGrid stroke="#253143" strokeDasharray="4 5" vertical={false} />
                    <XAxis dataKey="plan_tier" tickLine={false} axisLine={false} />
                    <YAxis tickFormatter={(value) => `$${value}`} tickLine={false} axisLine={false} width={54} />
                    <Tooltip contentStyle={{ background: '#182231', border: '1px solid #2d3c51', borderRadius: 10 }} formatter={(value) => money(value)} />
                    <Bar dataKey="allocated_cost" name="Allocated cost" radius={[6, 6, 0, 0]}>
                      {tiers.map((tier) => <Cell key={tier.plan_tier} fill={COLORS[tier.plan_tier] || COLORS.Untagged} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </article>
          </section>

          <section className="panel table-panel">
            <div className="panel-heading table-heading">
              <div><p className="eyebrow">DBT MART</p><h2>Daily allocation detail</h2></div>
              <span className="panel-meta">{tableRows.length} day-category rows</span>
            </div>
            <div className="table-scroll">
              <table>
                <thead><tr><th>Day</th><th>Service category</th><th>Shared cost</th><th>Active users</th><th>Cost / user</th><th>Coverage</th></tr></thead>
                <tbody>
                  {tableRows.slice(0, 30).map((row) => (
                    <tr key={`${row.usage_day}-${row.service_category}`}>
                      <td>{row.usage_day}</td>
                      <td><span className={`category-pill ${row.service_category.toLowerCase()}`}>{row.service_category}</span></td>
                      <td>{money(row.shared_effective_cost)}</td>
                      <td>{Number(row.total_active_users || 0).toLocaleString()}</td>
                      <td>{row.cost_per_active_user == null ? '—' : money(row.cost_per_active_user, 4)}</td>
                      <td><span className={`status-pill ${row.allocation_status}`}>{row.allocation_status.replaceAll('_', ' ')}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <p className="footnote">Equal per-user share within each day and service category. Tier totals are proportionally allocated by active-user count; days with missing or zero DAU remain unallocated.</p>
        </>
      )}
    </main>
  );
}
