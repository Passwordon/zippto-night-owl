import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    return pd.read_csv("dashboard_data.csv.gz")

df = load()
st.title("Zippto Night Owl: do late-night orders make money?")

with st.sidebar:
    st.header("Filters")
    period = st.radio("Period", ["Since launch (28 Sep)", "All 16 weeks"])
    if period.startswith("Since"):
        df = df[df.since_launch]
    pick = {}
    for col, label in [("city", "City"), ("band", "Hour band"), ("week", "Week starting"),
                       ("experiment_group", "Experiment group")]:
        pick[col] = st.multiselect(label, sorted(df[col].dropna().unique()), placeholder="All")
    for col, values in pick.items():
        if values:
            df = df[df[col].isin(values)]

if df.empty:
    st.info("No orders match these filters. Remove one to see data.")
    st.stop()

repeat = (df.customer_id.value_counts() >= 2).mean() * 100
k = st.columns(6)
k[0].metric("Orders", f"{len(df):,}")
k[1].metric("GMV", f"₹{df.gmv.sum()/1e7:.2f} cr")
k[2].metric("Average order", f"₹{df.gmv.mean():.2f}")
k[3].metric("Margin per order", f"₹{df.margin.mean():.2f}")
k[4].metric("Repeat rate", f"{repeat:.2f}%")
k[5].metric("On time", f"{df.on_time.mean()*100:.2f}%")
st.caption("Repeat rate: customers with 2 or more orders inside the current filters. "
           "Margin includes night store cost, spread over each city's night orders per week.")

def summary(by):
    g = df.groupby(by)
    return g.agg(orders=("order_id", "size"), gmv=("gmv", "sum"), avg_order=("gmv", "mean"),
                 margin_per_order=("margin", "mean"), on_time_pct=("on_time", "mean")
                 ).assign(on_time_pct=lambda t: t.on_time_pct * 100).round(2)

trend, money, exp, drill = st.tabs(["Weekly trend", "Margin by hour and city", "Experiment", "Drill down"])

with trend:
    w = summary("week")
    for col, title in [("orders", "Orders"), ("gmv", "GMV (₹)"), ("avg_order", "Average order (₹)"),
                       ("margin_per_order", "Margin per order (₹)")]:
        st.subheader(title)
        st.line_chart(w[col])

with money:
    st.subheader("Margin per order (₹): hour band by city")
    st.dataframe(df.pivot_table(index="band", columns="city", values="margin", aggfunc="mean").round(2))
    st.subheader("Margin per order by hour of day")
    st.bar_chart(df.groupby("hour").margin.mean())

with exp:
    st.subheader("Night orders by week and group")
    n = df[(df.hour < 4) & df.since_launch]
    if n.empty:
        st.info("Include the night hour band to see this chart.")
    else:
        st.line_chart(n.pivot_table(index="week", columns="experiment_group", values="order_id", aggfunc="count"))
    st.dataframe(summary("experiment_group"))
    st.caption("Full test with confidence intervals: experiment.py in the repository.")

with drill:
    city = st.selectbox("1. Choose a city", sorted(df.city.unique()))
    d = df[df.city == city]
    st.dataframe(d.groupby("store_id").agg(orders=("order_id", "size"), gmv=("gmv", "sum"),
                 margin_per_order=("margin", "mean")).round(2))
    store = st.selectbox("2. Choose a store", sorted(d.store_id.unique()))
    d = d[d.store_id == store]
    day = st.selectbox("3. Choose a date", sorted(d.date.unique(), reverse=True))
    st.dataframe(d[d.date == day][["order_id", "hour", "gmv", "refund", "margin", "on_time"]], hide_index=True)
