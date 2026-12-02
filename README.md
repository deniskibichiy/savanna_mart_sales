
# Savanna Mart Sales ETL & Warehouse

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
