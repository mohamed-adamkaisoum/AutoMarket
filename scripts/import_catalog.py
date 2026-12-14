import os

import psycopg

from auto_market_ai.catalog import snapshot

data = snapshot()
with psycopg.connect(os.environ["DATABASE_URL"]) as db:
    db.execute("CREATE TABLE IF NOT EXISTS auto_catalog (payload jsonb NOT NULL)")
    db.execute("TRUNCATE auto_catalog")
    with db.cursor().copy("COPY auto_catalog (payload) FROM STDIN") as stream:
        for line in data.to_json(orient="records", lines=True, force_ascii=False).split("\n"):
            if line:
                stream.write_row((line,))
    print(db.execute("SELECT count(*) FROM auto_catalog").fetchone())
