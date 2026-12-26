# Builds dashboard_data.csv.gz from the raw CSVs. Run once: python prepare_data.py
import duckdb, pandas as pd
con = duckdb.connect()
for st in duckdb.extract_statements(open('zippto.sql').read()):
    con.execute(st)
o = con.execute("SELECT * FROM orders_clean").df()
o = o.merge(pd.read_csv('experiment_assignment.csv')[['customer_id','experiment_group']], on='customer_id', how='left')
o['hour'] = o.ts_ist.dt.hour
o['band'] = pd.cut(o.hour, [-1,3,11,16,23], labels=['Night 00-04','Morning 04-12','Afternoon 12-17','Evening 17-24'])
o['date'] = o.ts_ist.dt.date
o['week'] = (o.ts_ist.dt.normalize() - pd.to_timedelta(o.ts_ist.dt.weekday, unit='D')).dt.date
o['on_time'] = (o.delivered_minutes <= o.promised_minutes).astype(int)
# Night store cost: spread each city's weekly cost over that city's night orders that week
stores = pd.read_csv('stores.csv')
weekly = con.execute("SELECT night_store_cost_per_store_per_night_inr FROM cost").fetchone()[0] * 7 * stores[stores.night_enabled].groupby('city').size()
night = o.is_night & o.since_launch
n = o[night].groupby(['city','week']).size()
share = (weekly.reindex(n.index.get_level_values('city')).to_numpy() / n)
o['store_cost'] = 0.0
o.loc[night,'store_cost'] = share.reindex(pd.MultiIndex.from_frame(o.loc[night,['city','week']])).to_numpy()
o['margin'] = o.net_revenue - o.rider_cost - o.packaging - o.store_cost
cols = ['order_id','customer_id','store_id','city','date','week','hour','band','since_launch','experiment_group','gmv','refund','margin','on_time','discount','delivery_fee','rider_cost']
o[cols].round(4).to_csv('dashboard_data.csv.gz', index=False)
check = o[o.since_launch].groupby('is_night').margin.mean().round(2)
print(len(o), check.to_dict())
