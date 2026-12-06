
# Savanna Mart Sales ETL & Warehouse
![Savanna Mart Sales BI Dashboard](assets/home.png)
ETL pipeline that extracts branch point-of-sale (POS) data and master tables for **Savanna Mart** (Thika, Nairobi CBD, and Mombasa), cleans and validates sales and customer records, and loads a star schema into PostgreSQL (`savanna_dw`).

## Project Structure

```text
savanna_mart_sales/
├── data/
│   ├── pos_thika.csv
│   ├── pos_nairobi.csv
│   ├── pos_mombasa.csv
│   ├── customers_raw.csv
│   └── products.csv
├── app.py
├── scripts/
│   ├── extract.py
│   ├── transform.py
│   └── load.py
├── .gitignore
└── README.md
```
## Pipeline Stages

1. **Extract (`scripts/extract.py`)**
   - Reads raw POS exports (`pos_thika.csv`, `pos_nairobi.csv`, `pos_mombasa.csv`), `customers_raw.csv`, and `products.csv` into a `RawSalesData` dataclass via `extract_raw_data()`.
   - Logs row counts per source when run standalone or imported.

2. **Transform (`scripts/transform.py`)**
   - **Sales (`transform_sales`):** Standardizes branch names, dates, product codes (including mapping Mombasa item names to product codes), quantities, and KES prices; removes exact duplicate lines; filters out invalid or out-of-range rows into a rejects DataFrame with rejection reasons; and calculates `sales_amount` (`qty * unit_price`).
   - **Customers (`transform_customers`):** Normalizes county names, names, customer IDs, phone numbers, and signup dates, then deduplicates records sharing a phone number while keeping records without phone numbers.

3. **Load (`scripts/load.py`)**
   - Builds dimension tables (`dim_date`, `dim_product`, `dim_branch`, `dim_customer` with surrogate keys and `customer_key = 0` for `WALK-IN` / unknown customers) and `fact_sales`.
   - Loads tables into PostgreSQL via SQLAlchemy (`load_to_postgres`) and writes rejected rows to `rejected_rows.csv`.

## Local Setup & Execution

### 1. Environment & Dependencies

From the project root with your virtual environment active:

```bash
pip install pandas numpy sqlalchemy psycopg2-binary
```

### 2. PostgreSQL Database & Connection

Ensure PostgreSQL is running and create the target database:

```bash
sudo service postgresql start
sudo -u postgres psql -c "CREATE DATABASE savanna_dw;"
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'your_password';"
```

Set `DATABASE_URL` in your shell before running the loader:

```bash
export DATABASE_URL="postgresql+psycopg2://postgres:your_password@localhost:5432/savanna_dw"
```

### 3. Run the Pipeline

```bash
# Test extraction standalone
python3 scripts/extract.py

# Run sales and customer transformations
python3 scripts/transform.py

# Build star schema, load PostgreSQL, and export rejected_rows.csv
python3 scripts/load.py
```

### 4. Verify in `psql`

```bash
psql "${DATABASE_URL/+psycopg2/}" -c "\dt"
psql "${DATABASE_URL/+psycopg2/}" -c "SELECT count(*), sum(sales_amount) FROM fact_sales;"
```
## Warehouse Analytics (OLAP) & SCD Type 2 (`scripts/analyse.py`)

### OLAP Operations on the Star Schema
- **Roll-up (Sales by Month):** Aggregates `fact_sales.sales_amount` across `dim_date` (`October`: KES 1,473,355; `November`: KES 1,462,815; `December`: KES 1,458,860), showing steady monthly revenue around KES 1.46M–1.47M.
- **Cross-tab / Pivot (Category by Month):** Pivots revenue across product categories and Q4 months (`Dairy` peaks in November at KES 346,065 and dips in December to KES 276,770).
- **Drill-down (Beverages in December by Product):** Breaks down a category and month into individual products (`Tea Leaves 250g` leads with KES 53,400 across 445 units).
- **Slice (Thika Branch by Category):** Filters to a single dimension member (`branch_name = 'Thika'`) and groups by category (`Grocery` leads at KES 533,270).
- **Dice (Multi-Dimensional Filter):** Filters across multiple dimensions simultaneously (`Dairy` and `Bakery` in `Nairobi CBD` and `Mombasa` across `November` and `December`).
- **Loyalty vs. Walk-in Baskets:** Compares `customer_key = 0` (`Walk-in / unknown`: 3,125 baskets, KES 909 avg basket) against loyalty members (1,652 baskets, KES 942 avg basket).

### Slowly Changing Dimension (Type 2)
When a customer's attribute changes over time (for example, `C0001` upgrading from `Silver` to `Gold` on `2025-12-01`):
1. The active row (`is_current = 1`) is closed by setting `valid_to = '2025-11-30'` and `is_current = 0`.
2. A new row is inserted with a new surrogate `customer_key`, `tier = 'Gold'`, `valid_from = '2025-12-01'`, `valid_to = '9999-12-31'`, and `is_current = 1`.
3. Historical sales remain linked to the earlier `customer_key` while new sales reference the updated key.

### Running Analysis
```bash
export DATABASE_URL="postgresql+psycopg2://postgres:your_password@localhost:5432/savanna_dw"
python3 scripts/analyse.py
```

## Interactive BI Dashboard (`app.py`)
![Savanna Mart Sales BI Dashboard](assets/dashboard_preview.png)
A Streamlit application sits on top of the PostgreSQL (`savanna_dw`) star schema to provide interactive analytics:

- **Filters & Cache Control:** Filter metrics dynamically by branch (`Thika`, `Nairobi CBD`, `Mombasa`), month (`October`–`December`), and customer segment (`Loyalty member` vs. `Walk-in / unknown`), with a manual cache refresh button.
- **Executive KPI Strip:** Displays Total Sales (`KES`), Total Baskets, Average Basket (`KES`), and Units Sold for the active slice.
- **OLAP Views:**
  - **Roll-up:** Monthly revenue bar chart and summary table.
  - **Cross-tab:** Category-by-month revenue pivot table (`KES`).
  - **Drill-down:** Product-level units and revenue breakdown within a selected category.
  - **Slice & Dice:** Branch-by-category revenue comparison.
- **Customer & SCD Type 2 Views:** Compares loyalty vs. walk-in basket performance and displays historical version rows (`valid_from`, `valid_to`, `is_current`) for customers with tier upgrades.

### Launching the Dashboard

Ensure `DATABASE_URL` is exported in your active shell and `scripts/load.py` has populated `savanna_dw`:

```bash
export DATABASE_URL="postgresql+psycopg2://postgres:your_password@localhost:5432/savanna_dw"
streamlit run app.py
```
