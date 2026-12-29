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
  Sankey,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { fetchAnomalies, fetchUnitEconomics } from './api.js';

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
  const dailyPremiumTierSeen = new Set();
  const dailyCostSeen = new Set();

  for (const row of selected) {
    const day = dateMap.get(row.usage_day) || {
      usage_day: row.usage_day,
      compute_cost: 0,
      database_cost: 0,
      daily_active_users: 0,
      allocated_cost: 0,
      premium_active_users: 0,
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
      if (
        ['Pro', 'Enterprise'].includes(row.plan_tier)
        && !dailyPremiumTierSeen.has(tierKey)
      ) {
        day.premium_active_users += Number(row.tier_active_users || 0);
        dailyPremiumTierSeen.add(tierKey);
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

function buildSankey(rows, categoryFilter, costPerUser) {
  const selected = categoryFilter === 'All'
    ? rows
    : rows.filter((row) => row.service_category === categoryFilter);
  const categoryCosts = new Map();
  const tierCosts = new Map();
  const seenCategoryCosts = new Set();

  for (const row of selected) {
    const categoryCostKey = `${row.usage_day}|${row.service_category}`;
    if (!seenCategoryCosts.has(categoryCostKey)) {
      categoryCosts.set(
        row.service_category,
        (categoryCosts.get(row.service_category) || 0)
          + Number(row.shared_effective_cost || 0),
      );
      seenCategoryCosts.add(categoryCostKey);
    }

    if (row.allocation_status === 'allocated' && row.plan_tier) {
      const tierCostKey = `${row.service_category}|${row.plan_tier}`;
      tierCosts.set(
        tierCostKey,
        (tierCosts.get(tierCostKey) || 0)
          + Number(row.allocated_effective_cost || 0),
      );
    }
  }

  const categories = [...categoryCosts.keys()].sort();
  const tiers = [...new Set(
    [...tierCosts.keys()].map((key) => key.split('|')[1]),
  )].sort();
  const nodes = [{ name: 'Total Cloud Spend' }];
  const categoryNodeIndexes = new Map();
  const tierNodeIndexes = new Map();

  categories.forEach((category) => {
    categoryNodeIndexes.set(category, nodes.length);
    nodes.push({ name: category });
  });
  tiers.forEach((tier) => {
    tierNodeIndexes.set(tier, nodes.length);
    nodes.push({ name: tier });
  });
  const metricIndex = nodes.length;
  nodes.push({ name: `Cost / Active User · ${money(costPerUser, 4)}` });

  const links = [];
  categories.forEach((category) => {
    const categoryCost = categoryCosts.get(category) || 0;
    if (categoryCost > 0) {
      links.push({
        source: 0,
        target: categoryNodeIndexes.get(category),
        value: categoryCost,
      });
    }
  });
  categories.forEach((category) => {
    tiers.forEach((tier) => {
      const tierCost = tierCosts.get(`${category}|${tier}`) || 0;
      if (tierCost > 0) {
        links.push({
          source: categoryNodeIndexes.get(category),
          target: tierNodeIndexes.get(tier),
          value: tierCost,
        });
      }
    });
  });
  tiers.forEach((tier) => {
    const tierTotal = [...tierCosts.entries()]
      .filter(([key]) => key.endsWith(`|${tier}`))
      .reduce((sum, [, value]) => sum + value, 0);
    if (tierTotal > 0) {
      links.push({
        source: tierNodeIndexes.get(tier),
        target: metricIndex,
        value: tierTotal,
      });
    }
  });

  return links.length > 0 ? { nodes, links } : null;
}

function buildWaterfall(totals) {
  const { computeSpend, databaseSpend, allocated, unallocated } = totals;
  return [
    { name: 'Total spend', base: 0, amount: totals.spend, fill: COLORS.Compute },
    { name: 'Compute', base: 0, amount: computeSpend, fill: COLORS.Compute },
    { name: 'Databases', base: computeSpend, amount: databaseSpend, fill: COLORS.Databases },
    { name: 'Allocated', base: 0, amount: allocated, fill: COLORS.Pro },
    { name: 'Unallocated', base: allocated, amount: unallocated, fill: COLORS.Enterprise },
  ];
}

function SankeyNode({ x, y, width, height, payload }) {
  const metricNode = payload.name.startsWith('Cost / Active User');
  const fill = payload.name === 'Total Cloud Spend'
    ? COLORS.Compute
    : COLORS[payload.name] || COLORS.Untagged;
  return (
    <g>
      <rect x={x} y={y} width={width} height={height} rx={3} fill={fill} />
      <text
        x={metricNode ? x - 8 : x + width + 8}
        y={y + height / 2}
        dy="0.35em"
        textAnchor={metricNode ? 'end' : 'start'}
        fill="#d8e2ef"
        fontSize="10"
      >
        {payload.name}
      </text>
    </g>
  );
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
  const [anomalies, setAnomalies] = useState([]);
  const [category, setCategory] = useState('All');
  const [state, setState] = useState({ loading: true, error: '' });
  const [anomalyState, setAnomalyState] = useState({ loading: true, error: '' });

  useEffect(() => {
    const controller = new AbortController();
    fetchUnitEconomics(controller.signal)
      .then((data) => {
        setRows(data);
        setState({ loading: false, error: '' });
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          setState({ loading: false, error: error.message });
        }
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchAnomalies(controller.signal)
      .then((data) => {
        setAnomalies(data);
        setAnomalyState({ loading: false, error: '' });
      })
      .catch((error) => {
        if (error.name !== 'AbortError') {
          setAnomalyState({ loading: false, error: error.message });
        }
      });
    return () => controller.abort();
  }, []);

  const { daily, tiers } = useMemo(() => summarize(rows, category), [rows, category]);
  const totals = useMemo(() => {
    const computeSpend = daily.reduce((sum, day) => sum + day.compute_cost, 0);
    const databaseSpend = daily.reduce((sum, day) => sum + day.database_cost, 0);
    const spend = computeSpend + databaseSpend;
    const activeUserDays = daily.reduce((sum, day) => sum + day.daily_active_users, 0);
    const premiumActiveUserDays = daily.reduce((sum, day) => sum + day.premium_active_users, 0);
    const premiumAllocatedSpend = tiers
      .filter((tier) => ['Pro', 'Enterprise'].includes(tier.plan_tier))
      .reduce((sum, tier) => sum + tier.allocated_cost, 0);
    const allocated = daily.reduce((sum, day) => sum + day.allocated_cost, 0);
    return {
      spend,
      computeSpend,
      databaseSpend,
      activeUserDays,
      premiumActiveUserDays,
      premiumAllocatedSpend,
      allocated,
      costPerUser: activeUserDays ? spend / activeUserDays : 0,
      premiumCostPerUser: premiumActiveUserDays ? premiumAllocatedSpend / premiumActiveUserDays : 0,
      unallocated: Math.max(0, spend - allocated),
    };
  }, [daily, tiers]);
  const sankeyData = useMemo(
    () => buildSankey(rows, category, totals.costPerUser),
    [rows, category, totals.costPerUser],
  );
  const waterfallData = useMemo(() => buildWaterfall(totals), [totals]);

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
            <MetricCard label="Allocated cost per premium user-day" value={money(totals.premiumCostPerUser, 4)} detail="Pro + Enterprise allocated spend ÷ their user-days" accent="orange" />
            <MetricCard label="Unallocated spend" value={money(totals.unallocated)} detail="Days without usable DAU" accent="orange" />
          </section>

          <section className="panel waterfall-panel">
            <div className="panel-heading">
              <div><p className="eyebrow">ALLOCATION WATERFALL</p><h2>Spend components and coverage</h2></div>
              <span className="panel-meta">USD / selected period</span>
            </div>
            <div className="chart-wrap waterfall-wrap">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={waterfallData} margin={{ top: 18, right: 8, left: 4, bottom: 0 }}>
                  <CartesianGrid stroke="#253143" strokeDasharray="4 5" vertical={false} />
                  <XAxis dataKey="name" tickLine={false} axisLine={false} />
                  <YAxis tickFormatter={(value) => `$${value}`} tickLine={false} axisLine={false} width={54} />
                  <Tooltip contentStyle={{ background: '#182231', border: '1px solid #2d3c51', borderRadius: 10 }} formatter={(value) => money(value)} />
                  <Bar dataKey="base" stackId="waterfall" fill="transparent" isAnimationActive={false} />
                  <Bar dataKey="amount" stackId="waterfall" radius={[6, 6, 0, 0]}>
                    {waterfallData.map((item) => <Cell key={item.name} fill={item.fill} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="panel anomaly-panel">
            <div className="panel-heading">
              <div><p className="eyebrow">WEEK 4 MONITOR</p><h2>Latest resource cost anomalies</h2></div>
              <span className="panel-meta">{anomalies.length} latest flagged resources</span>
            </div>
            <p className="footnote">Isolation Forest flags the configured 5% most unusual resource-day patterns. A flag can reflect a cost increase or decrease; review the variance and context before treating it as a spend incident.</p>
            {anomalyState.loading && <div className="notice">Loading Isolation Forest results…</div>}
            {anomalyState.error && <div className="notice error">{anomalyState.error}</div>}
            {!anomalyState.loading && !anomalyState.error && anomalies.length === 0 && (
              <div className="notice">No resource anomalies were found in the latest scan.</div>
            )}
            {!anomalyState.loading && !anomalyState.error && anomalies.length > 0 && (
              <div className="table-scroll anomaly-scroll">
                <table>
                  <thead><tr><th>Date</th><th>Resource</th><th>Daily cost</th><th>7-day baseline</th><th>Variance</th><th>Score</th></tr></thead>
                  <tbody>
                    {anomalies.slice(0, 10).map((row) => (
                      <tr key={`${row.usage_date}-${row.resource_label}`}>
                        <td>{row.usage_date}</td>
                        <td>{row.resource_label}</td>
                        <td>{money(row.daily_cost)}</td>
                        <td>{money(row.rolling_7d_cost)}</td>
                        <td>{Number(row.pct_vs_rolling_7d || 0).toLocaleString('en-US', { style: 'percent', maximumFractionDigits: 1 })}</td>
                        <td>{Number(row.anomaly_score || 0).toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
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

          <section className="panel sankey-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">COST FLOW</p>
                <h2>Cloud spend → business unit → cost per unit</h2>
              </div>
              <span className="panel-meta">PLAN TIER / ACTIVE USER-DAY</span>
            </div>
            <div className="sankey-wrap">
              {sankeyData ? (
                <ResponsiveContainer width="100%" height="100%">
                  <Sankey
                    data={sankeyData}
                    node={SankeyNode}
                    nodePadding={18}
                    nodeWidth={12}
                    link={{ stroke: '#6b8afd', strokeOpacity: 0.28 }}
                    margin={{ top: 18, right: 180, bottom: 18, left: 120 }}
                  />
                </ResponsiveContainer>
              ) : (
                <div className="notice">No allocated spend is available for this view.</div>
              )}
            </div>
            <p className="footnote">The final node is the exact filtered cost-per-active-user-day metric. Link widths preserve allocated spend.</p>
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
