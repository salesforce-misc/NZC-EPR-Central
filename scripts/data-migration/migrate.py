#!/usr/bin/env python3
"""Migrate EPR data from a source Salesforce org into ``erm-epr-nzc``.

Workflow (one subcommand per phase):

    python3 migrate.py parents  --source EPRCentral --target erm-epr-nzc
    python3 migrate.py extract  --source EPRCentral --target erm-epr-nzc
    python3 migrate.py load     --source EPRCentral --target erm-epr-nzc
    python3 migrate.py all      --source EPRCentral --target erm-epr-nzc

State (id mappings, staging tables, unresolved records) is persisted to
``migration.db`` so each phase can be retried independently.

Phases:
    parents  Match (or copy when missing) the standard-object parents
             needed by the EPR custom objects: Account, Pricebook2,
             Product2, PricebookEntry, Order, OrderItem. Populates
             ``id_mappings`` and creates missing parents in the target.
    extract  Pull source records for the EPR custom objects into SQLite
             staging tables.
    load     Insert staged records into the target, swapping lookups using
             ``id_mappings``. Skips rows whose parents weren't matched and
             logs them in the ``unresolved`` table.

Idempotency: every phase is safe to re-run. Parents use a dedup key
(``OrderReferenceNumber`` for Order, composite natural key for OrderItem,
``Name``/``ProductCode`` for Product2) so reruns will not create
duplicate records.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import db
import sf

# ---------------------------------------------------------------------------
# Object configuration
# ---------------------------------------------------------------------------

# Parent objects processed in order. Each entry describes how to find an
# existing record in the target (``natural_key`` and / or ``External_ID__c``)
# and, when ``creatable`` is true, how to populate a fresh record.
#
# Dedup precedence (strongest signal first):
#   1. SQLite ``id_mappings`` (already mapped in a prior run).
#   2. Target ``External_ID__c`` == source.Id  (the script writes this when
#      creating, so reruns immediately re-find their copies).
#   3. Composite ``natural_key`` match against existing target records.
#   4. Otherwise create (when ``creatable`` is true).
#
# ``no_external_id`` opts out of (2) for objects that don't have a custom
# External_ID__c field (e.g. PricebookEntry, whose composite key is the
# enforced uniqueness constraint).
#
# ``lookup_rewrites`` are applied to source records BEFORE indexing /
# comparing so all IDs used in natural keys and create payloads refer to
# the target org.
PARENTS: list[dict[str, Any]] = [
    {
        "name": "Account",
        "select": (
            "Id, Name, Type, Industry, Description, Phone, Website, "
            "BillingStreet, BillingCity, BillingState, BillingPostalCode, BillingCountry"
        ),
        "natural_key": ["Name"],
        "creatable": True,
        "create_fields": [
            "Name", "Type", "Industry", "Description", "Phone", "Website",
            "BillingStreet", "BillingCity", "BillingState", "BillingPostalCode", "BillingCountry",
        ],
    },
    {
        "name": "Pricebook2",
        "select": "Id, Name, IsStandard, IsActive",
        "natural_key": ["Name"],
        "creatable": False,
    },
    {
        "name": "Product2",
        "select": "Id, Name, ProductCode, Family, Description, IsActive",
        "natural_key": ["Name", "ProductCode"],
        "creatable": True,
        "create_fields": ["Name", "ProductCode", "Family", "Description", "IsActive"],
    },
    {
        "name": "PricebookEntry",
        "select": "Id, Pricebook2Id, Product2Id, UnitPrice, IsActive, UseStandardPrice",
        "no_external_id": True,
        "lookup_rewrites": [
            ("Pricebook2Id", "Pricebook2"),
            ("Product2Id", "Product2"),
        ],
        # Salesforce enforces uniqueness on (Pricebook2Id, Product2Id).
        "natural_key": ["Pricebook2Id", "Product2Id"],
        "creatable": True,
        "create_fields": [
            "Pricebook2Id",
            "Product2Id",
            "UnitPrice",
            "IsActive",
            "UseStandardPrice",
        ],
        # Standard-pricebook entries must be created before custom-pricebook
        # entries for the same product. ``standard_first`` triggers a
        # 2-pass insert (standard PBEs first, then non-standard).
        "standard_first": True,
    },
    {
        "name": "Order",
        "select": (
            "Id, AccountId, Pricebook2Id, EffectiveDate, EndDate, Status, "
            "Description, Type"
        ),
        "lookup_rewrites": [
            ("AccountId", "Account"),
            ("Pricebook2Id", "Pricebook2"),
        ],
        # No natural key &mdash; rely on External_ID__c only. The two demo
        # orgs hold disjoint Order datasets, so any natural-key heuristic
        # would either miss everything or risk false positives.
        "natural_key": [],
        "creatable": True,
        "create_fields": [
            "AccountId",
            "Pricebook2Id",
            "EffectiveDate",
            "EndDate",
            "Description",
            "Type",
        ],
        # Orders MUST be inserted as Draft so we can attach OrderItems;
        # the original status is re-applied after OrderItem load.
        "create_overrides": {"Status": "Draft"},
        "remember_source_status": True,
    },
    {
        "name": "OrderItem",
        "select": (
            "Id, OrderId, PricebookEntryId, Product2Id, Quantity, UnitPrice, "
            "Description, ServiceDate, EndDate"
        ),
        "lookup_rewrites": [
            ("OrderId", "Order"),
            ("PricebookEntryId", "PricebookEntry"),
        ],
        "natural_key": ["OrderId", "PricebookEntryId", "Quantity", "UnitPrice"],
        "creatable": True,
        "create_fields": [
            "OrderId",
            "PricebookEntryId",
            "Quantity",
            "UnitPrice",
            "Description",
            "ServiceDate",
            "EndDate",
        ],
        # Some source OrderItems carry only Product2Id (no PricebookEntryId).
        # Resolve those to the standard-pricebook entry for the mapped product
        # before falling through to the regular create path.
        "fixup_orderitem_pbe": True,
    },
]


# Custom EPR objects we own. ``lookups`` is a list of (field, parent_object).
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
        # Composite natural key for dedup-on-rerun. After lookup translation,
        # the (target OrderItem, target Product2, target Account) triple
        # uniquely identifies a packaging row.
        "natural_key": ["Order_Product__c", "Packaging_Material__c", "Supplier__c"],
    },
    "EPR_Applied_Fee__c": {
        # Most fields on this object are formula-derived; only the two
        # lookups (one master-detail, one regular) are writable.
        "fields": [],
        "lookups": [
            ("EPR_Fee_Schedule__c", "EPR_Fee_Schedule__c"),
            ("Order_Product__c", "OrderItem"),
        ],
        "natural_key": ["EPR_Fee_Schedule__c", "Order_Product__c"],
    },
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _natural_key(rec: dict[str, Any], fields: list[str]) -> tuple:
    return tuple(rec.get(f) for f in fields)


def _coerce_for_payload(value: Any) -> Any:
    """SOQL booleans come back as Python booleans; numeric strings need to be
    re-parsed because the staging table stores everything as TEXT. Salesforce
    accepts ``true``/``false``, integers, floats, and strings &mdash; so the
    safest thing to do is leave booleans/None alone and pass strings through.
    """
    return value


# ---------------------------------------------------------------------------
# Parent processing: match-or-create
# ---------------------------------------------------------------------------


def _build_target_index(records: list[dict[str, Any]], key_fields: list[str]) -> dict[tuple, str]:
    """Index target records by their natural key. ``None`` is preserved so
    a source record with a null key component matches a target record with
    the same null component. Records where ALL key fields are null are
    skipped &mdash; that tuple wouldn't carry enough information to dedup
    safely.
    """
    idx: dict[tuple, str] = {}
    for r in records:
        key = _natural_key(r, key_fields)
        if all(v is None for v in key):
            continue
        idx.setdefault(key, r["Id"])
    return idx


def _process_one_parent(
    cfg: dict[str, Any],
    source: str,
    target: str,
    run_id: int,
    pending_activations: list[tuple[str, str]],
) -> dict[str, int]:
    obj = cfg["name"]
    has_ext_id = not cfg.get("no_external_id", False)
    creatable = cfg.get("creatable", False)
    natural_key = cfg.get("natural_key", [])

    select = cfg["select"]
    if has_ext_id and "External_ID__c" not in select:
        select += ", External_ID__c"

    print(f"\n=== Processing parent {obj} ===")
    src_recs = sf.soql(source, f"SELECT {select} FROM {obj}")
    tgt_recs = sf.soql(target, f"SELECT {select} FROM {obj}")
    print(f"  source={len(src_recs)}  target={len(tgt_recs)}")

    # Translate source lookup IDs to their target counterparts.
    lookup_failures: dict[str, list[tuple[str, str, str]]] = {}
    for fld, parent in cfg.get("lookup_rewrites", []):
        parent_map = db.get_mappings(parent)
        for r in src_recs:
            src_val = r.get(fld)
            if not src_val:
                continue
            tgt_val = parent_map.get(src_val)
            if tgt_val is None:
                lookup_failures.setdefault(r["Id"], []).append((fld, parent, src_val))
                r[fld] = None
            else:
                r[fld] = tgt_val

    # Object-specific fixup: some source OrderItems carry only Product2Id
    # (no PricebookEntryId). Map them to the corresponding standard-pricebook
    # entry in the target so they can still be inserted.
    if cfg.get("fixup_orderitem_pbe"):
        _fixup_orderitem_pbe(target, src_recs)

    # Indices into the target.
    tgt_by_ext_id: dict[str, str] = {}
    if has_ext_id:
        for r in tgt_recs:
            ext = r.get("External_ID__c")
            if ext:
                tgt_by_ext_id.setdefault(ext, r["Id"])
    tgt_by_natural = _build_target_index(tgt_recs, natural_key) if natural_key else {}
    tgt_by_id: dict[str, dict[str, Any]] = {r["Id"]: r for r in tgt_recs}

    existing_mappings = db.get_mappings(obj)

    matched_ext_id = 0
    matched_natural = 0
    already_mapped = 0
    unresolved = 0
    to_create: list[dict[str, Any]] = []
    create_src_ids: list[str] = []
    create_src_records: list[dict[str, Any]] = []

    for r in src_recs:
        sid = r["Id"]

        # 1. Already mapped in a previous run.
        if sid in existing_mappings:
            already_mapped += 1
            # Re-queue activation if a previous run left this Order as Draft.
            if cfg.get("remember_source_status"):
                tgt_id = existing_mappings[sid]
                tgt_status = tgt_by_id.get(tgt_id, {}).get("Status")
                src_status = r.get("Status")
                if (
                    src_status
                    and src_status != tgt_status
                    and src_status != cfg.get("create_overrides", {}).get("Status")
                ):
                    pending_activations.append((tgt_id, src_status))
            continue

        # 2. A lookup couldn't be translated &mdash; nothing else we can do.
        if sid in lookup_failures:
            for fld, parent, missing in lookup_failures[sid]:
                db.record_unresolved(
                    run_id, obj, sid,
                    missing_field=fld, missing_source_id=missing,
                    detail=f"no {parent} mapping",
                )
            db.upsert_mapping(obj, sid, None, "skipped", "unresolved lookup")
            unresolved += 1
            continue

        # 3. External_ID__c match (target was created by us in a prior run).
        if has_ext_id and sid in tgt_by_ext_id:
            tgt_id = tgt_by_ext_id[sid]
            db.upsert_mapping(obj, sid, tgt_id, "existing")
            matched_ext_id += 1
            # Re-queue activation if a previous run left this Order as Draft.
            if cfg.get("remember_source_status"):
                tgt_status = tgt_by_id.get(tgt_id, {}).get("Status")
                src_status = r.get("Status")
                if (
                    src_status
                    and src_status != tgt_status
                    and src_status != cfg.get("create_overrides", {}).get("Status")
                ):
                    pending_activations.append((tgt_id, src_status))
            continue

        # 4. Natural-key match against pre-existing target records.
        if natural_key:
            key = _natural_key(r, natural_key)
            if not all(v is None for v in key) and key in tgt_by_natural:
                db.upsert_mapping(obj, sid, tgt_by_natural[key], "existing")
                matched_natural += 1
                continue

        # 5. Create or skip.
        if not creatable:
            db.upsert_mapping(obj, sid, None, "skipped", "no match and not creatable")
            db.record_unresolved(run_id, obj, sid, detail="no match and not creatable")
            unresolved += 1
            continue

        payload: dict[str, Any] = {}
        for f in cfg.get("create_fields", []):
            v = r.get(f)
            if v is None or v == "":
                continue
            payload[f] = v
        for f, v in cfg.get("create_overrides", {}).items():
            payload[f] = v
        if has_ext_id:
            payload["External_ID__c"] = sid

        to_create.append(payload)
        create_src_ids.append(sid)
        create_src_records.append(r)

    print(
        f"  matched_ext_id={matched_ext_id}  matched_natural={matched_natural}  "
        f"already_mapped={already_mapped}  to_create={len(to_create)}  "
        f"unresolved={unresolved}"
    )

    # ----- Bulk-create missing records -----
    created = 0
    failed = 0
    if to_create:
        # PricebookEntry: a non-standard PricebookEntry can only be inserted
        # AFTER the corresponding standard PricebookEntry exists for the same
        # Product2. To avoid FIELD_INTEGRITY_EXCEPTION across the 200-row
        # composite-batch boundary we explicitly split into two passes.
        if cfg.get("standard_first"):
            std_pbs = {
                p["Id"]: p["IsStandard"]
                for p in sf.soql(target, "SELECT Id, IsStandard FROM Pricebook2")
            }
            std_idx = [
                i for i in range(len(to_create))
                if std_pbs.get(to_create[i].get("Pricebook2Id"))
            ]
            cust_idx = [i for i in range(len(to_create)) if i not in set(std_idx)]
            passes = [
                ("standard", std_idx),
                ("custom", cust_idx),
            ]
        else:
            passes = [("only", list(range(len(to_create))))]

        for label, idxs in passes:
            if not idxs:
                continue
            batch = [to_create[i] for i in idxs]
            batch_sids = [create_src_ids[i] for i in idxs]
            batch_recs = [create_src_records[i] for i in idxs]
            if len(passes) > 1:
                print(f"  pass={label} count={len(batch)}")
            results = sf.composite_create(target, obj, batch)
            for sid, src_rec, payload, res in zip(batch_sids, batch_recs, batch, results):
                if res.get("success"):
                    db.upsert_mapping(obj, sid, res["id"], "created")
                    created += 1
                    if cfg.get("remember_source_status"):
                        original = src_rec.get("Status")
                        overridden = cfg.get("create_overrides", {}).get("Status")
                        if original and original != overridden:
                            pending_activations.append((res["id"], original))
                else:
                    err = json.dumps(res.get("errors", []))[:1000]
                    db.upsert_mapping(obj, sid, None, "failed", err)
                    db.record_unresolved(run_id, obj, sid, detail=f"create failed: {err}")
                    failed += 1
        print(f"  created={created}  failed={failed}")

    return {
        "source": len(src_recs),
        "target": len(tgt_recs),
        "matched_ext_id": matched_ext_id,
        "matched_natural": matched_natural,
        "already_mapped": already_mapped,
        "created": created,
        "failed": failed,
        "unresolved": unresolved,
    }


def process_parents(source: str, target: str, run_id: int) -> dict[str, dict[str, int]]:
    """Match (or create) parents in the target. Order activation runs last."""
    summary: dict[str, dict[str, int]] = {}
    pending_activations: list[tuple[str, str]] = []

    for cfg in PARENTS:
        summary[cfg["name"]] = _process_one_parent(
            cfg, source, target, run_id, pending_activations
        )
        # Run any post-phase hooks. Critical for Order: an Order with a null
        # Pricebook2Id cannot accept OrderItems, so we must set it BEFORE
        # the OrderItem phase runs.
        if cfg["name"] == "Order":
            ensured = _ensure_order_pricebooks(target)
            summary["Order"]["pricebook_patched"] = ensured

    if pending_activations:
        print(f"\n=== Activating {len(pending_activations)} Orders to original status ===")
        ok, ko = _bulk_patch_status(target, "Order", pending_activations, run_id)
        summary["__activations__"] = {"updated": ok, "failed": ko}
        print(f"  activated={ok}  failed={ko}")

    return summary


def _ensure_order_pricebooks(target: str) -> int:
    """Set ``Pricebook2Id`` to the standard pricebook for every Order that
    we mapped (created or matched) and that currently has a null Pricebook2.
    Salesforce locks an Order's pricebook once OrderItems exist, so this
    MUST run before the OrderItem phase. Returns the number patched.
    """
    src_ids = list(db.get_mappings("Order").keys())
    if not src_ids:
        return 0
    std = sf.soql(target, "SELECT Id FROM Pricebook2 WHERE IsStandard=true LIMIT 1")
    if not std:
        return 0
    std_pb_id = std[0]["Id"]

    # Filter to Orders we touched, with null Pricebook2.
    in_clause = "', '".join(src_ids)
    rows = sf.soql(
        target,
        "SELECT Id FROM Order "
        f"WHERE External_ID__c IN ('{in_clause}') AND Pricebook2Id = null",
    )
    if not rows:
        return 0
    print(f"  patching Pricebook2Id on {len(rows)} migrated Orders → standard pricebook")

    payload_rows = [{"Id": r["Id"], "Pricebook2Id": std_pb_id} for r in rows]
    ok = 0
    ko = 0
    for chunk in sf.chunks(payload_rows, 200):
        token, instance = sf.get_credentials(target)
        url = f"{instance}/services/data/v60.0/composite/sobjects"
        results = sf._http(
            "PATCH", url, token,
            {
                "allOrNone": False,
                "records": [{**r, "attributes": {"type": "Order"}} for r in chunk],
            },
        )
        for res in results:
            if res.get("success"):
                ok += 1
            else:
                ko += 1
    print(f"  pricebook patched: ok={ok}  failed={ko}")
    return ok


def _bulk_patch_status(
    target: str, sobject: str, pairs: list[tuple[str, str]], run_id: int
) -> tuple[int, int]:
    """PATCH ``Status`` for a list of (id, status) pairs via the composite
    SObject Collections endpoint. Failures are recorded in ``unresolved``.
    """
    ok = 0
    ko = 0
    rows = [{"Id": rid, "Status": status} for rid, status in pairs]
    for chunk in sf.chunks(rows, 200):
        token, instance = sf.get_credentials(target)
        url = f"{instance}/services/data/v60.0/composite/sobjects"
        payload = {
            "allOrNone": False,
            "records": [{**r, "attributes": {"type": sobject}} for r in chunk],
        }
        results = sf._http("PATCH", url, token, payload)
        for original, res in zip(chunk, results):
            if res.get("success"):
                ok += 1
            else:
                ko += 1
                err = json.dumps(res.get("errors", []))[:1000]
                db.record_unresolved(
                    run_id, sobject, original["Id"],
                    detail=f"activation failed (target Order): {err}",
                )
    return ok, ko


def _fixup_orderitem_pbe(target: str, src_recs: list[dict[str, Any]]) -> None:
    """Fill in ``PricebookEntryId`` for source OrderItems that have only
    ``Product2Id`` set. Looks up the standard-pricebook entry for the
    mapped target Product2; creates one if it doesn't already exist.
    """
    needs_fix = [
        r for r in src_recs
        if not r.get("PricebookEntryId") and r.get("Product2Id")
    ]
    if not needs_fix:
        return

    print(f"  fixup: {len(needs_fix)} OrderItems with null PricebookEntryId")
    p2_map = db.get_mappings("Product2")

    # Translate source Product2Ids and gather the unique target Product2Ids.
    target_p2_ids: set[str] = set()
    for r in needs_fix:
        sp2 = r["Product2Id"]
        tp2 = p2_map.get(sp2)
        if tp2:
            r["_fixup_tgt_p2"] = tp2
            target_p2_ids.add(tp2)

    if not target_p2_ids:
        print("  fixup: no Product2 mappings available, skipping")
        return

    # Find the standard pricebook in the target.
    std_pbs = sf.soql(target, "SELECT Id FROM Pricebook2 WHERE IsStandard=true")
    if not std_pbs:
        print("  fixup: no standard Pricebook2 in target")
        return
    std_pb_id = std_pbs[0]["Id"]

    # Look up existing standard PBEs for these products.
    p2_list = "', '".join(target_p2_ids)
    existing = sf.soql(
        target,
        f"SELECT Id, Product2Id FROM PricebookEntry WHERE Pricebook2Id='{std_pb_id}' "
        f"AND Product2Id IN ('{p2_list}') AND IsActive=true",
    )
    pbe_by_p2 = {r["Product2Id"]: r["Id"] for r in existing}
    missing_p2 = target_p2_ids - set(pbe_by_p2)

    # Create standard PBEs for any that are missing.
    if missing_p2:
        print(f"  fixup: creating {len(missing_p2)} missing standard PBEs")
        # Pick a UnitPrice from any source OrderItem referencing this product
        unit_price_for_p2: dict[str, float] = {}
        for r in needs_fix:
            tp2 = r.get("_fixup_tgt_p2")
            if tp2 in missing_p2 and r.get("UnitPrice") is not None:
                unit_price_for_p2.setdefault(tp2, float(r["UnitPrice"]))
        rows = [
            {
                "Pricebook2Id": std_pb_id,
                "Product2Id": tp2,
                "UnitPrice": unit_price_for_p2.get(tp2, 0),
                "IsActive": True,
                "UseStandardPrice": False,
            }
            for tp2 in missing_p2
        ]
        results = sf.composite_create(target, "PricebookEntry", rows)
        for row, res in zip(rows, results):
            if res.get("success"):
                pbe_by_p2[row["Product2Id"]] = res["id"]

    # Apply the resolved PBE Ids back onto the source records.
    fixed = 0
    for r in needs_fix:
        tp2 = r.get("_fixup_tgt_p2")
        if tp2 and tp2 in pbe_by_p2:
            r["PricebookEntryId"] = pbe_by_p2[tp2]
            fixed += 1
    print(f"  fixup: resolved PricebookEntryId for {fixed}/{len(needs_fix)} OrderItems")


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
# Load: insert staged EPR records into target
# ---------------------------------------------------------------------------


def _existing_natural_keys_for_epr(
    target: str, obj: str, key_fields: list[str]
) -> dict[tuple, str]:
    """Pre-load the target's natural keys (key &rarr; target Id) so we
    don't double-create AND so we can record id_mappings for skipped rows.
    """
    if not key_fields:
        return {}
    print(f"  preloading existing target {obj} natural keys")
    rows = sf.soql(target, f"SELECT Id, {', '.join(key_fields)} FROM {obj}")
    out: dict[tuple, str] = {}
    for r in rows:
        key = _natural_key(r, key_fields)
        # Preserve None: null lookups should match null lookups across orgs.
        # Only skip records whose key is entirely null (no useful information).
        if all(v is None for v in key):
            continue
        out.setdefault(key, r["Id"])
    return out


def load_epr(target: str, run_id: int) -> dict[str, dict[str, int]]:
    summary: dict[str, dict[str, int]] = {}
    for obj, cfg in EPR_OBJECTS.items():
        print(f"\n=== Loading {obj} ===")
        rows = db.staged_rows(obj)
        if not rows:
            print("  nothing staged; skipping")
            summary[obj] = {"staged": 0}
            continue

        existing = _existing_natural_keys_for_epr(target, obj, cfg["natural_key"])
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

            if cfg["natural_key"]:
                key = _natural_key(payload, cfg["natural_key"])
                if not all(v is None for v in key) and key in existing:
                    existing_target_id = existing[key]
                    # Record the source &rarr; target mapping so subsequent
                    # EPR objects (e.g. EPR_Applied_Fee__c) can resolve their
                    # lookup to this fee schedule.
                    db.upsert_mapping(obj, row["_source_id"], existing_target_id, "existing")
                    db.mark_staged(
                        obj, row["_source_id"], existing_target_id,
                        "skipped", "natural key already in target",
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

        results = sf.composite_create(target, obj, records_to_create) if records_to_create else []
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
# Reporting
# ---------------------------------------------------------------------------


def report() -> None:
    print("=== id_mappings (counts by object/match_type) ===")
    with db.conn() as c:
        rows = c.execute(
            """SELECT object_type, match_type, COUNT(*) AS n
               FROM id_mappings GROUP BY object_type, match_type
               ORDER BY object_type, match_type"""
        ).fetchall()
    for r in rows:
        print(f"  {r['object_type']:30s}  {r['match_type']:12s}  {r['n']}")

    print("\n=== Staging table status ===")
    for obj in EPR_OBJECTS:
        s = db.stats(obj)
        if s:
            print(f"  {obj:30s}  {s}")

    print("\n=== Unresolved (last 15) ===")
    with db.conn() as c:
        rows = c.execute(
            """SELECT object_type, source_id, missing_field, missing_source_id, detail
               FROM unresolved ORDER BY id DESC LIMIT 15"""
        ).fetchall()
    for r in rows:
        print(
            f"  {r['object_type']:25s}  src={r['source_id']:>20s}  "
            f"miss={(r['missing_field'] or '-'):20s}  detail={r['detail']}"
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "phase",
        choices=["parents", "extract", "load", "all", "report", "reset", "match"],
        help='Use "match" as a backwards-compatible alias for "parents".',
    )
    ap.add_argument("--source", help="Source org alias or username (e.g. EPRCentral)")
    ap.add_argument("--target", help="Target org alias or username", default="erm-epr-nzc")
    args = ap.parse_args()

    if args.phase == "report":
        report()
        return 0
    if args.phase == "reset":
        for obj in EPR_OBJECTS:
            db.reset_object(obj)
        for cfg in PARENTS:
            if cfg.get("creatable"):
                db.reset_object(cfg["name"])
        print("Cleared staging and id_mappings for EPR + creatable-parent objects.")
        return 0

    if not args.source:
        ap.error("--source is required for parents/extract/load/all")

    if args.phase == "match":
        args.phase = "parents"  # alias

    run_id = db.start_run(args.phase, args.source, args.target)
    print(f"Run #{run_id}: {args.phase}  source={args.source}  target={args.target}")
    summary: dict[str, Any] = {}
    try:
        if args.phase in ("parents", "all"):
            summary["parents"] = process_parents(args.source, args.target, run_id)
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


if __name__ == "__main__":
    sys.exit(main())
