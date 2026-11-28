"""data_gen.py - creates the synthetic Savanna Mart practice data (fictional supermarket
chain).
All data are invented. Run once: python data_gen.py
Creates 5 raw files in ./data : products.csv, customers_raw.csv, pos_thika.csv,
pos_nairobi.csv, pos_mombasa.csv
"""
import numpy as np, pandas as pd, os
rng = np.random.default_rng(42)
os.makedirs('data', exist_ok=True)


# ---- products (master data) ----

P = [('P001','Bread 400g','Bakery',60),('P002','Fresh Milk 500ml','Dairy',65),('P003', 'Tea Leaves 250g','Beverages',120), ('P004','Sugar 1kg','Grocery',165),('P005','Maize Flour 2kg','Grocery',150),('P006','Cooking Oil 1L','Grocery',320),('P007','Soap Bar','Household',70),('P008','Toothpaste 100ml','Personal Care',180),('P009','Rice 2kg','Grocery',360),
('P010','Eggs Tray','Dairy',450),('P011','Soda 500ml','Beverages',60),('P012','Mineral Water 1L','Beverages',70), ('P013','Tomatoes 1kg','Fresh Produce',100),('P014','Onions 1kg','Fresh Produce',90),('P015','Wheat Flour 2kg','Grocery',190), ('P016','Butter 250g','Dairy',280),('P017','Yoghurt 500ml','Dairy',110),('P018','Biscuits Pack','Bakery',50),
('P019','Detergent 1kg','Household',250),('P020','Tissue Paper 4pk','Household',200),('P021','Shampoo 200ml','Personal Care',300), ('P022','Salt 500g','Grocery',40),('P023','Beans 1kg','Grocery',210),('P024','Juice 1L','Beverages',150)]


prod = pd.DataFrame(P, columns=['product_code','product_name','category','list_price'])

prod.to_csv('data/products.csv', index=False)

# ---- customers (loyalty members) with behaviour groups ----

N = 400
first = ['Wanjiku','Kamau','Achieng','Otieno','Njeri','Mwangi','Atieno','Odhiambo','Wairimu','Kiprop',
'Chebet','Mutua','Naliaka','Barasa','Akinyi','Karanja','Wambui','Kimani','Nyambura','Ouma']

last = ['Mwangi','Ochieng','Kamau','Njoroge','Wekesa','Kariuki','Omondi','Kiplagat','Mutiso','Waweru'
,'Onyango','Githinji','Cheruiyot','Maina','Nduta']

counties = ['Kiambu','Nairobi','Mombasa','Murang\'a','Nakuru','Kisumu']

cid = [f'C{i:04d}' for i in range(1, N+1)]

cust = pd.DataFrame({'customer_id':cid,
    'name':[f'{rng.choice(first)} {rng.choice(last)}' for _ in range(N)],
    'phone':[f'07{rng.integers(10000000,99999999)}' for _ in range(N)],
    'county':rng.choice(counties, N, p=[.35,.25,.15,.1,.1,.05]),
    'signup_date':pd.to_datetime('2024-01-01')+pd.to_timedelta(rng.integers(0,600,N), unit='D'),
    'tier':rng.choice(['Bronze','Silver','Gold'], N, p=[.6,.3,.1])})


group = rng.choice(['champion','regular','occasional','lapsed'], N, p=[.12,.38,.30,.20])

cust['_group'] = group

# dirty the customer file: inconsistent county spelling and 12 duplicated people

bad = {'Kiambu':['Kiambu','KIAMBU','kiambu '],'Nairobi':['Nairobi','Nairobi City','NAIROBI'],'Mombasa':['Mombasa','mombasa'], "Murang'a":["Murang'a",'Muranga',"murang'a"],'Nakuru':['Nakuru','NAKURU'],'Kisumu':['Kisumu','kisumu']}

cust['county_raw'] = [rng.choice(bad[c]) for c in cust['county']]

dups = cust.sample(12, random_state=3).copy()

dups['customer_id'] = [f'C{N+i+1:04d}' for i in range(12)]

dups['name'] = dups['name'].str.upper()

dups['signup_date'] = dups['signup_date'] + pd.Timedelta(days=30)

raw = pd.concat([cust, dups], ignore_index=True)

raw[['customer_id','name','phone','county_raw','signup_date','tier']].rename(columns={'county_raw':'county'}).to_csv('data/customers_raw.csv', index=False)


cust[['customer_id','_group']].to_csv('data/_groups_hidden.csv', index=False) # used only by the generator

