from sqlalchemy import inspect, text
from app import app, db, seed_demo_data

with app.app_context():
    print("Initializing FreshMart database...")
    with db.engine.connect() as connection:
        # PostgreSQL serializes initialization across the two backend replicas.
        if db.engine.dialect.name == "postgresql":
            connection.execute(text("SELECT pg_advisory_lock(123456789)"))
        try:
            db.create_all()
            # Additive migration for databases created by the earlier single-branch release.
            # Existing sales and stock records are retained.
            inspector = inspect(db.engine)
            additions = {
                "product": {"cost_price": "NUMERIC(10, 2) NOT NULL DEFAULT 0"},
                "customer": {"loyalty_points": "INTEGER NOT NULL DEFAULT 0"},
                "sale": {
                    "branch_id": "INTEGER",
                    "customer_id": "INTEGER",
                    "loyalty_points_earned": "INTEGER NOT NULL DEFAULT 0",
                },
            }
            for table_name, columns in additions.items():
                existing = {column["name"] for column in inspector.get_columns(table_name)}
                for column_name, definition in columns.items():
                    if column_name not in existing:
                        with db.engine.begin() as migration_connection:
                            migration_connection.execute(text(
                                f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
                            ))
            seed_demo_data()
            print("FreshMart database initialization completed!")
        finally:
            if db.engine.dialect.name == "postgresql":
                connection.execute(text("SELECT pg_advisory_unlock(123456789)"))
