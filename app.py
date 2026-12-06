from pathlib import Path
import sys
from scripts.load import get_db_engine
import pandas as pd
import streamlit as st
from sqlalchemy import text

ROOT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = ROOT_DIR / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
  sys.path.insert(0, str(SCRIPTS_DIR))

st.set_page_config(
    page_title='Savanna Mart Sales BI',
    page_icon='📊',
    layout='wide',
)


@st.cache_data(ttl=60)
def load_sales_view(
    branches: tuple[str, ...],
    months: tuple[str, ...],
    segment: str,
) -> pd.DataFrame:
  engine = get_db_engine()
  clauses = ['1=1']
  params: dict[str, object] = {}

  if branches:
    clauses.append('b.branch_name = ANY(:branches)')
    params['branches'] = list(branches)
  if months:
    clauses.append('d.month_name = ANY(:months)')
    params['months'] = list(months)
  if segment == 'Loyalty member':
    clauses.append('f.customer_key != 0')
  elif segment == 'Walk-in / unknown':
    clauses.append('f.customer_key = 0')

  where_sql = ' AND '.join(clauses)
  sql = f"""
        SELECT
            f.ticket,
            f.date_key,
            d.full_date,
            d.month_no,
            d.month_name,
            d.quarter,
            d.day_name,
            d.is_weekend,
            b.branch_name,
            b.county AS branch_county,
            p.product_code,
            p.product_name,
            p.category,
            f.customer_key,
            c.customer_id,
            COALESCE(c.name, 'Walk-in / unknown') AS customer_name,
            COALESCE(c.tier, 'None') AS customer_tier,
            f.qty,
            f.unit_price,
            f.sales_amount
        FROM fact_sales f
        JOIN dim_date d ON f.date_key = d.date_key
        JOIN dim_branch b ON f.branch_key = b.branch_key
        JOIN dim_product p ON f.product_key = p.product_key
        LEFT JOIN dim_customer c ON f.customer_key = c.customer_key
        WHERE {where_sql}
    """
  with engine.connect() as conn:
    return pd.read_sql(text(sql), conn, params=params)


@st.cache_data(ttl=60)
def load_filter_options() -> tuple[list[str], list[str]]:
  engine = get_db_engine()
  with engine.connect() as conn:
    branches = (
        pd.read_sql(
            text(
                'SELECT branch_name FROM dim_branch ORDER BY branch_key'
            ),
            conn,
        )['branch_name']
        .dropna()
        .tolist()
    )
    months = (
        pd.read_sql(
            text(
                'SELECT DISTINCT month_no, month_name FROM dim_date ORDER BY'
                ' month_no'
            ),
            conn,
        )['month_name']
        .dropna()
        .tolist()
    )
  return branches, months


@st.cache_data(ttl=60)
def load_customer_history() -> pd.DataFrame:
  engine = get_db_engine()
  with engine.connect() as conn:
    return pd.read_sql(
        text("""
            SELECT customer_key, customer_id, name, county, tier,
                   valid_from, valid_to, is_current
            FROM dim_customer
            ORDER BY customer_id, customer_key
            """),
        conn,
    )


st.title('Savanna Mart Sales — BI Dashboard')
st.caption(
    'Interactive OLAP exploration over PostgreSQL (`savanna_dw`) star schema'
)
all_branches: list[str] = ['Thika', 'Nairobi CBD', 'Mombasa']
all_months: list[str] = ['October', 'November', 'December']
try:
  all_branches, all_months = load_filter_options()
except Exception as exc:
  st.error(f'Could not connect to PostgreSQL (`savanna_dw`): {exc}')
  st.info(
      'Ensure PostgreSQL is running, `DATABASE_URL` is set, and `python3'
      ' scripts/load.py` has been executed.'
  )
  st.stop()

# Sidebar filters
st.sidebar.header('Filters')
selected_branches = st.sidebar.multiselect(
    'Branch',
    options=all_branches,
    default=all_branches,
)
selected_months = st.sidebar.multiselect(
    'Month',
    options=all_months,
    default=all_months,
)
selected_segment = st.sidebar.selectbox(
    'Customer Segment',
    options=['All', 'Loyalty member', 'Walk-in / unknown'],
    index=0,
)

if st.sidebar.button('Refresh data'):
  st.cache_data.clear()
  st.rerun()

df = load_sales_view(
    tuple(selected_branches),
    tuple(selected_months),
    selected_segment,
)

if df.empty:
  st.warning('No sales rows match the current filter selection.')
  st.stop()

