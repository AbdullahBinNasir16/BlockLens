"""Copy BlockLens's forward log (the live_prediction table) to a file.

Run it from the project's backend folder, with the same Python you run
BlockLens with:

    python export_live_log.py

It only reads: the transaction is read-only and nothing in the database
changes. It writes live_prediction.csv.gz next to this script; send that file
back. It uses the same database settings as BlockLens (DATABASE_URL, or the
default 127.0.0.1:5433).
"""
import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from blocklens.store.db import engine  # noqa: E402

OUT = Path(__file__).resolve().with_name("live_prediction.csv.gz")

conn = engine().raw_connection()
try:
    cur = conn.cursor()
    cur.execute("set transaction read only")
    cur.execute("select count(*), min(launch_ts), max(launch_ts), "
                "count(*) filter (where buyer_loss is not null) from live_prediction")
    n, first, last, resolved = cur.fetchone()
    print(f"{n} launches logged, {resolved} with an outcome, from {first} to {last}")
    with gzip.open(OUT, "wb") as f, cur.copy(
            "COPY (select * from live_prediction) TO STDOUT WITH (FORMAT csv, HEADER)") as cp:
        for block in cp:
            f.write(block)
    conn.rollback()
finally:
    conn.close()
print(f"Done: {OUT} ({OUT.stat().st_size / 1e6:.1f} MB). Please send this file.")
