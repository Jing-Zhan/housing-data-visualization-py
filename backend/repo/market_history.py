"""Persistent monthly history, kept apart from live listings."""
import hashlib
import json
import sqlite3
from pathlib import Path


def load_market_history(data_dir: Path, database: Path) -> dict:
    files = [
        data_dir / "kaggle_beijing_monthly.json",
        data_dir / "beijing_public_transactions_monthly.json",
        data_dir / "beijing_registrations_monthly.json",
    ]
    payloads = [path.read_bytes() for path in files]
    revision = hashlib.sha256(b"\0".join(payloads)).hexdigest()
    database.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS monthly (dataset TEXT, district TEXT, period TEXT, count INTEGER, unit_price INTEGER, PRIMARY KEY(dataset,district,period))")
        conn.execute("CREATE TABLE IF NOT EXISTS history_meta (id INTEGER PRIMARY KEY, revision TEXT, metadata TEXT)")
        conn.execute("BEGIN IMMEDIATE")
        meta = conn.execute("SELECT revision,metadata FROM history_meta WHERE id=1").fetchone()
        if not meta or meta[0] != revision:
            legacy, recent, registrations = map(json.loads, payloads)
            metadata = {key:value for key,value in legacy.items() if key != "series"}
            metadata.update(recentSource=recent["sourcePage"], registrationSources=registrations["sources"])
            rows = [
                (dataset, district, row["period"], row["count"], row.get("unitPrice"))
                for dataset, series in (
                    ("legacy", legacy["series"]),
                    ("recent", {"全市样本": recent["series"]}),
                    ("registrations", {"全市样本": registrations["series"]}),
                )
                for district, points in series.items() for row in points
            ]
            conn.execute("DELETE FROM monthly")
            conn.executemany("INSERT INTO monthly VALUES (?,?,?,?,?)", rows)
            conn.execute("INSERT OR REPLACE INTO history_meta VALUES (1,?,?)", (revision,json.dumps(metadata)))
        else:
            metadata = json.loads(meta[1])
        groups = {"legacy": {}, "recent": {}, "registrations": {}}
        for dataset,district,period,count,price in conn.execute("SELECT * FROM monthly ORDER BY period"):
            groups[dataset].setdefault(district, []).append({"period":period,"count":count,"unitPrice":price})
        return {**metadata, "series":groups["legacy"], "recent":groups["recent"]["全市样本"],
                "registrations":groups["registrations"]["全市样本"]}
