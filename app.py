import glob
import re
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
TEAL, AMBER, RED, GREEN, MUTED = "#6D28D9", "#F59E0B", "#E11D48", "#059669", "#A5A7C0"
CITY_COLORS = {"Bengaluru": "#6D28D9", "Mumbai": "#0EA5E9", "Gurugram": "#F59E0B", "Hyderabad": "#EC4899"}

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;700;800&display=swap');
html,body,.stApp,p,h1,h2,h3,label,button,input{font-family:'Plus Jakarta Sans',sans-serif}
[data-testid="stSidebar"]{background:#17153B}
[data-testid="stSidebar"] p,[data-testid="stSidebar"] label{color:#E8E7FF}
.st-key-page label{width:100%;padding:8px 12px;border-radius:10px;margin:1px 0}
.st-key-page label>div:first-child{display:none}
.st-key-page label:hover{background:#2E2A6B}
.st-key-page label:has(input:checked){background:#6D28D9}
.st-key-page label:has(input:checked) p{color:#fff;font-weight:700}
.st-key-clear button p{color:#17153B}
.hero{background:linear-gradient(115deg,#17153B,#4C1D95 60%,#7C3AED);border-radius:22px;padding:26px 30px;margin-bottom:20px}
.hero h1{margin:0;padding:0;font-size:28px;font-weight:800;color:#fff}.hero p{margin:6px 0 0;color:#DDD6FE}
.card{background:#fff;border:1px solid #E6E6F2;border-radius:18px;padding:16px 18px;margin-bottom:14px;box-shadow:0 6px 20px rgba(23,21,59,.06);transition:.2s}
.card:hover{transform:translateY(-3px);box-shadow:0 12px 28px rgba(109,40,217,.16)}
.card span{color:#6B6D8A;font-size:13px;font-weight:500}.card b{display:block;font-size:26px;font-weight:800}
.logo{font-size:30px;font-weight:800;color:#C4B5FD}
[data-testid="stPlotlyChart"]{border-radius:18px;overflow:hidden;box-shadow:0 6px 20px rgba(23,21,59,.06)}
</style>""", unsafe_allow_html=True)

@st.cache_data
def load():
    d = pd.read_csv("dashboard_data.csv.gz")
    d["night"] = d.hour < 4
    return d

full = load()

def cards(items):
    for i in range(0, len(items), 4):
        for col, (label, value, color) in zip(st.columns(4), items[i:i+4]):
            col.markdown(f'<div class="card"><span>{label}</span><b style="color:{color}">{value}</b></div>', unsafe_allow_html=True)

def show(fig, title, height=340):
    fig.update_layout(title=title, height=height, template="plotly_white", paper_bgcolor="#fff", font_family="Plus Jakarta Sans",
                      plot_bgcolor="#fff", margin=dict(l=10, r=10, t=50, b=10), legend_title_text="")
    st.plotly_chart(fig, theme=None, config={"scrollZoom": True, "displaylogo": False})

def money(x):
    return f"−₹{abs(x):,.2f}" if x < 0 else f"₹{x:,.2f}"

def crore(x):
    return f"₹{x/1e7:.2f} cr"

with st.sidebar:
    st.markdown('<div class="logo">🌙 zippto</div>Night Owl analytics', unsafe_allow_html=True)
    page = st.radio("Menu", ["🏠 Overview", "🌙 Night operations", "💰 Profitability", "🧪 Free delivery test", "🎯 Decision simulator", "📈 Demand forecast", "🔁 Night habit",
                             "👥 Customers & delivery", "🔎 Drill down", "🛡️ Data quality", "✅ 12 answers", "📝 CFO memo", "💬 Ask the data"], key="page", label_visibility="collapsed")
    st.divider()
    period = st.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"])
    base = full[full.since_launch] if period.startswith("Since") else full
    picks = {}
    for col, label in [("city", "City"), ("band", "Hour band"), ("week", "Week starting"), ("experiment_group", "Experiment group")]:
        options = sorted(base[col].dropna().unique())
        if col in st.session_state:  # drop choices that do not exist in this period
            st.session_state[col] = [v for v in st.session_state[col] if v in options]
        picks[col] = st.multiselect(label, options, placeholder="All", key=col)
    st.button("Clear filters", key="clear", on_click=lambda: [st.session_state.update({c: []}) for c in picks])

df = base
for col, values in picks.items():
    if values:
        df = df[df[col].isin(values)]

st.markdown(f'<div class="hero"><h1>{page}</h1><p>Zippto Night Owl · See every order. Understand every night. · {period}</p></div>', unsafe_allow_html=True)

FIXED = ("🧪 Free delivery test", "🎯 Decision simulator", "📈 Demand forecast", "🔁 Night habit", "🛡️ Data quality", "✅ 12 answers", "📝 CFO memo")
if df.empty and page not in FIXED:
    st.info("No orders match these filters. Clear a filter to see data.")
    st.stop()

night = df[df.night]

if page == "🏠 Overview":
    m = df.margin.mean()
    cards([("Delivered orders", f"{len(df):,}", TEAL), ("GMV", crore(df.gmv.sum()), TEAL),
           ("Net GMV (after refunds)", crore(df.gmv.sum() - df.refund.sum()), TEAL),
           ("Average order value", money(df.gmv.mean()), TEAL),
           ("Margin per order", money(m), GREEN if m >= 0 else RED),
           ("Night order share", f"{df.night.mean()*100:.2f}%", AMBER),
           ("On time", f"{df.on_time.mean()*100:.2f}%", TEAL),
           ("Refund rate", f"{df.refund.sum()/df.gmv.sum()*100:.2f}%", AMBER)])
    a, b = st.columns([2, 1])
    with a:
        w = df.groupby(["week", "city"]).size().reset_index(name="orders")
        show(px.area(w, x="week", y="orders", color="city", color_discrete_map=CITY_COLORS), "Weekly orders by city")
    with b:
        c = df.groupby("city").size().reset_index(name="orders")
        fig = px.bar(c, x="city", y="orders", color="city", color_discrete_map=CITY_COLORS)
        fig.update_layout(title="Click a city for details", height=340, showlegend=False)
        event = st.plotly_chart(fig, on_select="rerun", key="cityclick")
    if event.selection.points:
        city = event.selection.points[0]["x"]
        x = df[df.city == city]
        st.subheader(f"{city} in detail")
        cards([("Orders", f"{len(x):,}", TEAL), ("Night share", f"{x.night.mean()*100:.2f}%", AMBER),
               ("Margin per order", money(x.margin.mean()), GREEN if x.margin.mean() >= 0 else RED), ("On time", f"{x.on_time.mean()*100:.2f}%", TEAL)])
    w = df.groupby("week").agg(gmv=("gmv", "sum"), aov=("gmv", "mean"), margin=("margin", "mean")).reset_index()
    for col, (y, t) in zip(st.columns(3), [("gmv", "Weekly GMV (₹)"), ("aov", "Average order (₹)"), ("margin", "Margin per order (₹)")]):
        with col:
            show(px.line(w, x="week", y=y, markers=True, color_discrete_sequence=[TEAL]), t, 280)

elif page == "🌙 Night operations":
    if night.empty:
        st.info("The current filters leave no night orders (00:00 to 04:00).")
        st.stop()
    cm = night.margin.mean()
    if cm < 0:
        st.error(f"Night orders are losing {money(abs(cm))} each with the current filters.")
    cards([("Night orders", f"{len(night):,}", AMBER), ("Night GMV", crore(night.gmv.sum()), AMBER),
           ("Night average order", money(night.gmv.mean()), AMBER),
           ("Night repeat rate", f"{(night.customer_id.value_counts() >= 2).mean()*100:.2f}%", GREEN)])
    a, b = st.columns(2)
    with a:
        h = night.groupby(["hour", "city"]).size().reset_index(name="orders")
        show(px.bar(h, x="hour", y="orders", color="city", color_discrete_map=CITY_COLORS), "Night demand by hour")
    with b:
        s = night.groupby(["store_id", "city"]).margin.mean().reset_index().sort_values("margin")
        show(px.bar(s, x="margin", y="store_id", color="city", orientation="h", color_discrete_map=CITY_COLORS), "Night margin per order by store (₹)", 440)

elif page == "💰 Profitability":
    st.caption("Margin = 22% × (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost. Refunds are not subtracted.")
    net = 0.22 * (df.gmv - df.discount) + df.delivery_fee
    store = net - df.rider_cost - 7 - df.margin
    which = st.radio("Margin build-up per order for", ["Night", "Day"], horizontal=True)
    sel = df.night if which == "Night" else ~df.night
    if sel.any():
        vals = [df.gmv[sel].mean(), -(df.gmv - net + df.delivery_fee)[sel].mean(), df.delivery_fee[sel].mean(),
                -df.rider_cost[sel].mean(), -7, -store[sel].mean(), 0]
        show(go.Figure(go.Waterfall(x=["GMV", "Goods cost and discount", "Delivery fee", "Rider", "Packaging", "Night store", "Margin"],
             y=vals, measure=["absolute"] + ["relative"]*5 + ["total"], text=[f"{v:,.1f}" for v in vals[:-1]] + [money(df.margin[sel].mean())])), "From GMV to margin (₹ per order)", 400)
    st.markdown("**Margin per order (₹) by hour band and city**")
    st.dataframe(df.pivot_table(index="band", columns="city", values="margin", aggfunc="mean").round(2))
    heat = df.pivot_table(index="city", columns="hour", values="margin", aggfunc="mean").round(1)
    show(px.imshow(heat, color_continuous_scale="RdYlGn", color_continuous_midpoint=0, aspect="auto"), "Margin per order (₹): city × hour")
    a, b = st.columns(2)
    with a:
        c = df.groupby(["city", df.night.map({True: "Night", False: "Day"})]).margin.mean().reset_index()
        show(px.bar(c, x="city", y="margin", color="night", barmode="group", color_discrete_map={"Day": TEAL, "Night": RED}), "Day vs night margin per order (₹)")
    with b:
        t = df.groupby("city").margin.sum().sort_values()
        show(go.Figure(go.Bar(x=t.index, y=t.values, marker_color=[GREEN if v >= 0 else RED for v in t.values])), "Total margin by city (₹)")

elif page == "🧪 Free delivery test":
    st.warning("Verdict: free delivery adds night orders but lowers margin. Stop the free delivery offer.")
    st.caption("This page uses all assigned users since launch, so the sidebar filters do not apply.")
    cards([("Night orders per user: free", "0.747", TEAL), ("Night orders per user: control", "0.650", MUTED),
           ("Order lift", "+14.85%", GREEN), ("Night margin per user", "−₹12.48", RED)])
    users = {"free_delivery": 21098, "control": 20902}
    n = full[full.since_launch & full.night]
    w = n.groupby(["week", "experiment_group"]).size().unstack()
    for g, u in users.items():
        w[g] = w[g] / u
    lift = (w.free_delivery / w.control - 1) * 100
    a, b = st.columns(2)
    with a:
        show(px.line(w.reset_index(), x="week", y=list(users), markers=True, color_discrete_sequence=[TEAL, MUTED]), "Night orders per assigned user")
    with b:
        show(go.Figure(go.Bar(x=lift.index, y=lift.values, marker_color=AMBER)), "Novelty effect: weekly lift (%)")
    st.dataframe(pd.DataFrame({
        "Per assigned user": ["Night conversion (points)", "Night orders", "Night AOV (₹)", "Night margin (₹)", "All-day margin (₹)"],
        "Difference": [0.35, 0.097, 0.99, -12.48, -7.47], "95% CI low": [-0.43, 0.067, -4.04, -14.16, -13.77],
        "95% CI high": [1.14, 0.126, 6.28, -10.80, -1.16], "p-value": ["0.38", "<0.001", "0.70", "<0.001", "0.02"]}), hide_index=True)
    st.markdown("**Was the split fair? (before launch)**")
    st.dataframe(pd.DataFrame({"Check": ["Group size", "Orders per user", "GMV per user", "Margin per user", "City mix"],
        "p-value": [0.34, 0.83, 0.53, 0.48, 0.49], "Result": ["Balanced"]*5}), hide_index=True)
    st.caption("Intervals from experiment.py. Margins here exclude the fixed night store cost.")

elif page == "🎯 Decision simulator":
    st.caption("What if? Uses the two levels the experiment measured: everyone pays the night fee, or gets it free. Mixes in between are interpolated. Sidebar filters do not apply.")
    cities = st.multiselect("Cities that stay open at night", list(CITY_COLORS), default=["Bengaluru", "Mumbai"])
    share = st.slider("Share of users given free night delivery (%)", 0, 100, 0, 10) / 100
    n = full[full.since_launch & full.night].copy()
    weekly = 2300 * 7 * 4  # ₹ per city per week: 4 night stores
    n["store_share"] = weekly / n.groupby(["city", "week"]).order_id.transform("size")
    n["before_store"] = n.margin + n.store_share
    rows = []
    for city in CITY_COLORS:
        c = n[n.city == city]
        def arm(g, users):
            x = c[c.experiment_group == g]
            return len(x) * 42000 / users, x.before_store.sum() * 42000 / users
        (o0, m0), (o1, m1) = arm("control", 20902), arm("free_delivery", 21098)
        orders, contrib = (1-share)*o0 + share*o1, (1-share)*m0 + share*m1
        rows.append((city, orders, contrib - weekly*8, orders/(4*56), 2300/(contrib/orders)))
    r = pd.DataFrame(rows, columns=["city", "orders", "profit", "per_store_night", "break_even"])
    kept = r[r.city.isin(cities)]
    total = kept.profit.sum()
    cards([("Night profit, 8 weeks", money(total), GREEN if total >= 0 else RED),
           ("Night orders", f"{kept.orders.sum():,.0f}", TEAL),
           ("Profit per night order", money(total/kept.orders.sum()) if len(kept) else "n/a", GREEN if total >= 0 else RED),
           ("Cities open", str(len(kept)), AMBER)])
    fig = go.Figure([go.Bar(name="Orders per store per night", x=r.city, y=r.per_store_night, marker_color=TEAL),
                     go.Bar(name="Needed to break even", x=r.city, y=r.break_even, marker_color=AMBER)])
    fig.update_layout(barmode="group")
    show(fig, "Is each city busy enough at night?")
    st.caption("Assumes closing a city changes nothing else. Lost customers or day orders are not modelled.")

elif page == "📈 Demand forecast":
    st.caption("Next 4 weeks of night orders: each weekday's average over the last 4 weeks. Uses the city filter only.")
    n = full[full.since_launch & full.night]
    if picks["city"]:
        n = n[n.city.isin(picks["city"])]
    daily = n.groupby("date").size()
    daily.index = pd.to_datetime(daily.index)
    def predict(history, dates):
        recent = history.tail(28)
        avg = recent.groupby(recent.index.dayofweek).mean()
        return pd.Series([avg[d.dayofweek] for d in dates], index=dates)
    train, test = daily.iloc[:-14], daily.iloc[-14:]
    error = ((predict(train, test.index) - test).abs() / test).mean() * 100
    future = predict(daily, pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=28))
    cards([("Forecast, next 4 weeks", f"{future.sum():,.0f}", TEAL), ("Average per night", f"{future.mean():,.0f}", TEAL),
           ("Error on last 2 weeks (MAPE)", f"{error:.1f}%", AMBER)])
    show(go.Figure([go.Scatter(x=daily.index, y=daily.values, name="Actual", line_color=TEAL),
                    go.Scatter(x=future.index, y=future.values, name="Forecast", line=dict(color=AMBER, dash="dash"))]), "Night orders per day", 420)
    st.caption("Assumes the current fee mix continues. 8 weeks is a short history, and holidays are not modelled.")

elif page == "🔁 Night habit":
    st.caption("Do night users order more in the day too? Day orders per customer, 8 weeks before launch vs 8 weeks after. All customers who ordered.")
    night_ids = set(full[full.since_launch & full.night].customer_id)
    day = full[~full.night]
    ids = pd.Index(full.customer_id.unique())
    t = pd.DataFrame(index=ids)
    t["Before"] = day[~day.since_launch].customer_id.value_counts()
    t["After"] = day[day.since_launch].customer_id.value_counts()
    t = t.fillna(0)
    t["group"] = ["Night users" if i in night_ids else "Others" for i in t.index]
    g = t.groupby("group")[["Before", "After"]].mean()
    change = g.After - g.Before
    did = change["Night users"] - change["Others"]
    cards([("Night users: change in day orders", f"{change['Night users']:+.2f}", TEAL),
           ("Others: change in day orders", f"{change['Others']:+.2f}", MUTED),
           ("Difference (night minus others)", f"{did:+.2f}", GREEN if did > 0 else RED)])
    show(px.bar(g.reset_index().melt("group"), x="group", y="value", color="variable", barmode="group",
                color_discrete_sequence=[MUTED, TEAL], labels={"value": "Day orders per customer"}), "Before vs after launch")
    st.warning("This is a comparison, not proof: customers chose to order at night, so they may differ from others.")

elif page == "👥 Customers & delivery":
    freq = df.customer_id.value_counts()
    cards([("Customers", f"{len(freq):,}", TEAL), ("Repeat rate (2+ orders)", f"{(freq >= 2).mean()*100:.2f}%", GREEN),
           ("Orders per customer", f"{freq.mean():.2f}", TEAL), ("Late orders", f"{int((df.on_time == 0).sum()):,}", RED)])
    a, b = st.columns(2)
    with a:
        f = freq.clip(upper=10).value_counts().sort_index()
        show(px.bar(x=[str(i) if i < 10 else "10+" for i in f.index], y=f.values, labels={"x": "Orders", "y": "Customers"}, color_discrete_sequence=[TEAL]), "How often customers order")
    with b:
        o = df.groupby("hour").on_time.mean() * 100
        show(px.line(x=o.index, y=o.values, markers=True, labels={"x": "Hour", "y": "On time %"}, color_discrete_sequence=[AMBER]), "On-time delivery by hour")

elif page == "🔎 Drill down":
    city = st.selectbox("1. City", sorted(df.city.unique()))
    d = df[df.city == city]
    st.dataframe(d.groupby("store_id").agg(orders=("order_id", "size"), gmv=("gmv", "sum"), margin_per_order=("margin", "mean")).round(2))
    store = st.selectbox("2. Store", sorted(d.store_id.unique()))
    d = d[d.store_id == store]
    day = st.selectbox("3. Date", sorted(d.date.unique(), reverse=True))
    t = d[d.date == day][["order_id", "hour", "gmv", "refund", "margin", "on_time"]].sort_values("hour")
    st.dataframe(t, hide_index=True)
    st.download_button("Download these orders (CSV)", t.to_csv(index=False), f"{store}_{day}.csv", "text/csv")

elif page == "🛡️ Data quality":
    cards([("Raw rows", "340,249", MUTED), ("After removing duplicates", "336,547", TEAL),
           ("Clean delivered orders", "316,981", GREEN), ("UTC rows converted", "102,224", AMBER)])
    show(go.Figure(go.Waterfall(x=["Raw", "Duplicates", "Test", "Cancelled", "Refund rows", "Clean"],
         measure=["absolute", "relative", "relative", "relative", "relative", "total"],
         y=[340249, -3702, -900, -8661, -10005, 0])), "From raw rows to clean orders")
    st.dataframe(pd.DataFrame([("Duplicate order rows", "3,702", "One row per order_id, app copy kept"),
        ("Test orders", "900", "Excluded using is_test"), ("Cancelled orders", "8,661", "Only delivered orders kept"),
        ("Refunds as negative rows", "10,005", "Linked to the original order"), ("Non-standard city names (raw rows)", "102,359", "13 spellings mapped to 4 cities"),
        ("UTC timestamps mixed with IST", "102,224", "UTC plus 5 h 30 min")], columns=["Issue", "Rows", "Fix"]), hide_index=True)
    st.markdown("**Pipeline:** Raw CSV → remove duplicates → UTC to IST → fix city names → attach refunds → delivered, non-test orders → metrics → dashboard")


elif page == "✅ 12 answers":
    a = ["316,981", "Bengaluru ₹3.21 cr, Mumbai ₹2.92 cr, Gurugram ₹1.70 cr, Hyderabad ₹1.68 cr", "16.89%", "Night ₹475.08, day ₹575.30",
         "Night 80.31%, day 66.58%", "Night −₹21.52, day ₹97.17", "Hyderabad, −₹52.14", "85.72%", "Night 2.72%, day 1.81%", "3,702", "102,224",
         "Free 0.7467, control 0.6501, lift 14.85%"]
    q = ["Clean delivered orders", "Net GMV by city", "Night order share", "Average order value", "On-time %", "Margin per order",
         "Worst night city", "Night repeat rate", "Refund rate", "Duplicates removed", "UTC raw rows", "Night orders per assigned user"]
    st.dataframe(pd.DataFrame({"#": range(1, 13), "Question": q, "Answer": a}), hide_index=True, height=460)
    with st.expander("Show the SQL behind these answers"):
        files = sorted(glob.glob("*.sql"))
        if files:
            st.code(open(files[0], encoding="utf-8").read(), language="sql")
        else:
            st.info("The SQL file is not in the repository yet.")

elif page == "📝 CFO memo":
    memo = """### Decision
Stop free night delivery. Keep night delivery, with the fee, in Bengaluru and Mumbai and review in 4 weeks. Pause Gurugram and Hyderabad unless a costed plan closes the gap.

### Evidence
1. Night orders lose ₹21.52 each; day orders earn ₹97.17.
2. Free delivery raised night orders 14.85% but cut night margin per user by ₹12.48 (before store cost). The lift faded from 37% to about 0% by week 8.
3. With the fee for everyone, estimated night margin per order is +₹7.64 in Bengaluru, −₹1.11 in Mumbai, −₹43.29 in Hyderabad and −₹46.43 in Gurugram.

### Risks
Only 8 weeks of data. City estimates assume everyone behaves like the control group. Effects of pausing cities are untested. Subtracting refunds makes night margin about −₹34."""
    st.markdown(memo)
    st.download_button("Download memo", memo, "cfo_memo.md")

elif page == "💬 Ask the data":
    st.caption("Keyword search over your data (not an AI model). Try: night margin in Hyderabad, day AOV, Mumbai refund rate. Sidebar filters apply.")
    ask = st.chat_input("e.g. loss in last week, night margin in Hyderabad and Mumbai")
    if ask:
        t, x, scope = ask.lower(), df, []
        cities = [c for c in CITY_COLORS if c.lower() in t]
        if cities:
            x = x[x.city.isin(cities)]
        night_word, day_word = bool(re.search(r"\bnight\b", t)), bool(re.search(r"\bday\b", t))
        if night_word != day_word:
            x = x[x.night == night_word]
            scope.append("night" if night_word else "day")
        if "last week" in t and len(x):
            latest = full.week.max()
            x = x[x.week == latest]
            scope.append(f"week starting {latest}")
        loss = bool(re.search(r"\b(loss|lose|lost|losing)\b", t))
        if loss and not scope[:1] in (["night"], ["day"]):
            x = x[x.night]
            scope.insert(0, "night")
        def total(d):
            v = d.margin.sum()
            return f"{'loss' if v < 0 else 'profit'} of {money(abs(v))} ({money(d.margin.mean())} per order)"
        metrics = {"margin": lambda d: money(d.margin.mean()) + " per order", "aov": lambda d: money(d.gmv.mean()),
                   "gmv": lambda d: crore(d.gmv.sum()), "on time": lambda d: f"{d.on_time.mean()*100:.2f}%",
                   "refund": lambda d: f"{d.refund.sum()/d.gmv.sum()*100:.2f}%",
                   "repeat": lambda d: f"{(d.customer_id.value_counts() >= 2).mean()*100:.2f}%", "order": lambda d: f"{len(d):,}"}
        key = "total margin" if loss or "profit" in t else next((k for k in metrics if k in t), None)
        calc = total if key == "total margin" else metrics.get(key)
        st.chat_message("user").write(ask)
        if calc and len(x):
            lines = [f"**{key.title()}**: {calc(x)}"]
            if len(cities) > 1:
                lines += [f"- {c}: {calc(x[x.city == c])}" for c in cities if (x.city == c).any()]
            lines.append(f"\n{', '.join(scope) or 'day and night'} · {', '.join(cities) or 'all cities'} · {period} · {len(x):,} orders")
            st.chat_message("assistant").write("\n".join(lines))
        else:
            st.chat_message("assistant").write("I can't answer that. Try: loss, margin, orders, GMV, AOV, on time, refund or repeat.")