# ---- baskets ----

start, days = pd.Timestamp('2025-10-01'), 92

branches = {'Thika':14,'Nairobi CBD':22,'Mombasa':12}

pairs = [('P001','P002',.55),('P003','P004',.60),('P005','P006',.40),('P007','P008',.35),('P015','P016',.30),('P009','P023',.25)]

pw = np.array([.09,.08,.05,.06,.05,.04,.03,.03,.04,.03,.05,.04,.05,.04,.03,.02,.03,.04,.02,.02,.02,
.03,.03,.03]); pw = pw/pw.sum()

codes = prod['product_code'].values

price = dict(zip(prod.product_code, prod.list_price))
gp = {'champion':(1.0,1.6,92),'regular':(0.45,1.0,92),'occasional':(0.12,0.9,92),'lapsed':(0.30,0.9
,45)}

rows = []; tid = 0

members = cust[['customer_id','_group']].values


for b, per_day in branches.items():
  for d in range(days):
    day = start + pd.Timedelta(days=d)
    n = int(rng.poisson(per_day * (1.25 if day.dayofweek >= 4 else 1.0)))
    for _ in range(n):
      tid += 1

      # loyalty member?
      cust_id = ''
      mult = 1.0

      if rng.random() < .55:
        j = rng.integers(0, N); c, g = members[j]
        p_vis, mult, last_day = gp[g]

        if d < last_day and rng.random() < min(1, p_vis*2.2): cust_id = c
        
        k = max(1, int(rng.poisson(2.3*mult)) + 1)
        items = set(rng.choice(codes, size=k, p=pw, replace=False))

        for a, bb, p in pairs:

            if a in items and rng.random() < p: items.add(bb)

            for it in sorted(items):
              q = int(rng.choice([1,1,1,2,2,3]))
              rows.append((tid, b, day, cust_id, it, q, price[it]))


S = pd.DataFrame(rows, columns=['ticket','branch','date','customer_id','product_code','qty','unit_price'])

S['ticket'] = S['ticket'].astype(int)

def dup_some(df, frac=.01):
 return pd.concat([df, df.sample(frac=frac, random_state=7)], ignore_index=True)

# Thika: dd/mm/yyyy, product code, unit price

t = S[S.branch=='Thika'].copy()
t = pd.DataFrame({'Date':t.date.dt.strftime('%d/%m/%Y'),'Receipt':'TK-'+t.ticket.astype(str),'ProdCode':t.product_code, 'Qty':t.qty,'UnitPrice':t.unit_price,'MemberNo':t.customer_id})

t = dup_some(t); t.loc[t.sample(5, random_state=1).index,'Qty'] = np.nan
t.to_csv('data/pos_thika.csv', index=False)

# Nairobi: ISO date, lower-case sku with spaces, price as text with comma and KES, returns, NA customers

n = S[S.branch=='Nairobi CBD'].copy()
n = pd.DataFrame({'txn_date':n.date.dt.strftime('%Y-%m-%d'),'ticket':'NB-'+n.ticket.astype(str),'sku':' '+n.product_code.str.lower()+' ',
 'quantity':n.qty,'price':[f'KES {p:,.2f}' for p in
n.unit_price],'loyalty_id':n.customer_id.replace('', 'NA')})

n = dup_some(n)
ret = n.sample(frac=.006, random_state=4).index; n.loc[ret,'quantity'] = -n.loc[ret,'quantity']

n.loc[n.sample(3, random_state=9).index,'txn_date'] = '2026-12-31' # impossible future dates

n.to_csv('data/pos_nairobi.csv', index=False)

# Mombasa: 05-Oct-2025 dates, product NAME in mixed case, line AMOUNT (not unit price), numeric loyalty without 'C'

m = S[S.branch=='Mombasa'].copy()
names = dict(zip(prod.product_code, prod.product_name))
m = pd.DataFrame({'Sale Date':m.date.dt.strftime('%d-%b-%Y'),'Basket':'MS-'+m.ticket.astype(str),
 'Item':[rng.choice([names[c], names[c].upper(), names[c].lower()]) for c in m.product_code],
 'Units':m.qty,'Amount':(m.qty*m.unit_price).astype(int),
 'Loyalty':[('0' if c=='' else str(int(c[1:]))) for c in m.customer_id]})

m = dup_some(m); m.to_csv('data/pos_mombasa.csv', index=False)

print({k:len(v) for k,v in dict(thika=t, nairobi=n, mombasa=m, customers=raw,
products=prod).items()}, 'baskets:', tid)