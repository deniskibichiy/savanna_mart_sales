import pandas as pd

# 1. EXTRACT: read the raw files exactly as the source systems produced them

thika = pd.read_csv('data/pos_thika.csv')
nairobi = pd.read_csv('data/pos_nairobi.csv')
mombasa = pd.read_csv('data/pos_mombasa.csv')
cust_raw = pd.read_csv('data/customers_raw.csv')
prod = pd.read_csv('data/products.csv')

print('Rows extracted:', {'Thika': len(thika), 'Nairobi': len(nairobi), 'Mombasa': len(mombasa), 'Customers': len(cust_raw)})