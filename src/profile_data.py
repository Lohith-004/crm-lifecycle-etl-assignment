
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def profile_csv(file_path: Path) -> None:
    print(f"\n{'=' * 55}")
    print(f"FILE: {file_path.name}")
    print("=" * 55)

    df = pd.read_csv(file_path, dtype=str)

    print(f"Rows: {len(df)}")
    print(f"Columns: {len(df.columns)}")
    print("\nColumn names:")
    print(df.columns.tolist())

    print("\nMissing values:")
    print(df.isna().sum().to_string())

    print(f"\nExact duplicate rows: {df.duplicated().sum()}")

    print("\nSample records:")
    print(df.head(5).to_string(index=False))


def main():
    csv_files = sorted(DATA_DIR.glob("*.csv"))

    if not csv_files:
        print(f"No CSV files found in: {DATA_DIR}")
        return

    for file_path in csv_files:
        profile_csv(file_path)


if __name__ == "__main__":
    main()
