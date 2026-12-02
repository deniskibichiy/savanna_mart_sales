import os
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_URL = 'postgresql+psycopg2://postgres:postgres@localhost:5432/savanna_dw'


def get_db_engine():
  db_url = os.getenv('DATABASE_URL', DEFAULT_DB_URL)
  return create_engine(db_url)


def build_star_schema(
    sales: pd.DataFrame,
    cust: pd.DataFrame,
    prod: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
  dates = pd.DataFrame({'date': pd.date_range('2025-10-01', '2025-12-31')})
  dim_date = pd.DataFrame({
      'date_key': dates['date'].dt.strftime('%Y%m%d').astype(int),
      'full_date': dates['date'].dt.strftime('%Y-%m-%d'),
      'day_name': dates['date'].dt.day_name(),
      'month_no': dates['date'].dt.month,
      'month_name': dates['date'].dt.strftime('%B'),
      'quarter': 'Q' + dates['date'].dt.quarter.astype(str),
      'year': dates['date'].dt.year,
      'is_weekend': dates['date'].dt.dayofweek.ge(5).astype(int),
  })

  dim_product = prod.reset_index(drop=True).copy()
  dim_product.insert(0, 'product_key', range(1, len(dim_product) + 1))
  dim_product['product_code_norm'] = (
      dim_product['product_code'].astype(str).str.strip().str.upper()
  )

  dim_branch = pd.DataFrame({
      'branch_key': [1, 2, 3],
      'branch_name': ['Thika', 'Nairobi CBD', 'Mombasa'],
      'county': ['Kiambu', 'Nairobi', 'Mombasa'],
  })

  cust_clean = cust.copy()
  if 'customer_id' in cust_clean.columns:
    cust_clean = cust_clean[cust_clean['customer_id'].astype(str).str.strip() != '']

  dim_customer = cust_clean[
      ['customer_id', 'name', 'county', 'tier', 'signup_date']
  ].reset_index(drop=True)
  dim_customer.insert(0, 'customer_key', range(1, len(dim_customer) + 1))
  dim_customer['signup_date'] = pd.to_datetime(
      dim_customer['signup_date'], errors='coerce'
  ).dt.strftime('%Y-%m-%d')
  dim_customer['valid_from'] = '2025-10-01'
  dim_customer['valid_to'] = '9999-12-31'
  dim_customer['is_current'] = 1

  unknown = pd.DataFrame([{
      'customer_key': 0,
      'customer_id': 'WALK-IN',
      'name': 'Walk-in / unknown',
      'county': 'Unknown',
      'tier': 'None',
      'signup_date': None,
      'valid_from': '2025-10-01',
      'valid_to': '9999-12-31',
      'is_current': 1,
  }])
  dim_customer = pd.concat([unknown, dim_customer], ignore_index=True)

  sales_mapped = sales.copy()
  sales_mapped['date_key'] = (
      pd.to_datetime(sales_mapped['date']).dt.strftime('%Y%m%d').astype(int)
  )
  sales_mapped['product_code_norm'] = (
      sales_mapped['product_code'].astype(str).str.strip().str.upper()
  )

  fact = (
      sales_mapped.merge(
          dim_product[['product_key', 'product_code_norm']],
          on='product_code_norm',
          how='left',
      )
      .merge(
          dim_branch[['branch_key', 'branch_name']],
          left_on='branch',
          right_on='branch_name',
          how='left',
      )
      .merge(
          dim_customer[['customer_key', 'customer_id']],
          on='customer_id',
          how='left',
      )
  )

  fact['customer_key'] = fact['customer_key'].fillna(0).astype(int)
  fact = fact[[
      'date_key',
      'product_key',
      'branch_key',
      'customer_key',
      'ticket',
      'qty',
      'unit_price',
      'sales_amount',
  ]]

  dim_product_out = dim_product.drop(columns=['product_code_norm'])

  return {
      'dim_date': dim_date,
      'dim_product': dim_product_out,
      'dim_branch': dim_branch,
      'dim_customer': dim_customer,
      'fact_sales': fact,
  }


def load_to_postgres(tables: dict[str, pd.DataFrame], engine=None) -> None:
  engine = engine or get_db_engine()
  load_order = [
      'dim_date',
      'dim_product',
      'dim_branch',
      'dim_customer',
      'fact_sales',
  ]

  with engine.begin() as conn:
    for table_name in load_order:
      df = tables[table_name]
      conn.execute(text(f'DROP TABLE IF EXISTS {table_name} CASCADE;'))
      df.to_sql(
          table_name,
          conn,
          index=False,
          method='multi',
          chunksize=1000,
      )


if __name__ == '__main__':
  from extract import extract_raw_data
  from transform import transform_customers, transform_sales

  raw = extract_raw_data()
  clean_sales, rejects, _ = transform_sales(raw)
  clean_customers = transform_customers(raw.customers)

  tables = build_star_schema(
      sales=clean_sales,
      cust=clean_customers,
      prod=raw.products,
  )
  load_to_postgres(tables)

  rejects_path = BASE_DIR / 'rejected_rows.csv'
  rejects.to_csv(rejects_path, index=False)

  fact = tables['fact_sales']
  print(
      'Loaded fact_sales:',
      len(fact),
      'rows; total sales KES',
      f"{fact['sales_amount'].sum():,.0f}",
  )