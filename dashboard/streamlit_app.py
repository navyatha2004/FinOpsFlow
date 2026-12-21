"""Local Streamlit dashboard for the Week 3 dbt unit-economics mart."""

import os
from pathlib import Path

import duckdb
import altair as alt
import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(
    os.environ.get("FINOPSFLOW_DB_PATH", ROOT / "data" / "processed" / "finopsflow.duckdb")
)
if not DB_PATH.is_absolute():
    DB_PATH = ROOT / DB_PATH

MODEL = (
    f'"{DB_PATH.stem}"."finopsflow"."daily_unit_economics_allocation"'
)
CATEGORIES = ["Compute", "Databases"]


st.set_page_config(
    page_title="FinOpsFlow | Unit Economics",
    page_icon="📊",
    layout="wide",
)

st.markdown(
    """
    <style>
    :root { color-scheme: dark; }
    .stApp {
        background: radial-gradient(ellipse at 14% -8%, #1b2b40 0, #0b111a 42rem);
        color: #eaf0f7;
    }
    [data-testid="stHeader"] { background: rgba(11, 17, 26, .72); }
    [data-testid="stAppViewContainer"] > .main .block-container {
        max-width: 1480px; padding-top: 1.7rem; padding-bottom: 3rem;
    }
    [data-testid="stSidebar"] {
        background: #101925; border-right: 1px solid #263548;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #a9b8ca; }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, rgba(24, 36, 52, .97), rgba(16, 25, 37, .97));
        border: 1px solid #2a3a4e; border-radius: 14px; padding: 18px 20px;
        min-height: 124px;
    }
    [data-testid="stMetricLabel"] p {
        color: #91a2b8; font-size: .73rem; font-weight: 600;
        letter-spacing: .08em; text-transform: uppercase;
    }
    [data-testid="stMetricValue"] { color: #f2f6fb; font-size: 1.8rem; font-weight: 700; }
    [data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(17, 27, 40, .86); border-color: #263548 !important;
        border-radius: 14px;
    }
    .brand-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; }
    .brand-lockup { display: flex; align-items: center; gap: 10px; color: #edf3fa; font-weight: 800; letter-spacing: -.03em; }
    .brand-mark { display: grid; place-items: center; width: 32px; height: 32px; border-radius: 10px; background: #7b9aff; color: #101927; font-size: 17px; }
    .brand-sub { color: #8191a6; font: 500 10px 'Courier New', monospace; letter-spacing: .13em; }
    .eyebrow { color: #7f93ad; font: 600 10px 'Courier New', monospace; letter-spacing: .16em; text-transform: uppercase; margin-bottom: .45rem; }
    .hero-title { color: #f1f5fb; font-size: clamp(2rem, 4vw, 3.15rem); font-weight: 750; letter-spacing: -.055em; line-height: 1.05; margin: 0; }
    .hero-title span { color: #93a6bf; }
    .hero-copy { color: #9aaabe; font-size: .95rem; margin-top: .8rem; max-width: 660px; }
    .hero-chip { color: #b8c7d9; border: 1px solid #35485f; background: #172435; border-radius: 999px; padding: 8px 12px; font: 600 10px 'Courier New', monospace; letter-spacing: .08em; white-space: nowrap; }
    .section-kicker { color: #7f93ad; font: 600 10px 'Courier New', monospace; letter-spacing: .14em; text-transform: uppercase; margin-bottom: .2rem; }
    .section-title { color: #ecf2f8; font-size: 1.08rem; font-weight: 650; margin: 0 0 .2rem; }
    .section-copy { color: #8495aa; font-size: .78rem; margin: 0 0 .8rem; }
    .method-note { border-left: 3px solid #6b8afd; background: #142033; padding: 13px 16px; border-radius: 0 9px 9px 0; color: #aab9cc; font-size: .8rem; line-height: 1.55; }
    div[data-testid="stDownloadButton"] button { border-color: #405675; color: #dce7f4; background: #182638; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=120, show_spinner="Loading the dbt unit-economics mart…")
def load_mart(database_path, modified_at):
    del modified_at  # Included in the cache key so a newly built mart is reloaded.
    with duckdb.connect(database_path, read_only=True) as connection:
        return connection.execute(
            f"""
            SELECT usage_day, service_category, plan_tier, tier_active_users,
                   total_active_users, total_api_calls, release_tag,
                   shared_effective_cost, allocated_effective_cost,
                   cost_per_active_user, allocation_status
            FROM {MODEL}
            ORDER BY usage_day, service_category, plan_tier
            """
        ).fetchdf()


def money(value, decimals=2):
    return f"${float(value or 0):,.{decimals}f}"


st.markdown(
    """
    <div class="brand-row">
      <div class="brand-lockup"><span class="brand-mark">F</span> FINOPSFLOW</div>
      <div class="brand-sub">CLOUD COST INTELLIGENCE</div>
    </div>
    <div class="eyebrow">WEEK 03 &nbsp; / &nbsp; UNIT ECONOMICS</div>
    <h1 class="hero-title">Infrastructure spend,<br><span>measured per active user.</span></h1>
    <p class="hero-copy">Track shared compute and database costs, then see how those costs distribute across your active user base.</p>
    """,
    unsafe_allow_html=True,
)

if not DB_PATH.exists():
    st.error(f"DuckDB database not found: {DB_PATH}")
    st.code(
        "python scripts/02_clean_and_load_duckdb.py\n"
        "dbt build --project-dir dbt --profiles-dir dbt",
        language="powershell",
    )
    st.stop()

try:
    rows = load_mart(str(DB_PATH), DB_PATH.stat().st_mtime_ns)
except duckdb.Error as error:
    st.error(f"Could not load {MODEL}: {error}")
    st.info("Build the Week 3 dbt mart, then refresh this page.")
    st.code("dbt build --project-dir dbt --profiles-dir dbt", language="powershell")
    st.stop()

if rows.empty:
    st.info("The dbt mart is present but has no Compute or Databases rows.")
    st.stop()

rows["usage_day"] = pd.to_datetime(rows["usage_day"]).dt.date
for column in ("shared_effective_cost", "allocated_effective_cost", "cost_per_active_user"):
    rows[column] = pd.to_numeric(rows[column], errors="coerce")

st.sidebar.markdown("<div class='eyebrow'>REPORT CONTROLS</div>", unsafe_allow_html=True)
st.sidebar.subheader("Refine this view")
available_categories = [name for name in CATEGORIES if name in set(rows["service_category"])]
selected_categories = st.sidebar.multiselect(
    "Service category",
    options=available_categories,
    default=available_categories,
)

minimum_day = rows["usage_day"].min()
maximum_day = rows["usage_day"].max()
selected_dates = st.sidebar.date_input(
    "Usage date range",
    value=(minimum_day, maximum_day),
    min_value=minimum_day,
    max_value=maximum_day,
)

filtered = rows[rows["service_category"].isin(selected_categories)].copy()
if isinstance(selected_dates, (tuple, list)):
    if len(selected_dates) == 2:
        filtered = filtered[filtered["usage_day"].between(selected_dates[0], selected_dates[1])]
    elif len(selected_dates) == 1:
        filtered = filtered[filtered["usage_day"] == selected_dates[0]]

if filtered.empty:
    st.warning("No rows match the selected filters.")
    st.stop()

st.markdown(
    f"<div class='hero-chip'>MOCK DATA &nbsp; · &nbsp; DUCKDB &nbsp; · &nbsp; DBT MART &nbsp; · &nbsp; {len(selected_categories)} CATEGORIES</div>",
    unsafe_allow_html=True,
)

# The dbt mart repeats daily cost once per plan tier, so deduplicate before
# summing service spend or DAU for dashboard totals.
daily_cost = (
    filtered[["usage_day", "service_category", "shared_effective_cost"]]
    .drop_duplicates(["usage_day", "service_category"])
)
daily_users = (
    filtered[filtered["plan_tier"].notna()][["usage_day", "plan_tier", "tier_active_users"]]
    .drop_duplicates(["usage_day", "plan_tier"])
)
user_days = int(daily_users["tier_active_users"].fillna(0).sum())
total_spend = float(daily_cost["shared_effective_cost"].fillna(0).sum())

allocated = filtered[filtered["allocation_status"] == "allocated"]
allocated_total = float(allocated["allocated_effective_cost"].fillna(0).sum())
unallocated_keys = (
    filtered.groupby(["usage_day", "service_category"])["allocation_status"]
    .apply(lambda statuses: not statuses.eq("allocated").any())
)
unallocated_key_set = set(unallocated_keys[unallocated_keys].index.tolist())
unallocated_spend = sum(
    float(row.shared_effective_cost or 0)
    for row in daily_cost.itertuples()
    if (row.usage_day, row.service_category) in unallocated_key_set
)

coverage = allocated_total / total_spend if total_spend > 0 else 0.0
metric_columns = st.columns(4)
metric_columns[0].metric("Shared compute + database spend", money(total_spend))
metric_columns[1].metric("Active user-days", f"{user_days:,}")
metric_columns[2].metric(
    "Cost per active user-day",
    money(total_spend / user_days, 4) if user_days else "—",
)
metric_columns[3].metric("Allocation coverage", f"{coverage:.1%}")
st.progress(min(1.0, max(0.0, coverage)), text=f"Allocated {money(allocated_total)} of {money(total_spend)}")

left_chart, right_chart = st.columns(2)
with left_chart:
    with st.container(border=True):
        st.markdown("<div class='section-kicker'>Spend trend</div><div class='section-title'>Daily shared infrastructure cost</div><div class='section-copy'>Effective cost by service category</div>", unsafe_allow_html=True)
        spend_chart = (
            alt.Chart(daily_cost)
            .mark_area(opacity=0.8, interpolate="monotone")
            .encode(
                x=alt.X("usage_day:T", title=None, axis=alt.Axis(format="%b %d", labelAngle=0, tickCount=7)),
                y=alt.Y("shared_effective_cost:Q", aggregate="sum", stack="zero", title="Effective cost (USD)", axis=alt.Axis(format="$,.0f")),
                color=alt.Color("service_category:N", title="Service category", scale=alt.Scale(domain=CATEGORIES, range=["#7596ff", "#42c7a5"])),
                tooltip=[
                    alt.Tooltip("usage_day:T", title="Usage day", format="%b %d, %Y"),
                    alt.Tooltip("service_category:N", title="Category"),
                    alt.Tooltip("shared_effective_cost:Q", aggregate="sum", title="Cost", format="$,.2f"),
                ],
            )
            .properties(height=310)
            .configure_view(strokeOpacity=0)
            .configure_axis(gridColor="#29384b", gridDash=[3, 4], tickColor="#35465c", labelColor="#a8b7c9", titleColor="#91a2b8", titleFontSize=10)
            .configure_legend(labelColor="#c4d0de", titleColor="#9aabc0", orient="top")
        )
        st.altair_chart(spend_chart, use_container_width=True)

with right_chart:
    with st.container(border=True):
        st.markdown("<div class='section-kicker'>Cost allocation</div><div class='section-title'>Shared spend by plan tier</div><div class='section-copy'>Proportional allocation across active users</div>", unsafe_allow_html=True)
        if allocated.empty:
            st.info("No costs were allocated for these dates. Check DAU coverage.")
        else:
            allocation_chart_data = (
                allocated.groupby(["plan_tier", "service_category"], as_index=False)
                .agg(allocated_effective_cost=("allocated_effective_cost", "sum"))
            )
            tier_order = (
                allocation_chart_data.groupby("plan_tier")["allocated_effective_cost"]
                .sum().sort_values(ascending=True).index.tolist()
            )
            allocation_chart = (
                alt.Chart(allocation_chart_data)
                .mark_bar(cornerRadiusEnd=5, height=24)
                .encode(
                    x=alt.X("allocated_effective_cost:Q", stack="zero", title="Allocated cost (USD)", axis=alt.Axis(format="$,.0f")),
                    y=alt.Y("plan_tier:N", title=None, sort=tier_order),
                    color=alt.Color("service_category:N", title="Service category", scale=alt.Scale(domain=CATEGORIES, range=["#7596ff", "#42c7a5"])),
                    tooltip=[
                        alt.Tooltip("plan_tier:N", title="Plan tier"),
                        alt.Tooltip("service_category:N", title="Category"),
                        alt.Tooltip("allocated_effective_cost:Q", title="Allocated cost", format="$,.2f"),
                    ],
                )
                .properties(height=max(190, len(tier_order) * 62))
                .configure_view(strokeOpacity=0)
                .configure_axis(gridColor="#29384b", gridDash=[3, 4], tickColor="#35465c", labelColor="#a8b7c9", titleColor="#91a2b8", titleFontSize=10)
                .configure_legend(labelColor="#c4d0de", titleColor="#9aabc0", orient="top")
            )
            st.altair_chart(allocation_chart, use_container_width=True)

st.markdown("<div class='section-kicker'>Explore</div><div class='section-title'>Daily allocation detail</div><div class='section-copy'>One row per date and service category; rows with missing DAU are retained as unallocated.</div>", unsafe_allow_html=True)
detail = (
    filtered.groupby(["usage_day", "service_category"], as_index=False)
    .agg(
        shared_effective_cost=("shared_effective_cost", "first"),
        total_active_users=("total_active_users", "first"),
        cost_per_active_user=("cost_per_active_user", "first"),
        allocation_status=(
            "allocation_status",
            lambda statuses: "allocated" if statuses.eq("allocated").any() else statuses.iloc[0],
        ),
    )
    .sort_values(["usage_day", "service_category"], ascending=[False, True])
)
st.download_button(
    "Download filtered detail",
    data=detail.to_csv(index=False).encode("utf-8"),
    file_name="finopsflow_daily_allocation.csv",
    mime="text/csv",
)
st.dataframe(
    detail,
    use_container_width=True,
    hide_index=True,
    column_config={
        "usage_day": st.column_config.DateColumn("Usage day"),
        "service_category": st.column_config.TextColumn("Service category"),
        "shared_effective_cost": st.column_config.NumberColumn("Shared cost", format="$%.2f"),
        "total_active_users": st.column_config.NumberColumn("Active users", format="%d"),
        "cost_per_active_user": st.column_config.NumberColumn("Cost / user", format="$%.4f"),
        "allocation_status": st.column_config.TextColumn("Allocation status"),
    },
)

st.caption(
    f"Allocated {money(allocated_total)} of {money(total_spend)}. "
    "Tier allocation is proportional to each tier's DAU; the source telemetry has no individual user IDs."
)

with st.expander("How the allocation works"):
    st.markdown(
        "For each date and service category, cost per active user is the shared effective cost divided by total DAU. "
        "Each plan tier receives a proportional share based on its DAU. This preserves the category cost when DAU "
        "is positive. Missing or zero DAU remains unallocated. The mock telemetry contains aggregate plan-tier counts, "
        "not individual user identities."
    )
    if unallocated_spend > 0:
        st.warning(f"{money(unallocated_spend)} could not be allocated because DAU coverage was missing or zero.")
