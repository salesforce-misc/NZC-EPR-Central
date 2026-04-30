# EPR data migration

Local Python tool that copies the three EPR custom-object record sets
(`EPR_Fee_Schedule__c`, `Product_Packaging__c`, `EPR_Applied_Fee__c`) from a
source Salesforce org (e.g. `EPRCentral`) into the target org (`erm-epr-nzc`),
along with all the standard-object parents they depend on (`Account`,
`Pricebook2`, `Product2`, `PricebookEntry`, `Order`, `OrderItem`). SQLite is
used as intermediate storage so each phase can be inspected, tweaked and
re-run independently.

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

| Phase     | What it does                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `parents` | For every standard-object parent (`Account`, `Pricebook2`, `Product2`, `PricebookEntry`, `Order`, `OrderItem`): match an existing target record by `External_ID__c` (strongest signal) or a composite natural key, otherwise create a new target record with `External_ID__c=source.Id`. Patches `Order.Pricebook2Id` to the standard pricebook before `OrderItem` runs (Salesforce locks the pricebook once items are attached) and re-applies the original `Order.Status` after `OrderItem` is loaded. |
| `extract` | Pulls the EPR custom-object rows from the source org into per-object staging tables (`staging_<object>`).                                                                                                                                                                                                                                                                                                                                                                                                |
| `load`    | Inserts staged rows into the target via the REST Composite API in batches of 200. Lookup fields (`Order_Product__c`, `Packaging_Material__c`, `Supplier__c`, etc.) are rewritten using `id_mappings`. Rows whose parent could not be matched are skipped and logged in `unresolved`.                                                                                                                                                                                                                     |
| `all`     | Runs `parents` &rarr; `extract` &rarr; `load` in one invocation.                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| `match`   | Backwards-compatible alias for `parents`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `report`  | Prints a text summary of the SQLite contents.                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| `reset`   | Drops staging tables and clears `id_mappings` for the EPR custom objects and creatable parents (`Account`, `Product2`, `PricebookEntry`, `Order`, `OrderItem`). Use before a clean re-run.                                                                                                                                                                                                                                                                                                               |

## Dedup &amp; idempotency

For every record creation, the script:

1. Checks SQLite `id_mappings` first &mdash; if the source Id was mapped in a prior run, skip.
2. Looks up the target by `External_ID__c == source.Id`. The script writes this on every create that supports it; this is the strongest dedup signal and survives `migration.db` deletion.
3. Falls back to a composite natural key:

   | Object                 | Natural key                                                            |
   | ---------------------- | ---------------------------------------------------------------------- |
   | `Account`              | `Name`                                                                 |
   | `Pricebook2`           | `Name`                                                                 |
   | `Product2`             | `Name`, `ProductCode`                                                  |
   | `PricebookEntry`       | `Pricebook2Id`, `Product2Id` (Salesforce-enforced unique)              |
   | `Order`                | &mdash; (External_ID\_\_c only)                                        |
   | `OrderItem`            | `OrderId`, `PricebookEntryId`, `Quantity`, `UnitPrice`                 |
   | `EPR_Fee_Schedule__c`  | `State__c`, `Year__c`, `Material_Class__c`, `Covered_Material_Type__c` |
   | `Product_Packaging__c` | `Order_Product__c`, `Packaging_Material__c`, `Supplier__c`             |
   | `EPR_Applied_Fee__c`   | `EPR_Fee_Schedule__c`, `Order_Product__c`                              |

After the strongest signal succeeds, the script never creates a new record. Reruns of `parents`, `load`, or `all` produce 0 creates.

## Usage

```bash
cd scripts/data-migration

# One-shot:
python3 migrate.py all --source EPRCentral --target erm-epr-nzc

# Or run each phase individually:
python3 migrate.py parents --source EPRCentral --target erm-epr-nzc
python3 migrate.py extract --source EPRCentral --target erm-epr-nzc
python3 migrate.py load    --source EPRCentral --target erm-epr-nzc

# Inspect intermediate state:
python3 migrate.py report

# Start over (drops mappings + staging for EPR + creatable parents):
python3 migrate.py reset
```

## Order activation

`Order` records cannot accept `OrderItem` children unless their `Status`
category is "Draft", so the script always inserts new Orders as `Draft`.
After the `OrderItem` phase completes, the script re-applies the original
source `Status` (e.g. `Activated`) via a bulk PATCH. Activations that fail
(usually because an Order has no products) are recorded in the `unresolved`
table with the Salesforce error.

If a previous run left an Order in `Draft` state, a subsequent `parents`
run will detect the mismatch (`source.Status != target.Status`) and re-queue
it for activation.

## OrderItem &lsquo;orphan&rsquo; fixup

Some source `OrderItem` rows carry only `Product2Id` (no `PricebookEntryId`)
and live under Orders with `Pricebook2Id = null`. The script handles this
automatically:

1. After `Order` processing, every mapped Order with `Pricebook2Id = null`
   is patched to use the target's standard pricebook.
2. During `OrderItem` processing, any source row with a null
   `PricebookEntryId` is mapped to the target's standard `PricebookEntry`
   for the same `Product2`. If no entry exists yet, the script creates one
   automatically.

## Migration result against `EPRCentral` &rarr; `erm-epr-nzc`

| Object                 | Source | Target migrated | Notes                                                                      |
| ---------------------- | ------ | --------------- | -------------------------------------------------------------------------- |
| `Account`              | 277    | 277             | 275 matched by `Name`, 2 created (`Customer`, `Pallet Wrap Partners, inc`) |
| `Pricebook2`           | 10     | 10              | All matched by `Name`                                                      |
| `Product2`             | 146    | 146             | 59 matched, 87 created                                                     |
| `PricebookEntry`       | 282    | 282             | All matched by composite key                                               |
| `Order`                | 67     | 67              | 17 activations re-applied (`Draft` &rarr; `Activated`)                     |
| `OrderItem`            | 134    | 134             | 47 had null `PricebookEntryId` &mdash; resolved to standard PBE            |
| `EPR_Fee_Schedule__c`  | 60     | 60              |                                                                            |
| `Product_Packaging__c` | 3      | 3               |                                                                            |
| `EPR_Applied_Fee__c`   | 60     | 60              |                                                                            |

A subsequent `python3 migrate.py all` run produces 0 creates and 0 failures
on every object.

## Notes &amp; limitations

- **No deletes.** This tool only copies forward; it never modifies or removes
  pre-existing target records that don't carry an `External_ID__c` from the
  source.
- **Formula and master-detail handling.** `EPR_Applied_Fee__c` only writes
  the master-detail (`EPR_Fee_Schedule__c`) and lookup (`Order_Product__c`)
  fields; everything else on that object is formula-derived.
- **Custom Name fields.** All three EPR custom objects use AutoNumber names,
  so the script does not include `Name` in their payloads.
- **Logging.** Every invocation creates a row in `runs` with the JSON
  summary it printed, so the SQLite database doubles as an audit log.
