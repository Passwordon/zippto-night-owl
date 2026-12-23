# M4: free delivery vs control. Run from the folder with the CSVs: python experiment.py
import numpy as np, pandas as pd, duckdb
from scipy import stats

con = duckdb.connect()
for st in duckdb.extract_statements(open('zippto.sql').read()):
    con.execute(st)
o = con.execute("SELECT *, net_revenue-rider_cost-packaging AS margin FROM orders_clean").df()
e = pd.read_csv('experiment_assignment.csv')
c = pd.read_csv('customers.csv')
u = e.merge(c, on='customer_id')
T, C = 'free_delivery', 'control'
launch = pd.Timestamp('2026-09-28')

def per_user(df, name):
    g = df.groupby('customer_id').agg(**{name+'_orders':('order_id','size'), name+'_margin':('margin','sum'), name+'_gmv':('gmv','sum')})
    return g

pre, post = o[o.ts_ist < launch], o[o.ts_ist >= launch]
for df, name in [(pre,'pre'), (post[post.is_night],'night'), (post[~post.is_night],'day'), (post,'all')]:
    u = u.join(per_user(df, name), on='customer_id')
u = u.fillna({k:0 for k in u.columns if k.endswith(('_orders','_margin','_gmv'))})
u['night_conv'] = (u.night_orders > 0).astype(float)
t, k = u[u.experiment_group==T], u[u.experiment_group==C]

print('--- 1. Randomisation check')
print('users', len(t), len(k), 'split p =', round(stats.binomtest(len(t), len(u), 0.5).pvalue, 4))
for m in ['pre_orders','pre_gmv','pre_margin']:
    print(m, round(t[m].mean(),4), round(k[m].mean(),4), 'p =', round(stats.ttest_ind(t[m], k[m], equal_var=False).pvalue,4))
print('city p =', round(stats.chi2_contingency(pd.crosstab(u.experiment_group, u.city)).pvalue,4))
print('assigned_at', e.assigned_at.unique())

def diff(a, b):
    d = a.mean() - b.mean()
    se = np.sqrt(a.var()/len(a) + b.var()/len(b))
    p = 2*stats.norm.sf(abs(d/se))
    return dict(free=a.mean(), control=b.mean(), diff=d, ci_low=d-1.96*se, ci_high=d+1.96*se, p=p, lift_pct=100*d/abs(b.mean()))

print('\n--- 2. Effects per assigned user (since launch)')
rows = {m: diff(t[m], k[m]) for m in ['night_conv','night_orders','night_margin','day_orders','all_orders','all_margin']}
# AOV and margin per order are ratios: bootstrap users
rng = np.random.default_rng(42)
def ratio(num, den):
    a = t[[num,den]].to_numpy(); b = k[[num,den]].to_numpy()
    f = lambda x: x[:,0].sum()/x[:,1].sum()
    bs = np.array([f(a[rng.integers(0,len(a),len(a))]) - f(b[rng.integers(0,len(b),len(b))]) for _ in range(2000)])
    d = f(a)-f(b); lo, hi = np.percentile(bs,[2.5,97.5])
    return dict(free=f(a), control=f(b), diff=d, ci_low=lo, ci_high=hi, p=2*stats.norm.sf(abs(d/bs.std())), lift_pct=100*d/abs(f(b)))
rows['night_AOV'] = ratio('night_gmv','night_orders')
rows['night_margin_per_order'] = ratio('night_margin','night_orders')
print(pd.DataFrame(rows).T.round(4).to_string())
print('(margins exclude the fixed night store cost: it is the same whichever group orders)')

print('\n--- 3. Novelty check: night orders per user by week')
n = post[post.is_night].merge(e, on='customer_id')
n['week'] = (n.ts_ist - launch).dt.days//7 + 1
w = n.groupby(['week','experiment_group']).size().unstack()
w[T] /= len(t); w[C] /= len(k); w['lift_pct'] = 100*(w[T]/w[C]-1)
print(w.round(4).to_string())
s = stats.linregress(w.index, w.lift_pct)
print('lift trend per week', round(s.slope,2), 'p =', round(s.pvalue,4))
print('\nfees on night orders:', n.groupby(['experiment_group','delivery_fee']).size().to_dict())
