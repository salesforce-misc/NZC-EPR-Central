#!/usr/bin/env python3
"""Migrate EPR data from a source Salesforce org into ``erm-epr-nzc``.

Workflow (one subcommand per phase):

    python3 migrate.py match    --source EPRCentral --target erm-epr-nzc
    python3 migrate.py extract  --source EPRCentral --target erm-epr-nzc
    python3 migrate.py load     --source EPRCentral --target erm-epr-nzc
    python3 migrate.py all      --source EPRCentral --target erm-epr-nzc

State (id mappings, staging tables, unresolved records) is persisted to
``migration.db`` so each phase can be retried independently.

Phases:
    match    Resolve standard-object parent IDs (Account, Product2, Order,
             OrderItem) by natural-key matching between source and target.
             Populates ``id_mappings``.
    extract  Pull source records for the EPR custom objects into SQLite
             staging tables.
    load     Insert staged records into the target, swapping lookups using
             ``id_mappings``. Skips rows whose parents weren't matched and
             logs them in the ``unresolved`` table.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from typing import Any, Callable

import db
import sf

# ---------------------------------------------------------------------------
# Object configuration
# ---------------------------------------------------------------------------

# Custom EPR objects we own. Lookups list (field, parent_object).
EPR_OBJECTS: dict[str, dict[str, Any]] = {
    "EPR_Fee_Schedule__c": {
        "fields": [
            "State__c",
            "Year__c",
            "Material_Class__c",
            "Covered_Material_Type__c",
            "Accepted_PRO_RAL__c",
            "Accepted_USCL_or_LG_Depot__c",
            "LOW_Base_Fee_Rate_lb__c",
            "LOW_SIM_Portion_lb__c",
            "LOW_Disposal_Portion_lb__c",
            "LOW_Fee_Rate_lb__c",
            "HIGH_Base_Fee_Rate_lb__c",
            "HIGH_SIM_Portion_lb__c",
            "HIGH_Disposal_Portion_lb__c",
            "HIGH_Fee_Rate_lb__c",
        ],
        "lookups": [],
        # Composite key used to detect duplicates if the same record was
        # already loaded into the target by a previous run.
        "natural_key": [
            "State__c",
            "Year__c",
            "Material_Class__c",
            "Covered_Material_Type__c",
        ],
    },
    "Product_Packaging__c": {
        "fields": [
            "Packaging_Type__c",
            "Consumption_Unit__c",
            "Units_Consumed__c",
        ],
        "lookups": [
            ("Order_Product__c", "OrderItem"),
            ("Packaging_Material__c", "Product2"),
            ("Supplier__c", "Account"),
        ],
        "natural_key": [],  # always insert; rerun => use --reset to clear
    },
    "EPR_Applied_Fee__c": {
        # Most fields on this object are formula-derived; the only writable
        # columns are the two lookups (one is master-detail).
        "fields": [],
        "lookups": [
            ("EPR_Fee_Schedule__c", "EPR_Fee_Schedule__c"),
            ("Order_Product__c", "OrderItem"),
        ],
        "natural_key": [],
    },
}

# Standard-object parents resolved by natural key. Each entry tells us how to
# uniquely identify a record in either org so we can match source IDs to
# target IDs.
PARENT_OBJECTS: dict[str, dict[str, Any]] = {
    "Account": {
        "select": "Id, Name",
        "key_fields": ["Name"],
    },
    "Product2": {
        "select": "Id, Name, ProductCode",
        "key_fields": ["Name", "ProductCode"],
    },
    "Order": {
        # OrderNumber is system-assigned and not portable, so we key by the
        # combination most likely to match: Account + EffectiveDate + Status.
        "select": "Id, OrderNumber, AccountId, EffectiveDate, Status",
        "key_fields": ["AccountId", "EffectiveDate", "Status"],
        "depends_on": "Account",
    },
    "OrderItem": {
        "select": "Id, OrderId, Product2Id, Quantity, UnitPrice",
        "key_fields": ["OrderId", "Product2Id", "Quantity", "UnitPrice"],
        "depends_on": "Order",
    },
}


# ---------------------------------------------------------------------------
# Match: build id_mappings for parent objects
# ---------------------------------------------------------------------------


def _natural_key(rec: dict[str, Any], fields: list[str]) -> tuple:
    return tuple(rec.get(f) for f in fields)


def _translate(rec: dict[str, Any], field: str, mappings: dict[str, str]) -> Any:
    """Replace a source ID in ``rec[field]`` with its target counterpart."""
    val = rec.get(field)
    if not val or not isinstance(val, str):
        return val
    return mappings.get(val, val)


def match_parents(source: str, target: str, run_id: int) -> dict[str, dict[str, int]]:
    """Match standard-object parents by natural key. Resolves dependencies in order."""
    summary: dict[str, dict[str, int]] = {}
    for obj, cfg in PARENT_OBJECTS.items():
        print(f"\n=== Matching {obj} ===")
        src_query = f"SELECT {cfg['select']} FROM {obj}"
        tgt_query = src_query
        src_recs = sf.soql(source, src_query)
        tgt_recs = sf.soql(target, tgt_query)
        print(f"  source={len(src_recs)}  target={len(tgt_recs)}")

        # If this object depends on another (e.g. Order → Account),
        # rewrite the source IDs of the dependency in the source records
        # so keys are comparable to target records.
        dep = cfg.get("depends_on")
        if dep:
            dep_map = db.get_mappings(dep)
            dep_field = "AccountId" if dep == "Account" else f"{dep}Id"
            for r in src_recs:
                r[dep_field] = _translate(r, dep_field, dep_map)

        target_index: dict[tuple, str] = {}
        for r in tgt_recs:
            target_index.setdefault(_natural_key(r, cfg["key_fields"]), r["Id"])

        matched = 0
        unmatched = 0
        for r in src_recs:
            key = _natural_key(r, cfg["key_fields"])
            tid = target_index.get(key)
            if tid:
                db.upsert_mapping(obj, r["Id"], tid, "existing")
                matched += 1
            else:
                db.upsert_mapping(obj, r["Id"], None, "skipped", "no natural-key match")
                db.record_unresolved(
                    run_id,
                    obj,
                    r["Id"],
                    detail=f"no target record for key={key}",
                )
                unmatched += 1
        summary[obj] = {"source": len(src_recs), "target": len(tgt_recs), "matched": matched, "unmatched": unmatched}
        print(f"  matched={matched}  unmatched={unmatched}")
    return summary


# ---------------------------------------------------------------------------
# Extract: pull source EPR records into SQLite staging
# ---------------------------------------------------------------------------


def extract_epr(source: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for obj, cfg in EPR_OBJECTS.items():
        select_fields = ["Id", *cfg["fields"]]
        for fld, _ in cfg["lookups"]:
            select_fields.append(fld)
        print(f"\n=== Extracting {obj} ===")
        records = sf.soql(source, f"SELECT {', '.join(select_fields)} FROM {obj}")
        n = db.stage_records(obj, records)
        counts[obj] = n
        print(f"  staged {n} records")
    return counts


# ---------------------------------------------------------------------------
# Load: insert staged records into target, resolving lookups
# ---------------------------------------------------------------------------


def _existing_natural_keys(target: str, obj: str, key_fields: list[str]) -> set[tuple]:
    """Pre-load the target's natural keys so we don't double-create."""
    if not key_fields:
        return set()
    print(f"  preloading existing target {obj} natural keys")
    rows = sf.soql(target, f"SELECT Id, {', '.join(key_fields)} FROM {obj}")
    return {_natural_key(r, key_fields) for r in rows}


def load_epr(target: str, run_id: int) -> dict[str, dict[str, int]]:
    summary: dict[str, dict[str, int]] = {}
    for obj, cfg in EPR_OBJECTS.items():
        print(f"\n=== Loading {obj} ===")
        rows = db.staged_rows(obj)
        if not rows:
            print("  nothing staged; skipping")
            summary[obj] = {"staged": 0}
            continue

        existing = _existing_natural_keys(target, obj, cfg["natural_key"])
        records_to_create: list[dict[str, Any]] = []
        source_ids_in_order: list[str] = []
        skipped_existing = 0
        skipped_unresolved = 0

        for row in rows:
            payload: dict[str, Any] = {}
            ok = True
            # Direct fields
            for fld in cfg["fields"]:
                v = row[fld]
                if v is not None:
                    payload[fld] = v
            # Lookup translation
            for fld, parent in cfg["lookups"]:
                src_val = row[fld]
                if not src_val:
                    continue
                tgt = db.get_mapping(parent, src_val)
                if not tgt:
                    db.record_unresolved(
                        run_id,
                        obj,
                        row["_source_id"],
                        missing_field=fld,
                        missing_source_id=src_val,
                        detail=f"no {parent} mapping",
                    )
                    db.mark_staged(
                        obj,
                        row["_source_id"],
                        None,
                        "skipped",
                        f"unresolved {fld}={src_val}",
                    )
                    ok = False
                    break
                payload[fld] = tgt
            if not ok:
                skipped_unresolved += 1
                continue

            # Skip dup if natural key already in target
            if cfg["natural_key"]:
                key = _natural_key(payload, cfg["natural_key"])
                if key in existing:
                    db.mark_staged(
                        obj,
                        row["_source_id"],
                        None,
                        "skipped",
                        "natural key already in target",
                    )
                    skipped_existing += 1
                    continue

            records_to_create.append(payload)
            source_ids_in_order.append(row["_source_id"])

        print(
            f"  to create={len(records_to_create)}  "
            f"skipped_existing={skipped_existing}  "
            f"skipped_unresolved={skipped_unresolved}"
        )
        results = sf.composite_create(target, obj, records_to_create)
        created = 0
        failed = 0
        for src_id, res in zip(source_ids_in_order, results):
            if res.get("success"):
                db.upsert_mapping(obj, src_id, res["id"], "created")
                db.mark_staged(obj, src_id, res["id"], "created")
                created += 1
            else:
                err = json.dumps(res.get("errors", []))
                db.mark_staged(obj, src_id, None, "failed", err[:1000])
                failed += 1

        summary[obj] = {
            "staged": len(rows),
            "created": created,
            "failed": failed,
            "skipped_existing": skipped_existing,
            "skipped_unresolved": skipped_unresolved,
        }
    return summary


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["match", "extract", "load", "all", "report", "reset"])
    ap.add_argument("--source", help="Source org alias or username (e.g. EPRCentral)")
    ap.add_argument("--target", help="Target org alias or username", default="erm-epr-nzc")
    ap.add_argument(
        "--reset",
        action="store_true",
        help="With phase=reset: clear staging + id_mappings for EPR objects",
    )
    args = ap.parse_args()

    if args.phase == "report":
        report()
        return 0
    if args.phase == "reset":
        for obj in EPR_OBJECTS:
            db.reset_object(obj)
        print("Cleared staging and id_mappings for EPR objects.")
        return 0

    if not args.source:
        ap.error("--source is required for match/extract/load/all")

    run_id = db.start_run(args.phase, args.source, args.target)
    print(f"Run #{run_id}: {args.phase}  source={args.source}  target={args.target}")
    summary: dict[str, Any] = {}
    try:
        if args.phase in ("match", "all"):
            summary["match"] = match_parents(args.source, args.target, run_id)
        if args.phase in ("extract", "all"):
            summary["extract"] = extract_epr(args.source)
        if args.phase in ("load", "all"):
            summary["load"] = load_epr(args.target, run_id)
        db.finish_run(run_id, "completed", summary)
    except Exception as e:  # pragma: no cover - script-level
        db.finish_run(run_id, "failed", {"error": str(e), "summary": summary})
        raise
    print("\nSummary:\n" + json.dumps(summary, indent=2, default=str))
    return 0


def report() -> None:
    """Quick text summary of what's currently in the SQLite DB."""
    print("=== id_mappings (counts by object/match_type) ===")
    with db.conn() as c:
        rows = c.execute(
            """SELECT object_type, match_type, COUNT(*) AS n
               FROM id_mappings GROUP BY object_type, match_type
               ORDER BY object_type, match_type"""
        ).fetchall()
    for r in rows:
        print(f"  {r['object_type']:30s}  {r['match_type']:10s}  {r['n']}")

    print("\n=== Staging table status ===")
    for obj in EPR_OBJECTS:
        s = db.stats(obj)
        if s:
            print(f"  {obj:30s}  {s}")

    print("\n=== Unresolved (last 10) ===")
    with db.conn() as c:
        rows = c.execute(
            """SELECT object_type, source_id, missing_field, missing_source_id, detail
               FROM unresolved ORDER BY id DESC LIMIT 10"""
        ).fetchall()
    for r in rows:
        print(
            f"  {r['object_type']:30s}  src={r['source_id']:>20s}  "
            f"miss={r['missing_field']}  detail={r['detail']}"
        )


if __name__ == "__main__":
    sys.exit(main())
