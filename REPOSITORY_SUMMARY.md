# NZC-EPR-Central — Repository Summary

> LLM-optimized overview of the codebase structure, architecture, data model, and components.

## Project Overview

**NZC-EPR-Central** is a Salesforce DX project for managing **Extended Producer Responsibility (EPR)** compliance, initially focused on Oregon's EPR program. It runs on a **Net Zero Cloud**-enabled org and provides fee schedule management, applied fee tracking, product packaging traceability, interactive analytics dashboards, and a guided screen-flow wizard for producer report preparation.

**Stage:** Early — the data model, analytics, flows, and Lightning pages are in place. No custom Apex or LWC code has been written yet.

---

## Technology Stack

| Layer                  | Technology                                                           | Version / Details                                                |
| ---------------------- | -------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Platform               | Salesforce (SFDX source format)                                      | API v65.0, Developer Edition scratch org                         |
| App Framework          | Lightning Experience                                                 | Console-style navigation app                                     |
| Declarative Automation | Salesforce Flows                                                     | Screen Flow (wizard)                                             |
| Analytics              | CRM Analytics (Wave / Tableau CRM)                                   | Dashboard, dataset, app                                          |
| Industries Cloud       | Net Zero Cloud                                                       | Information Library (`runtime_industries_infolib`), Supplier ESG |
| UI Components          | LWC / Aura                                                           | Directories exist, no custom components yet                      |
| Backend                | Apex                                                                 | Directories exist, no classes or triggers yet                    |
| Dev Tooling            | Node.js, ESLint 9, Prettier 3, Husky 9, lint-staged, sfdx-lwc-jest 7 | Pre-commit hooks enforce formatting, linting, and tests          |
| Source API Version     | 65.0                                                                 | No namespace                                                     |

---

## Directory Structure

```
NZC-EPR-Central/
├── config/
│   └── project-scratch-def.json        # Scratch org definition (Developer Edition)
├── force-app/main/default/
│   ├── applications/                   # EPR Central Lightning console app
│   ├── aura/                           # (empty)
│   ├── classes/                        # (empty — Apex classes go here)
│   ├── contentassets/                  # NZC logos for branding
│   ├── flexipages/                     # Lightning record/home pages
│   ├── flows/                          # Screen flows (EPR wizard)
│   ├── layouts/                        # Page layouts for custom objects
│   ├── lwc/                            # (empty — LWC components go here)
│   ├── objects/                        # Custom objects & fields
│   ├── permissionsets/                 # (empty)
│   ├── staticresources/               # (empty)
│   ├── tabs/                           # Custom tabs
│   ├── triggers/                       # (empty — Apex triggers go here)
│   └── wave/                           # CRM Analytics assets
├── scripts/
│   ├── apex/hello.apex                 # Sample anonymous Apex
│   └── soql/account.soql              # Sample SOQL query
├── .husky/pre-commit                   # Git hook → lint-staged
├── eslint.config.js                    # ESLint flat config
├── jest.config.js                      # Jest config for LWC testing
├── package.json                        # NPM project (dev-deps only)
├── sfdx-project.json                   # SFDX project config
└── README.md                           # Getting-started guide
```

---

## Data Model & Object Relationships

### Custom Objects

#### EPR_Fee_Schedule\_\_c (EPR Fee Schedule)

- **Auto-number:** `EPR-{000000}`
- **Sharing:** ReadWrite
- **Purpose:** Fee rate schedules by state, year, and material type.

| Field                          | Type         | Notes                            |
| ------------------------------ | ------------ | -------------------------------- |
| Year\_\_c                      | Picklist     | 2025–2029                        |
| State\_\_c                     | Picklist     | California, Colorado, Oregon     |
| Material_Class\_\_c            | Text(255)    | Material classification          |
| Covered_Material_Type\_\_c     | Text(255)    | Covered material type            |
| Accepted_PRO_RAL\_\_c          | Picklist     | Yes / No / Not Applicable        |
| Accepted_USCL_or_LG_Depot\_\_c | Picklist     | Yes / No / Not Applicable        |
| LOW_Base_Fee_Rate_lb\_\_c      | Number(18,2) | LOW base fee rate (cents/lb)     |
| LOW_SIM_Portion_lb\_\_c        | Number(18,2) | LOW SIM portion (cents/lb)       |
| LOW_Disposal_Portion_lb\_\_c   | Number(18,2) | LOW disposal portion (cents/lb)  |
| LOW_Fee_Rate_lb\_\_c           | Number(18,2) | LOW total fee rate (cents/lb)    |
| HIGH_Base_Fee_Rate_lb\_\_c     | Number(18,2) | HIGH base fee rate (cents/lb)    |
| HIGH_SIM_Portion_lb\_\_c       | Number(18,2) | HIGH SIM portion (cents/lb)      |
| HIGH_Disposal_Portion_lb\_\_c  | Number(18,2) | HIGH disposal portion (cents/lb) |
| HIGH_Fee_Rate_lb\_\_c          | Number(18,2) | HIGH total fee rate (cents/lb)   |