# Top KPI strip
total_sales = float(df['sales_amount'].sum())
total_units = int(df['qty'].sum())
total_baskets = int(df['ticket'].nunique())
avg_basket = total_sales / total_baskets if total_baskets else 0.0

k1, k2, k3, k4 = st.columns(4)
k1.metric('Total Sales (KES)', f'{total_sales:,.0f}')
k2.metric('Total Baskets', f'{total_baskets:,}')
k3.metric('Avg Basket (KES)', f'{avg_basket:,.0f}')
k4.metric('Units Sold', f'{total_units:,}')

st.divider()

# Row 1: Monthly Roll-up & Category Cross-tab
col_left, col_right = st.columns(2)

with col_left:
  st.subheader('Roll-up: Sales by Month')
  monthly = (
      df.groupby(['month_no', 'month_name'], as_index=False)['sales_amount']
      .sum()
      .sort_values('month_no')
  )
  st.bar_chart(monthly.set_index('month_name')['sales_amount'])
  st.dataframe(
      monthly[['month_name', 'sales_amount']].assign(
          sales_kes=lambda x: x['sales_amount'].round(0).astype(int)
      )[['month_name', 'sales_kes']],
      use_container_width=True,
      hide_index=True,
  )

with col_right:
  st.subheader('Cross-tab: Category by Month (KES)')
  crosstab = (
      df.pivot_table(
          index='category',
          columns='month_name',
          values='sales_amount',
          aggfunc='sum',
          fill_value=0,
      )
      .round(0)
      .astype(int)
  )
  ordered_cols = [m for m in all_months if m in crosstab.columns]
  crosstab = crosstab[ordered_cols]
  st.dataframe(crosstab, use_container_width=True)

st.divider()

# Row 2: Drill-down & Slice/Dice exploration
col_drill, col_slice = st.columns(2)

with col_drill:
  st.subheader('Drill-down: Category to Product')
  categories = sorted(df['category'].dropna().unique().tolist())
  chosen_category = st.selectbox('Select Category', options=categories)
  drill_df = (
      df[df['category'] == chosen_category]
      .groupby(['product_code', 'product_name'], as_index=False)
      .agg(units=('qty', 'sum'), sales_kes=('sales_amount', 'sum'))
      .sort_values('sales_kes', ascending=False)
  )
  drill_df['sales_kes'] = drill_df['sales_kes'].round(0).astype(int)
  st.dataframe(drill_df, use_container_width=True, hide_index=True)

with col_slice:
  st.subheader('Slice & Dice: Branch and Category')
  branch_cat = (
      df.groupby(['branch_name', 'category'], as_index=False)['sales_amount']
      .sum()
      .sort_values('sales_amount', ascending=False)
  )
  branch_cat['sales_kes'] = branch_cat['sales_amount'].round(0).astype(int)
  st.dataframe(
      branch_cat[['branch_name', 'category', 'sales_kes']],
      use_container_width=True,
      hide_index=True,
  )

st.divider()

# Row 3: Loyalty vs Walk-in & SCD Type 2 Customer Versions
col_seg, col_scd = st.columns(2)

with col_seg:
  st.subheader('Loyalty Members vs. Walk-in')
  seg_df = (
      df.assign(
          segment=lambda x: x['customer_key'].map(
              lambda k: 'Walk-in / unknown' if k == 0 else 'Loyalty member'
          )
      )
      .groupby('segment', as_index=False)
      .agg(
          baskets=('ticket', 'nunique'),
          sales_kes=('sales_amount', 'sum'),
      )
  )
  seg_df['avg_basket_kes'] = (
      (seg_df['sales_kes'] / seg_df['baskets']).round(0).astype(int)
  )
  seg_df['sales_kes'] = seg_df['sales_kes'].round(0).astype(int)
  st.dataframe(seg_df, use_container_width=True, hide_index=True)

with col_scd:
  st.subheader('SCD Type 2 Customer History (Sample)')
  cust_hist = load_customer_history()
  multi_version_ids = (
      cust_hist.groupby('customer_id')['customer_key']
      .nunique()
      .pipe(lambda s: s[s > 1].index.tolist())
  )
  if multi_version_ids:
    st.caption(
        f'Customers with multiple versions: {", ".join(multi_version_ids[:5])}'
    )
    st.dataframe(
        cust_hist[cust_hist['customer_id'].isin(multi_version_ids[:5])],
        use_container_width=True,
        hide_index=True,
    )
  else:
    st.info(
        'No multi-version SCD Type 2 rows yet. Run `scripts/analyse.py` to'
        ' apply the C0001 tier upgrade.'
    )