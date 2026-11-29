
from sqlalchemy import inspect
from app.database import engine, Base
import app.models

inspector = inspect(engine)

print("\n===== ACEDA SCHEMA CHECK =====\n")

for table_name, model_table in Base.metadata.tables.items():

    print(f"\nTable: {table_name}")

    if not inspector.has_table(table_name):
        print("  ❌ Table missing in Neon")
        continue

    db_columns = {
        column["name"]
        for column in inspector.get_columns(table_name)
    }

    model_columns = {
        column.name
        for column in model_table.columns
    }

    missing_columns = model_columns - db_columns
    extra_columns = db_columns - model_columns

    if not missing_columns and not extra_columns:
        print("  ✅ Structure matches perfectly")
    else:
        if missing_columns:
            print("  ❌ Missing columns in Neon:", missing_columns)

        if extra_columns:
            print("  ⚠️ Extra columns in Neon:", extra_columns)

print("\n===== CHECK FINISHED =====")