#### EPR_Applied_Fee\_\_c (EPR Applied Fee)

- **Auto-number:** `EPRA-{0000000}`
- **Sharing:** ControlledByParent (child of EPR_Fee_Schedule\_\_c)
- **Purpose:** Calculated EPR fees applied to specific order products.

| Field                      | Type                                  | Notes                       |
| -------------------------- | ------------------------------------- | --------------------------- |
| EPR_Fee_Schedule\_\_c      | Master-Detail → EPR_Fee_Schedule\_\_c | Parent fee schedule         |
| Order_Product\_\_c         | Lookup → OrderItem                    | Related order product       |
| Quantity_lbs\_\_c          | Formula (Number)                      | `Order_Product__r.Quantity` |
| Material_Class\_\_c        | Formula (Text)                        | Inherited from fee schedule |
| Covered_Material_Type\_\_c | Formula (Text)                        | Inherited from fee schedule |
| LOW_Applied_Rate_Fee\_\_c  | Formula (Currency)                    | Quantity x LOW fee rate     |
| HIGH_Applied_Rate_Fee\_\_c | Formula (Currency)                    | Quantity x HIGH fee rate    |

#### Product_Packaging\_\_c (Product Packaging)

- **Auto-number:** `PACK-{0000000}`
- **Sharing:** ReadWrite
- **Purpose:** Packaging materials associated with order products.

| Field                   | Type               | Notes                          |
| ----------------------- | ------------------ | ------------------------------ |
| Order_Product\_\_c      | Lookup → OrderItem | Related order product          |
| Packaging_Material\_\_c | Lookup → Product2  | The packaging material         |
| Supplier\_\_c           | Lookup → Supplier  | Packaging supplier             |
| Packaging_Type\_\_c     | Picklist           | Primary / Secondary / Tertiary |
| Consumption_Unit\_\_c   | Picklist           | lb / kg                        |
| Units_Consumed\_\_c     | Number(18,2)       | Quantity consumed              |

### Relationship Diagram

```
Order (standard)
  └── OrderItem (standard Order Product)
        ├── EPR_Applied_Fee__c (Lookup) ──MD──▶ EPR_Fee_Schedule__c
        ├── Product_Packaging__c (Lookup)
        │     ├── → Product2 (Packaging Material)
        │     └── → Supplier (Packaging Supplier)
        ├── GeneratedWaste (related list)
        └── → Product2 (standard OrderItem.Product2Id)

EPR_Fee_Schedule__c
  └── EPR_Applied_Fee__c (Master-Detail child)

Standard objects referenced in flexipages:
  Program, ProgramInitiativeEnrl, ImpactRiskOpportunity,
  GeneratedWaste, DocumentClause, Task, Supplier
```

---

## Apex Classes

**None yet.** The `classes/` directory is empty. New classes should follow the fflib Enterprise Patterns defined in `.cursor/rules/Apex Rules.mdc` (Selector / Service / Controller layering, UnitOfWork for DML, dependency injection).

---

## LWC Components

**None yet.** The `lwc/` directory is empty.

---

## Flows

| Flow                                              | Type        | API Version |
| ------------------------------------------------- | ----------- | ----------- |
| **Oregon_EPR_Producer_Report_Preparation_Wizard** | Screen Flow | v64.0       |

**Screens (13):** About → Instructions → Questions → Associated Producers List → Associated Producers Questions → Subsidiaries → Brands → Methodology → Low Volume Eligibility → Low Volume Selection → Supplied Weights → Finish

**Data operations:** `Get_Accounts` (Account lookup), `Get_EPR_Applied_Fees` (EPR Applied Fee lookup)

---

## Lightning Application

| App             | Type                  | Navigation | Key Tabs                                                                                            |
| --------------- | --------------------- | ---------- | --------------------------------------------------------------------------------------------------- |
| **EPR Central** | Lightning Console App | Console    | Home, Order, Product, Task, Report, Dashboard, EPR Fee Schedule, EPR Applied Fee, Product Packaging |

Brand: NZC Logo, header `#0070D2`. Utility bar: `EPR_Central_UtilityBar` (empty).

---

## FlexiPages (Lightning Pages)

