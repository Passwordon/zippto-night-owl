import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")
TEAL, AMBER, RED, GREEN, MUTED = "#14B8A6", "#F59E0B", "#EF4444", "#22C55E", "#94A3B8"
CITY_COLORS = {"Bengaluru": TEAL, "Mumbai": "#60A5FA", "Gurugram": AMBER, "Hyderabad": "#F472B6"}

st.markdown("""<style>
.hero{background:linear-gradient(120deg,#0f766e,#1e3a5f 55%,#16263A);border-radius:18px;padding:22px 28px;margin-bottom:18px}
.hero h1{margin:0;padding:0;font-size:28px;color:#fff}.hero p{margin:4px 0 0;color:#cbd5e1}
.card{background:#16263A;border:1px solid #26405c;border-radius:14px;padding:14px 16px;margin-bottom:12px}
.card span{color:#94A3B8;font-size:13px}.card b{display:block;font-size:26px}
.logo{font-size:30px;font-weight:800;color:#14B8A6}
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
    fig.update_layout(title=title, height=height, template="plotly_dark", paper_bgcolor="#16263A",
                      plot_bgcolor="#16263A", margin=dict(l=10, r=10, t=50, b=10), legend_title_text="")
    st.plotly_chart(fig)

def money(x):
    return f"−₹{abs(x):,.2f}" if x < 0 else f"₹{x:,.2f}"

def crore(x):
    return f"₹{x/1e7:.2f} cr"

with st.sidebar:
    st.markdown('<div class="logo">🌙 zippto</div>Night Owl analytics', unsafe_allow_html=True)
    page = st.radio("Menu", ["🏠 Overview", "🌙 Night operations", "💰 Profitability", "🧪 Free delivery test",
                             "👥 Customers & delivery", "🔎 Drill down", "🛡️ Data quality"])
    st.divider()
    period = st.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"])
    base = full[full.since_launch] if period.startswith("Since") else full
    picks = {}
    for col, label in [("city", "City"), ("band", "Hour band"), ("week", "Week starting"), ("experiment_group", "Experiment group")]:
        picks[col] = st.multiselect(label, sorted(full[col].dropna().unique()), placeholder="All", key=col)
    st.button("Clear filters", on_click=lambda: [st.session_state.update({c: []}) for c in picks])

df = base
for col, values in picks.items():
    if values:
        df = df[df[col].isin(values)]

st.markdown(f'<div class="hero"><h1>{page}</h1><p>Zippto Night Owl · See every order. Understand every night. · {period}</p></div>', unsafe_allow_html=True)

if df.empty and page not in ("🧪 Free delivery test", "🛡️ Data quality"):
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
        mix = df.night.map({True: "Night", False: "Day"}).value_counts()
        show(go.Figure(go.Pie(labels=mix.index, values=mix.values, hole=.65, marker_colors=[TEAL if x == "Day" else AMBER for x in mix.index])), "Day vs night")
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
    st.caption("Intervals from experiment.py. Margins here exclude the fixed night store cost.")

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

else:
    cards([("Raw rows", "340,249", MUTED), ("After removing duplicates", "336,547", TEAL),
           ("Clean delivered orders", "316,981", GREEN), ("UTC rows converted", "102,224", AMBER)])
    show(go.Figure(go.Waterfall(x=["Raw", "Duplicates", "Test", "Cancelled", "Refund rows", "Clean"],
         measure=["absolute", "relative", "relative", "relative", "relative", "total"],
         y=[340249, -3702, -900, -8661, -10005, 0])), "From raw rows to clean orders")
    st.markdown("**Pipeline:** Raw CSV → remove duplicates → UTC to IST → fix city names → attach refunds → delivered, non-test orders → metrics → dashboard")
