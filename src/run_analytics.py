
import sqlite3
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "output" / "crm_warehouse.db"
SQL_PATH = ROOT / "sql" / "analytics.sql"

def main():
    connection = sqlite3.connect(DB_PATH)
    sql_text = SQL_PATH.read_text(encoding="utf-8")

    # Remove full-line SQL comments before splitting.
    lines = [
        line for line in sql_text.splitlines()
        if not line.strip().startswith("--")
    ]
    queries = [
        query.strip()
        for query in "\n".join(lines).split(";")
        if query.strip()
    ]

    for number, query in enumerate(queries, start=1):
        print("\n" + "=" * 65)
        print(f"QUERY {number}")
        print("=" * 65)

        result = pd.read_sql_query(query, connection)
        print(result.to_string(index=False))

    connection.close()


if __name__ == "__main__":
    main()