| Page                            | Type                         | Highlights                                                                                                                                                |
| ------------------------------- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **EPR_Home**                    | Home Page                    | Wave dashboard (EPR Fee Forecast), Today's Tasks, tabbed lists (Impacted Orders, Fee Schedules, Fee Reduction Programs, Information Library, Waste, IROs) |
| **Order_Product_Record_Page**   | Record Page (OrderItem)      | Product details, EPR Applied Fees, Generated Waste, Packaging, Program Enrollments, Supplier ESG                                                          |
| **Task_Record_Page**            | Record Page (Task)           | Detail tab, embedded EPR Wizard flow, Activity History                                                                                                    |
| **Document_Clauses**            | Record Page (DocumentClause) | List page with related lists                                                                                                                              |
| **Document_Clause_Record_Page** | Record Page (DocumentClause) | Information Library components (snippets, topics, sidebar, data links)                                                                                    |
| **EPR_Central_UtilityBar**      | Utility Bar                  | Empty                                                                                                                                                     |

---

## CRM Analytics (Wave)

| Asset                                         | Type             | Purpose                                                 |
| --------------------------------------------- | ---------------- | ------------------------------------------------------- |
| **EPR**                                       | Wave Application | Container for all EPR analytics                         |
| **EPR_Fee_Forecast_Dashboard**                | Dashboard        | Interactive fee forecasting (2 pages, desktop + mobile) |
| **Oregon_EPR_Forecasted_Fee_Program_Dataset** | Dataset          | Powers the dashboard                                    |

**Dashboard features:** State/Year/Material filters, bubble maps (Pounds Sold by State), Sankey diagrams (State → Material Class), stack pyramids (Fees by Material), line charts (Fee trends by Year), pie/donut charts (Fee Savings by Program), gauge charts, data tables, 6 material-category adjustment sliders (-100% to +100%).

---

## Layouts

| Layout                   | Object                 |
| ------------------------ | ---------------------- |
| EPR Fee Schedule Layout  | EPR_Fee_Schedule\_\_c  |
| EPR Applied Fee Layout   | EPR_Applied_Fee\_\_c   |
| Product Packaging Layout | Product_Packaging\_\_c |

---

## Custom Tabs

| Tab                    | Object            | Icon            |
| ---------------------- | ----------------- | --------------- |
| EPR_Fee_Schedule\_\_c  | EPR Fee Schedule  | Custom18 (Form) |
| EPR_Applied_Fee\_\_c   | EPR Applied Fee   | Custom59 (Can)  |
| Product_Packaging\_\_c | Product Packaging | Custom13 (Box)  |

---

## Content Assets

| Asset        | Description                   |
| ------------ | ----------------------------- |
| NZC_Logo1    | NZC Logo PNG (app branding)   |
| NZC_Logopng1 | NZC Logo PNG (Wave dashboard) |

---

## Not Yet Implemented

The following directories exist but are currently empty:

- `classes/` — Apex classes
- `triggers/` — Apex triggers
- `lwc/` — Lightning Web Components
- `aura/` — Aura components
- `permissionsets/` — Permission sets
- `staticresources/` — Static resources
- Custom Metadata Types — none
- Custom Labels — none
- CI/CD pipelines — none (local quality gates via Husky only)

---

## Dev Tooling & Quality Gates

| Tool                   | Purpose                                                                     |
| ---------------------- | --------------------------------------------------------------------------- |
| **Husky** (v9)         | Pre-commit Git hook runs `lint-staged`                                      |
| **lint-staged**        | Prettier on all source, ESLint on Aura/LWC JS, sfdx-lwc-jest on changed LWC |
| **ESLint** (v9)        | Flat config for Aura + LWC + Jest                                           |
| **Prettier** (v3)      | Apex + XML plugins                                                          |
| **sfdx-lwc-jest** (v7) | LWC unit testing                                                            |

---

## Integration Points & External Dependencies

- **Standard Salesforce objects:** Order, OrderItem, Product2, Supplier, Task, Program, ProgramInitiativeEnrl, ImpactRiskOpportunity, GeneratedWaste, DocumentClause
- **Industries Cloud (Net Zero Cloud):** Information Library components, Supplier ESG details
- **CRM Analytics:** Wave dashboard embedded in EPR_Home flexipage
- **No external API integrations** detected

---

## Development Guidelines

- Follow **fflib Apex Enterprise Patterns** (Selector / Service / Controller layering) per `.cursor/rules/Apex Rules.mdc`
- All DML through `fflib_SObjectUnitOfWork`; no ad-hoc DML in triggers or controllers
- Selectors: `inherited sharing`; Services: `with sharing`; Controllers: `with sharing`
- Tests: `fflib_ApexMocks`, Arrange-Act-Assert, no `SeeAllData=true`, ≥85% coverage target
- Pre-commit hooks enforce formatting and linting automatically
