from extract import extract_raw_data
import numpy as np
import pandas as pd


def normalize_member_id(val) -> str:
  if pd.isna(val):
    return ''
  s = str(val).strip()
  if s == '' or s.lower() in {'nan', 'na', 'none', 'null', '0', '0.0'}:
    return ''
  if s.upper().startswith('C'):
    return s.upper()
  num = pd.to_numeric(s, errors='coerce')
  if pd.notna(num) and float(num).is_integer() and int(num) > 0:
    return f'C{int(num):04d}'
  return s


def parse_kes_price(series: pd.Series) -> pd.Series:
  if pd.api.types.is_numeric_dtype(series):
    return series.astype(float)
  cleaned = (
      series.astype(str)
      .str.replace(r'(?i)\b(kes|ksh|\/=)\b', '', regex=True)
      .str.replace(',', '', regex=False)
      .str.strip()
  )
  return pd.to_numeric(cleaned, errors='coerce')


def transform_sales(raw) -> tuple[pd.DataFrame, pd.DataFrame, int]:
  thika = raw.thika
  nairobi = raw.nairobi
  mombasa = raw.mombasa
  prod = raw.products

  prod_clean = prod.dropna(subset=['product_code']).copy()
  prod_clean['product_code'] = (
      prod_clean['product_code'].astype(str).str.strip().str.upper()
  )
  valid_codes = set(prod_clean['product_code'])

  name2code = {
      str(name).strip().lower(): code
      for code, name in zip(
          prod_clean['product_code'], prod_clean['product_name']
      )
      if pd.notna(name) and str(name).strip() != ''
  }

  a = pd.DataFrame({
      'branch': 'Thika',
      'ticket': thika['Receipt'].astype(str).str.strip(),
      'date': pd.to_datetime(
          thika['Date'], format='%d/%m/%Y', errors='coerce'
      ),
      'product_code': thika['ProdCode'].astype(str).str.strip().str.upper(),
      'qty': pd.to_numeric(thika['Qty'], errors='coerce'),
      'unit_price': pd.to_numeric(thika['UnitPrice'], errors='coerce'),
      'customer_id': thika['MemberNo'].map(normalize_member_id),
  })

  b = pd.DataFrame({
      'branch': 'Nairobi CBD',
      'ticket': nairobi['ticket'].astype(str).str.strip(),
      'date': pd.to_datetime(
          nairobi['txn_date'], format='%Y-%m-%d', errors='coerce'
      ),
      'product_code': nairobi['sku'].astype(str).str.strip().str.upper(),
      'qty': pd.to_numeric(nairobi['quantity'], errors='coerce'),
      'unit_price': parse_kes_price(nairobi['price']),
      'customer_id': nairobi['loyalty_id'].map(normalize_member_id),
  })

  mombasa_qty = pd.to_numeric(mombasa['Units'], errors='coerce')
  mombasa_amt = pd.to_numeric(mombasa['Amount'], errors='coerce')
  mombasa_unit_price = np.where(
      (mombasa_qty.notna()) & (mombasa_qty != 0),
      mombasa_amt / mombasa_qty,
      np.nan,
  )

  c = pd.DataFrame({
      'branch': 'Mombasa',
      'ticket': mombasa['Basket'].astype(str).str.strip(),
      'date': pd.to_datetime(
          mombasa['Sale Date'], format='%d-%b-%Y', errors='coerce'
      ),
      'product_code': (
          mombasa['Item'].astype(str).str.strip().str.lower().map(name2code)
      ),
      'qty': mombasa_qty,
      'unit_price': mombasa_unit_price,
      'customer_id': mombasa['Loyalty'].map(normalize_member_id),
  })

  sales = pd.concat([a, b, c], ignore_index=True)

  before = len(sales)
  sales = sales.drop_duplicates().reset_index(drop=True)
  dups = before - len(sales)

  rej_frames = []

  def apply_rule(
      df: pd.DataFrame, mask: pd.Series, reason: str
  ) -> pd.DataFrame:
    mask = mask.fillna(False).reindex(df.index, fill_value=False)
    if mask.any():
      bad = df.loc[mask].copy()
      bad['reason'] = reason
      rej_frames.append(bad)
    return df.loc[~mask].copy()

  sales = apply_rule(sales, sales['qty'].isna(), 'missing quantity')
  sales = apply_rule(sales, sales['qty'] <= 0, 'return / negative quantity')
  sales = apply_rule(
      sales,
      sales['qty'].notna() & ~np.isclose(sales['qty'], np.round(sales['qty'])),
      'non-integer quantity',
  )
  sales = apply_rule(sales, sales['date'].isna(), 'invalid or missing date')
  sales = apply_rule(
      sales, sales['date'] > '2025-12-31', 'date outside the reporting period'
  )
  sales = apply_rule(
      sales, ~sales['product_code'].isin(valid_codes), 'unknown product'
  )
  sales = apply_rule(
      sales,
      sales['unit_price'].isna()
      | ~np.isfinite(sales['unit_price'])
      | (sales['unit_price'] < 0),
      'invalid unit price',
  )

  rejects = (
      pd.concat(rej_frames, ignore_index=True)
      if rej_frames
      else pd.DataFrame(columns=list(sales.columns) + ['reason'])
  )

  sales['qty'] = np.round(sales['qty']).astype(int)
  sales['unit_price'] = sales['unit_price'].astype(float)
  sales['sales_amount'] = (sales['qty'] * sales['unit_price']).round(2)

  return sales, rejects, dups


if __name__ == '__main__':
  raw_data = extract_raw_data()
  clean_sales, rejected_sales, dup_count = transform_sales(raw_data)
  print(f'Exact duplicates removed: {dup_count}')
  print('Rejected rows by reason:')
  if len(rejected_sales):
    print(rejected_sales['reason'].value_counts().to_string())
  else:
    print('None')
  print('Clean sales lines:', len(clean_sales))