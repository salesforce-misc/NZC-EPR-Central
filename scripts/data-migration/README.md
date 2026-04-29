# EPR data migration

Local Python tool that copies the three EPR custom-object record sets
(`EPR_Fee_Schedule__c`, `Product_Packaging__c`, `EPR_Applied_Fee__c`) from a
source Salesforce org (e.g. `EPRCentral`) into the target org (`erm-epr-nzc`).
SQLite is used as intermediate storage so each phase can be inspected, tweaked
and re-run independently.

## Prerequisites

- Python 3.9+
- Salesforce CLI (`sf`) installed and both source/target orgs authenticated:

  ```bash
  sf org list
  ```

  Both orgs must show `Connected`. Aliases used here are `EPRCentral` (source)
  and `erm-epr-nzc` (target).

No `pip install` is required &mdash; the scripts only use the standard library.

## Files

- [`db.py`](db.py) &mdash; SQLite helpers (id mappings, staging, run history).
- [`sf.py`](sf.py) &mdash; tiny wrappers around `sf org display` and the REST
  Composite SObject Collections API. Token cached per run.
- [`migrate.py`](migrate.py) &mdash; orchestrator with subcommands.
- `migration.db` &mdash; auto-created SQLite database (gitignored).

## Phases

| Phase     | What it does                                                                                                                                                                                                                                                                         |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `match`   | Reads `Account`, `Product2`, `Order`, `OrderItem` from both orgs and writes a `(source_id → target_id)` table for every match found by natural key. Unmatched records are recorded in `unresolved`.                                                                                  |
| `extract` | Pulls the EPR custom-object rows from the source org into per-object staging tables (`staging_<object>`).                                                                                                                                                                            |
| `load`    | Inserts staged rows into the target via the REST Composite API in batches of 200. Lookup fields (`Order_Product__c`, `Packaging_Material__c`, `Supplier__c`, etc.) are rewritten using `id_mappings`. Rows whose parent could not be matched are skipped and logged in `unresolved`. |
| `all`     | Runs `match` &rarr; `extract` &rarr; `load` in one invocation.                                                                                                                                                                                                                       |
| `report`  | Prints a quick text summary of the SQLite contents.                                                                                                                                                                                                                                  |
| `reset`   | Drops staging tables and clears `id_mappings` for the EPR custom objects. Use before a clean re-run.                                                                                                                                                                                 |

## Usage

```bash
cd scripts/data-migration

# Resolve standard-object IDs and copy EPR data in one go:
python3 migrate.py all --source EPRCentral --target erm-epr-nzc

# Or run each phase individually:
python3 migrate.py match   --source EPRCentral --target erm-epr-nzc
python3 migrate.py extract --source EPRCentral --target erm-epr-nzc
python3 migrate.py load    --source EPRCentral --target erm-epr-nzc

# Inspect intermediate state:
python3 migrate.py report

# Start over for the EPR objects only:
python3 migrate.py reset
```

## Object configuration

Each EPR object has a small descriptor in [`migrate.py`](migrate.py) (`EPR_OBJECTS`)
that lists its writable fields, lookup relationships, and a natural key used
to detect rows that already exist in the target (so reruns are idempotent).

Standard-object parent matching is configured in `PARENT_OBJECTS` (also in
`migrate.py`):

| Object      | Natural key                                                                                     |
| ----------- | ----------------------------------------------------------------------------------------------- |
| `Account`   | `Name`                                                                                          |
| `Product2`  | `Name`, `ProductCode`                                                                           |
| `Order`     | `AccountId`, `EffectiveDate`, `Status` (after `AccountId` is rewritten via the Account mapping) |
| `OrderItem` | `OrderId`, `Product2Id`, `Quantity`, `UnitPrice` (after parent IDs are rewritten)               |

Tweak `key_fields` for any of these objects if your data has a better unique
identifier (for example a custom external-id field).

## Notes & limitations

- **Standard-object parents are matched, not created.** If `match` reports
  unmatched Accounts/Products/Orders/OrderItems, the dependent EPR rows that
  reference them are skipped during `load`. Use the `unresolved` table to
  review what's missing and decide whether to add records manually or extend
  the script to create parents.
- **Formula and master-detail handling.** `EPR_Applied_Fee__c` only writes the
  master-detail (`EPR_Fee_Schedule__c`) and lookup (`Order_Product__c`)
  fields; everything else on that object is formula-derived.
- **Custom Name fields.** All three EPR objects use AutoNumber names, so the
  script does not include `Name` in the payload.
- **Reruns.** `match` and `extract` are idempotent. `load` checks the natural
  key for `EPR_Fee_Schedule__c` before inserting, so reruns won't duplicate
  fee schedules. `Product_Packaging__c` and `EPR_Applied_Fee__c` have no
  natural key, so use `python3 migrate.py reset` followed by another run if
  you want a clean retry.
- **No deletes.** This tool only copies forward; it never modifies or removes
  existing target records.
- **Logging.** Every invocation creates a row in `runs` with the JSON summary
  it printed, so the SQLite database doubles as an audit log.
