import os
import time
from sqlalchemy import create_engine, text

url = os.environ.get("DATABASE_URL")
if not url:
    raise RuntimeError("DATABASE_URL is not configured")
url = url.replace("postgresql+psycopg2://", "postgresql://")
engine = create_engine(url)
for attempt in range(1, 31):
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        print("PostgreSQL is ready!")
        break
    except Exception as exc:
        print(f"Waiting for PostgreSQL ({attempt}/30): {exc}")
        time.sleep(5)
else:
    raise RuntimeError("PostgreSQL did not become ready in 150 seconds")
