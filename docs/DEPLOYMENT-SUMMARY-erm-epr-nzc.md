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

## Analytics add-on — skipped

CRM Analytics is **not enabled** in this org. The first attempt failed with:

```
WaveApplication EPR                                       => Not available for deploy for this organization
WaveDashboard   EPR_Fee_Forecast_Dashboard                => Not available for deploy for this organization
WaveDataset     Oregon_EPR_Forecasted_Fee_Program_Dataset => Not available for deploy for this organization
```

This matches the documented prerequisite in [`README.md`](../README.md): _Analytics Add-on requires CRM Analytics enabled_. **No code change needed** — re-run the analytics manifest after CRM Analytics is enabled in the target org.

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

## Post-deployment manual steps (per [`README.md`](../README.md))

1. **Activate the EPR Central app** — Setup → App Manager → confirm `EPR_Central` is active and assigned.
2. **Custom object permissions** — grant Read/Create/Edit on `EPR_Fee_Schedule__c`, `EPR_Applied_Fee__c`, `Product_Packaging__c` and configure FLS.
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
