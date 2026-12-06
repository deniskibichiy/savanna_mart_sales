from load import get_db_engine
import pandas as pd
from sqlalchemy import text


def run_olap_queries(engine) -> None:
  q = lambda sql: pd.read_sql(text(sql), engine)

  print('\n--- Roll-up: sales by month ---')
  print(
      q("""
        SELECT
            d.month_name AS month,
            ROUND(SUM(f.sales_amount)) AS sales_kes
        FROM fact_sales f
        JOIN dim_date d ON f.date_key = d.date_key
        GROUP BY d.month_no, d.month_name
        ORDER BY d.month_no
        """).to_string(index=False)
  )

  print('\n--- Cross-tab: category by month (KES) ---')
  x = q("""
        SELECT
            p.category,
            d.month_name AS month,
            SUM(f.sales_amount) AS s
        FROM fact_sales f
        JOIN dim_product p ON f.product_key = p.product_key
        JOIN dim_date d ON f.date_key = d.date_key
        GROUP BY 1, 2
        """)
  pivot = (
      x.pivot(index='category', columns='month', values='s')[
          ['October', 'November', 'December']
      ]
      .fillna(0)
      .round(0)
      .astype(int)
  )
  print(pivot)

  print('\n--- Drill-down: Beverages in December, by product ---')
  print(
      q("""
        SELECT
            p.product_name,
            SUM(f.qty) AS units,
            ROUND(SUM(f.sales_amount)) AS sales_kes
        FROM fact_sales f
        JOIN dim_product p ON f.product_key = p.product_key
        JOIN dim_date d ON f.date_key = d.date_key
        WHERE p.category = 'Beverages' AND d.month_name = 'December'
        GROUP BY p.product_name
        ORDER BY sales_kes DESC
        """).to_string(index=False)
  )

  print('\n--- Slice: Thika branch only, by category ---')
  print(
      q("""
        SELECT
            p.category,
            ROUND(SUM(f.sales_amount)) AS sales_kes
        FROM fact_sales f
        JOIN dim_product p ON f.product_key = p.product_key
        JOIN dim_branch b ON f.branch_key = b.branch_key
        WHERE b.branch_name = 'Thika'
        GROUP BY p.category
        ORDER BY sales_kes DESC
        """).to_string(index=False)
  )

  print(
      '\n--- Dice: Dairy and Bakery, Nairobi CBD and Mombasa, November and'
      ' December ---'
  )
  print(
      q("""
        SELECT
            b.branch_name AS branch,
            p.category,
            d.month_name AS month,
            ROUND(SUM(f.sales_amount)) AS sales_kes
        FROM fact_sales f
        JOIN dim_product p ON f.product_key = p.product_key
        JOIN dim_branch b ON f.branch_key = b.branch_key
        JOIN dim_date d ON f.date_key = d.date_key
        WHERE p.category IN ('Dairy', 'Bakery')
          AND b.branch_name IN ('Nairobi CBD', 'Mombasa')
          AND d.month_name IN ('November', 'December')
        GROUP BY 1, 2, 3
        ORDER BY 1, 2, 3
        """).to_string(index=False)
  )

  print('\n--- Loyalty members versus walk-in customers ---')
  print(
      q("""
        SELECT
            CASE
                WHEN customer_key = 0 THEN 'Walk-in / unknown'
                ELSE 'Loyalty member'
            END AS segment,
            COUNT(DISTINCT ticket) AS baskets,
            ROUND(SUM(sales_amount)) AS sales_kes,
            ROUND(SUM(sales_amount) / NULLIF(COUNT(DISTINCT ticket), 0)) AS avg_basket_kes
        FROM fact_sales
        GROUP BY 1
        """).to_string(index=False)
  )


def apply_scd2_customer_tier(
    engine,
    customer_id: str,
    new_tier: str,
    effective_date: str,
) -> None:
  prior_valid_to = (
      pd.to_datetime(effective_date) - pd.Timedelta(days=1)
  ).strftime('%Y-%m-%d')

  with engine.begin() as conn:
    conn.execute(
        text("""
            UPDATE dim_customer
            SET valid_to = :prior_valid_to,
                is_current = 0
            WHERE customer_id = :customer_id
              AND is_current = 1
            """),
        {'prior_valid_to': prior_valid_to, 'customer_id': customer_id},
    )

    conn.execute(
        text("""
            INSERT INTO dim_customer (
                customer_key,
                customer_id,
                name,
                county,
                tier,
                signup_date,
                valid_from,
                valid_to,
                is_current
            )
            SELECT
                COALESCE((SELECT MAX(customer_key) + 1 FROM dim_customer), 1),
                customer_id,
                name,
                county,
                :new_tier,
                signup_date,
                :effective_date,
                '9999-12-31',
                1
            FROM dim_customer
            WHERE customer_id = :customer_id
              AND valid_to = :prior_valid_to
              AND is_current = 0
            LIMIT 1
            """),
        {
            'new_tier': new_tier,
            'effective_date': effective_date,
            'customer_id': customer_id,
            'prior_valid_to': prior_valid_to,
        },
    )

  print(f'\n--- SCD Type 2: {customer_id} -> {new_tier} from {effective_date} ---')
  history = pd.read_sql(
      text("""
        SELECT customer_key, customer_id, name, tier, valid_from, valid_to, is_current
        FROM dim_customer
        WHERE customer_id = :customer_id
        ORDER BY customer_key
        """),
      engine,
      params={'customer_id': customer_id},
  )
  print(history.to_string(index=False))


if __name__ == '__main__':
  db_engine = get_db_engine()
  run_olap_queries(db_engine)
  apply_scd2_customer_tier(
      db_engine,
      customer_id='C0001',
      new_tier='Gold',
      effective_date='2025-12-01',
  )