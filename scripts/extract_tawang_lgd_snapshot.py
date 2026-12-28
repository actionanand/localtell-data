#!/usr/bin/env python3
"""Extract the pinned May 2026 LGD village roster for Tawang only."""
import argparse
import csv
import json
from pathlib import Path

from state_tools import sha256

PARQUET_SHA = "3e67b5528351a49b50a4c7e2d9e54005b4be4d679c60e2d5d4156dc20bc51e1b"
SOURCE_CSV_SHA = "28586da9670009423972b063452c2d38907c9769857850f2d2c081c4edbe3547"
GENERATED_AT = "2026-05-25T10:12:47.864334+00:00"
SOURCE = "https://lgdirectory.gov.in/downloadDirectory.do"
COMMIT = "d43ab199f27e472f64f88d291a7cf9511aa899ed"
COLUMNS = ("state_code", "state_name", "district_code", "district_name",
           "subdistrict_code", "subdistrict_name", "village_code", "village_name",
           "census_2011_code", "village_status")


def extract(path,meta_path,output):
    if output.exists(): raise FileExistsError("Choose fresh CSV path")
    metadata=json.loads(meta_path.read_text(encoding="utf-8"))
    if (metadata.get("parquet_sha256"),metadata.get("source_csv_sha256"),
        metadata.get("generated_at"),metadata.get("source_url")) != (
        PARQUET_SHA,SOURCE_CSV_SHA,GENERATED_AT,SOURCE):
        raise ValueError("Unexpected LGD snapshot metadata")
    if sha256(path)!=PARQUET_SHA: raise ValueError("Parquet checksum mismatch")
    import duckdb
    with duckdb.connect(":memory:") as conn:
        # The only selected records are from Tawang district, Arunachal Pradesh.
        rows=conn.execute("SELECT "+", ".join(COLUMNS)+" FROM read_parquet(?) "
                          "WHERE LOWER(TRIM(state_name))='arunachal pradesh' "
                          "AND LOWER(TRIM(district_name)) IN ('tawang','tawang district') "
                          "ORDER BY subdistrict_name,village_code",[str(path)]).fetchall()
    if len(rows)<100 or any(str(r[0])!="12" for r in rows):
        raise ValueError("Incomplete or unexpected Tawang roster")
    if len({r[6] for r in rows})!=len(rows):
        raise ValueError("Duplicate LGD village codes in Tawang roster")
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x",encoding="utf-8",newline="") as f:
        w=csv.writer(f); w.writerow(COLUMNS); w.writerows(rows)
    print(json.dumps({"snapshotCommit":COMMIT,"generatedAt":GENERATED_AT,
                      "parquetSha256":PARQUET_SHA,"metadataSha256":sha256(meta_path),
                      "tawangRows":len(rows),"extractSha256":sha256(output),
                      "output":str(output)},indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("parquet","metadata","output"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args(); extract(a.parquet,a.metadata,a.output)


if __name__=="__main__": main()
