# savanna_mart_sales
A supermarket chain, Savanna Mart, with three branches (Thika, Nairobi CBD, Mombasa) selling 24 products over three months (October to December 2025), and 400 loyalty customers. 
cat <<'EOF' >> README.md

## ETL Pipeline (`extract` & `transform`)

### Module Structure
- `scripts/extract.py`: Loads raw branch POS files (`pos_thika.csv`, `pos_nairobi.csv`, `pos_mombasa.csv`), `customers_raw.csv`, and `products.csv` into a `RawSalesData` container via `extract_raw_data()`.
- `scripts/transform.py`: Normalizes customer IDs, parses dates and KES prices, removes exact duplicates, records rejected rows with reasons, and computes `sales_amount`.

### Running the Pipeline
```bash
python3 scripts/extract.py
python3 scripts/transform.py
```
### Latest Transform Run Summary
Extracted POS rows:
1. Thika (15,870)
2. Nairobi (25,777).
3. Mombasa (14,751)
4. 412 customers

Exact duplicates removed: 32,099

**Rejected rows:** 162
1. Return / negative quantity: 154
2. Missing quantity: 5
3. Date outside the reporting period: 3

**Clean sales lines:** 24,137
