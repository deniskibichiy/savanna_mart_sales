from dataclasses import dataclass
from pathlib import Path
import pandas as pd

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / 'data'


@dataclass
class RawSalesData:
  thika: pd.DataFrame
  nairobi: pd.DataFrame
  mombasa: pd.DataFrame
  customers: pd.DataFrame
  products: pd.DataFrame


def extract_raw_data(
    data_dir: Path | str = DEFAULT_DATA_DIR, log_counts: bool = True
) -> RawSalesData:
  """Read raw source CSV files as produced by branch POS and master systems."""
  base = Path(data_dir)

  raw = RawSalesData(
      thika=pd.read_csv(base / 'pos_thika.csv'),
      nairobi=pd.read_csv(base / 'pos_nairobi.csv'),
      mombasa=pd.read_csv(base / 'pos_mombasa.csv'),
      customers=pd.read_csv(base / 'customers_raw.csv'),
      products=pd.read_csv(base / 'products.csv'),
  )

  if log_counts:
    print(
        'Rows extracted:',
        {
            'Thika': len(raw.thika),
            'Nairobi': len(raw.nairobi),
            'Mombasa': len(raw.mombasa),
            'Customers': len(raw.customers),
        },
    )

  return raw


if __name__ == '__main__':
  extract_raw_data()