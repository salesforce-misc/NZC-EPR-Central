# Deployment Summary — `erm-epr-nzc`

- **Date:** 2026-04-29
- **Source repo:** [`salesforce-misc/NZC-EPR-Central`](https://github.com/salesforce-misc/NZC-EPR-Central)
- **Source branch:** `deploy/erm-epr-nzc` (off `main` @ `3a17a31`)
- **Target org alias:** `erm-epr-nzc`
- **Target org instance:** `https://erm-nzc-epr2.my.salesforce.com`
- **Target user:** `carlos@erm.demo`
- **Org Id:** `00Dd3000006a5NVEAY`
- **Org name:** `erm-nzc-epr`
- **API version:** v66.0 (SOAP), metadata authored at v65.0

## Result

| Tier              | Manifest                                                                | Status                         | Components | Deploy ID                                                                         |
| ----------------- | ----------------------------------------------------------------------- | ------------------------------ | ---------- | --------------------------------------------------------------------------------- |
| Baseline          | [`manifest/package-baseline.xml`](../manifest/package-baseline.xml)     | Succeeded                      | 45/45      | `0Afd3000003HZdxCAG`                                                              |
| Analytics Add-on  | [`manifest/package-analytics.xml`](../manifest/package-analytics.xml)   | Succeeded after PSL assignment | 4/4        | `0Afd3000003HhV3CAK` (prior failures: `0Afd3000003HZfZCAW`, `0Afd3000003HhObCAK`) |
| Industries Add-on | [`manifest/package-industries.xml`](../manifest/package-industries.xml) | Succeeded                      | 4/4        | `0Afd3000003HZinCAG`                                                              |

## Baseline (45 components, all green)

- Custom objects: `EPR_Applied_Fee__c`, `EPR_Fee_Schedule__c`, `Product_Packaging__c` (with all custom fields and `All` list views).
- Custom tabs for the three custom objects.
- Layouts for the three custom objects.
- Flow: `Oregon_EPR_Producer_Report_Preparation_Wizard` (verified `Active` post-deploy).
- Custom application: `EPR_Central` (this was the only "Changed" item — others were already present in the org and reported "Unchanged").
- FlexiPages: `Task_Record_Page`, `Order_Product_Record_Page`, `EPR_Central_UtilityBar`.
- Content asset: `NZC_Logo1`.

Tooling API verification:

```
DeveloperName     | Status
------------------+--------
EPR_Applied_Fee   | present
EPR_Fee_Schedule  | present
Product_Packaging | present

Flow: Oregon EPR Producer Report Preparation Wizard => Active
```

## Analytics add-on — two fixes required

### Failure 1: deploy rejected with "Not available for deploy for this organization"

```
WaveApplication EPR                                       => Not available for deploy for this organization
WaveDashboard   EPR_Fee_Forecast_Dashboard                => Not available for deploy for this organization
WaveDataset     Oregon_EPR_Forecasted_Fee_Program_Dataset => Not available for deploy for this organization
```

CRM Analytics **is** licensed in this org (`CRM Analytics Plus` Active 142/5; `CRM Analytics for Net Zero Cloud` Active 30/3). The deploying user `carlos@erm.demo`, however, had **no** CRM Analytics PSL or admin permission set assigned, so the metadata API rejected all `Wave*` deploys with this misleading error.

**Fix 1 (provisioning, no code change):** assigned to user `005d3000002xr3IAAQ`:

| Type                         | Name                                                          | Record Id            |
| ---------------------------- | ------------------------------------------------------------- | -------------------- |
| `PermissionSetLicenseAssign` | `EinsteinAnalyticsPlusPsl` (CRM Analytics Plus)               | `2LAd3000000XeI1GAK` |
| `PermissionSetAssignment`    | `EinsteinAnalyticsPlusAdmin` (CRM Analytics Plus Admin)       | `0Pad3000005OmFCCA0` |
| `PermissionSetLicenseAssign` | `TCRMforSustainabilityPsl` (CRM Analytics for Net Zero Cloud) | `2LAd3000000XeJdGAK` |

After this, deploy ID `0Afd3000003HhV3CAK` succeeded with 4/4 components:

- `WaveApplication: EPR` (Changed)
- `WaveDashboard: EPR_Fee_Forecast_Dashboard` (Unchanged)
- `WaveDataset: Oregon_EPR_Forecasted_Fee_Program_Dataset` (Unchanged)
- `ContentAsset: NZC_Logopng1` (Unchanged)

### Failure 2: dashboard runtime error "Xmd [Main, en_US] not found"

```
Xmd [Main, en_US] not found for Dataset 0Fbd3000000tMBBCA2.
Please run the dataset's dataflow and then try opening the dashboard again
```

**Root cause:** [`force-app/main/default/wave/Oregon_EPR_Forecasted_Fee_Program_Dataset.wds-meta.xml`](../force-app/main/default/wave/Oregon_EPR_Forecasted_Fee_Program_Dataset.wds-meta.xml) is a 6-line stub (only `application` / `masterLabel` / `type`). It ships **no XMD, no schema, no recipe, no seed data**. CRM Analytics generates a dataset's XMD only after the **first data load**. Wave REST confirmed `versionCount=0` and `xmds/main` returned `NOT_FOUND` before the fix.

**Fix 2 (Wave External Data API, no repo change):** uploaded a 1-row seed CSV that defines the 15 fields the dashboard references — 8 dimensions (`State`, `Year`, `Material_Class`, `Covered_Material_Type`, `Product_Name`, `Program_Name`, `Accepted_PRO_RAL`, `Accepted_USCL_or_LG_Depot`) and 7 measures (`Estimated_High_End_Fee`, `Estimated_Low_End_Fee`, `Pounds_Sold_lbs`, `Adjusted_High_End_Fee`, `Adjusted_Low_End_Fee`, `High_Fee_Rate_lb`, `Low_Fee_Rate_lb`).

Job `06Vd3000000YJTFEA4` (`InsightsExternalData`, `Operation: Overwrite`) completed in ~10 s. Resulting state:

- `versionCount`: `0` → `1` (`currentVersionId = 0Fcd3000001HJthCAG`).
- `dataRefreshDate`: `2026-04-07T02:34:52Z` → `2026-04-29T22:22:50Z`.
- System XMD auto-generated with 8 dimensions / 7 measures.
- Dashboard now renders without the red "Xmd not found" banner.

> **Note:** the seed row contains placeholder zeros, so visualizations will be sparse until real data is loaded. Replace by either (a) loading `EPR_Fee_Schedule__c` / `Order` / `Program` records and creating a recipe, or (b) re-running the same Wave External Data upload with a populated CSV (the `Operation: Overwrite` job will replace the seed row).

## Industries add-on — fix required

### Failure (first attempt)

```
FlexiPage Document_Clause_Record_Page => The object type you specified DocumentClause is invalid.
```

The standard `DocumentClause` object is part of the Salesforce Industries / Manufacturing Cloud / Loyalty Management feature set and is **not available in this org**. Because the metadata API treats a manifest as all-or-nothing, this single failure rolled back the other four industries components.

### Fix applied (this branch)

Removed `Document_Clause_Record_Page` from the FlexiPage `members` list in [`manifest/package-industries.xml`](../manifest/package-industries.xml). The flexipage source file (`force-app/main/default/flexipages/Document_Clause_Record_Page.flexipage-meta.xml`) is **still present** in the repo for orgs that have the `DocumentClause` object — only the manifest was scoped down.

Diff (manifest only):

```diff
-    <types>
-        <members>EPR_Home</members>
-        <members>Document_Clause_Record_Page</members>
-        <name>FlexiPage</name>
-    </types>
+    <types>
+        <members>EPR_Home</members>
+        <name>FlexiPage</name>
+    </types>
```

### Successful redeploy (4/4 components)

- Custom field: `GeneratedWaste.Order_Product__c`
- FlexiPage: `EPR_Home`
- ListView: `Order.Oregon_Orders`
- ListView: `Program.EPR_Programs`

All reported `Unchanged`, meaning the metadata was already in the org from a prior deploy / our redeploy is idempotent.

## Branch / commits

- Working branch: `deploy/erm-epr-nzc` (off the squashed migration commit on `main`).
- Pending commit: `manifest/package-industries.xml` (the fix above). Not yet pushed to `salesforce-misc`.
- Backup branch: `backup/pre-migrate` retains the pre-squash history.

## Permission set: `EPR_Central_User`

End users on this org couldn't see the EPR tabs after the baseline deploy because no permission set was bundled. Created [`force-app/main/default/permissionsets/EPR_Central_User.permissionset-meta.xml`](../force-app/main/default/permissionsets/EPR_Central_User.permissionset-meta.xml) and added it to [`manifest/package-baseline.xml`](../manifest/package-baseline.xml) so future deploys include it automatically.

The permset grants:

- **App visibility**: `EPR_Central` console app.
- **Tab visibility**: `EPR_Applied_Fee__c`, `EPR_Fee_Schedule__c`, `Product_Packaging__c`.
- **Object CRUD** (Read/Create/Edit/Delete) on the three custom objects.
- **Field-level security** for all 27 deployable custom fields (formula fields are read-only; the `EPR_Fee_Schedule__c` master-detail field on `EPR_Applied_Fee__c` is excluded because master-detail FLS is dictated by the parent record's permissions).

Deploy `0Afd3000003HiULCA0` — Created. Assigned to `carlos@erm.demo`. Other users get tabs by assigning this permset (Setup → Permission Sets → EPR Central User → Manage Assignments).

## Post-deployment manual steps (per [`README.md`](../README.md))

1. **Activate the EPR Central app** — Setup → App Manager → confirm `EPR_Central` is active and assigned.
2. **Assign `EPR_Central_User` permset** to anyone who needs the EPR tabs / object access (already done for `carlos@erm.demo`).
3. **Activate Lightning record pages** — `Order_Product_Record_Page` (OrderItem) and `Task_Record_Page` (Task). Skip `Document_Clause_Record_Page` (DocumentClause object unavailable in this org).
4. **Load fee schedule data** — import EPR fee schedule records for the relevant states/years.
5. **CRM Analytics**: deploy completed. In Analytics Studio, refresh `Oregon_EPR_Forecasted_Fee_Program_Dataset` and confirm the **EPR Fee Forecast Dashboard** renders. If other users need the dashboard, assign them the `CRM Analytics Plus` PSL plus an analytics permset (e.g., `CRM Analytics Plus Admin` or a more scoped permset for end users).

## Reproduce

```bash
sf project deploy start --target-org erm-epr-nzc --manifest manifest/package-baseline.xml
sf project deploy start --target-org erm-epr-nzc --manifest manifest/package-industries.xml
# Analytics tier (deploying user must have CRM Analytics Plus PSL +
# CRM Analytics Plus Admin permset, or equivalent "Manage CRM Analytics" rights):
sf project deploy start --target-org erm-epr-nzc --manifest manifest/package-analytics.xml
```

## Data migration from `EPRCentral`

A SQLite-backed Python tool under [`scripts/data-migration/`](../scripts/data-migration/README.md) copies EPR data plus all standard-object parents from `EPRCentral` to `erm-epr-nzc`. Three phases &mdash; `parents`, `extract`, `load` &mdash; persist their state in `migration.db` so each phase can be retried independently.

```bash
cd scripts/data-migration
python3 migrate.py all --source EPRCentral --target erm-epr-nzc
```

**Final result:**

| Object                 | Source | Target migrated | Notes                                                                                                     |
| ---------------------- | ------ | --------------- | --------------------------------------------------------------------------------------------------------- |
| `Account`              | 277    | 277             | 275 matched by `Name`, 2 created (`Customer`, `Pallet Wrap Partners, inc`)                                |
| `Pricebook2`           | 10     | 10              | matched by `Name`                                                                                         |
| `Product2`             | 146    | 146             | 59 matched, 87 created                                                                                    |
| `PricebookEntry`       | 282    | 282             | matched by `(Pricebook2Id, Product2Id)`                                                                   |
| `Order`                | 67     | 67              | 17 activations re-applied (`Draft` &rarr; `Activated`)                                                    |
| `OrderItem`            | 134    | 134             | 47 had null `PricebookEntryId` &mdash; auto-resolved to the standard pricebook entry for their `Product2` |
| `EPR_Fee_Schedule__c`  | 60     | 60              | all Oregon 2025 fee schedules                                                                             |
| `Product_Packaging__c` | 3      | 3               |                                                                                                           |
| `EPR_Applied_Fee__c`   | 60     | 60              |                                                                                                           |

**Idempotency.** Every record created in the target carries `External_ID__c = source.Id` (where the field exists). On rerun the script:

1. Looks for an existing target record by `External_ID__c == source.Id`.
2. Falls back to a composite natural key (`Name` for Account, `(Pricebook2Id, Product2Id)` for PricebookEntry, etc.).
3. Only creates if neither matches.

A subsequent `python3 migrate.py all` run produces **0 creates and 0 failures** on every object. Verified via `SELECT External_ID__c, COUNT(Id) FROM <obj> GROUP BY External_ID__c HAVING COUNT(Id) > 1` returning empty for `Account`, `Order`, `OrderItem`, and `Product2`.

**Order activation.** Salesforce locks `Order.Pricebook2Id` once OrderItems are attached, so the script always inserts Orders as `Draft`, then re-applies the original `Status` after the OrderItem phase. Activation failures (e.g. an Order with no items) are written to the `unresolved` table with the full Salesforce error message.
