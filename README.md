# ♻️ NZC EPR Central

> **A comprehensive Extended Producer Responsibility (EPR) compliance management accelerator for Salesforce Net Zero Cloud — featuring fee schedule tracking, applied fee calculations, product packaging traceability, interactive analytics dashboards, and a guided producer report preparation wizard.**

[![Salesforce](https://img.shields.io/badge/Salesforce-00A1E0?style=for-the-badge&logo=salesforce&logoColor=white)](https://salesforce.com)
[![Net Zero Cloud](https://img.shields.io/badge/Net_Zero_Cloud-FFB000?style=for-the-badge&logo=salesforce&logoColor=white)](https://help.salesforce.com/s/articleView?id=sf.net_zero_cloud_intro.htm)
[![Lightning](https://img.shields.io/badge/Lightning-1798C1?style=for-the-badge&logo=salesforce&logoColor=white)](https://developer.salesforce.com/docs/platform/lwc/guide)
[![CRM Analytics](https://img.shields.io/badge/CRM_Analytics-032D60?style=for-the-badge&logo=salesforce&logoColor=white)](https://help.salesforce.com/s/articleView?id=sf.bi_overview.htm)

## 🚀 Quick Deploy

<div align="center">

[![Deploy Baseline](https://img.shields.io/badge/Deploy%20Baseline-00A1E0?style=for-the-badge&logo=salesforce&logoColor=white)](https://githubsfdeploy.herokuapp.com?owner=salesforce-misc&repo=NZC-EPR-Central&ref=deploy-baseline)
[![Deploy Analytics Add--on](https://img.shields.io/badge/Deploy%20Analytics%20Add--on-032D60?style=for-the-badge&logo=salesforce&logoColor=white)](https://githubsfdeploy.herokuapp.com?owner=salesforce-misc&repo=NZC-EPR-Central&ref=deploy-analytics)
[![Deploy Industries Add--on](https://img.shields.io/badge/Deploy%20Industries%20Add--on-FFB000?style=for-the-badge&logo=salesforce&logoColor=white)](https://githubsfdeploy.herokuapp.com?owner=salesforce-misc&repo=NZC-EPR-Central&ref=deploy-industries)

**One-click deployment to your Salesforce org (tiered)**

> **Prerequisite labels:** Baseline = minimal Salesforce prerequisites, Analytics Add-on = CRM Analytics required, Industries Add-on = Net Zero/Industries metadata required.

</div>

---

## ✨ Features

### 💰 **EPR Fee Management**

- **Fee Schedule Tracking**: Manage EPR fee rates by state, year, material class, and covered material type with LOW and HIGH rate tiers
- **Applied Fee Calculations**: Automatically calculate applied fees per order product using formula fields linked to fee schedules
- **Multi-State Support**: Pre-configured for Oregon, California, and Colorado EPR programs with year-by-year rate schedules (2025–2029)

### 📦 **Product Packaging Traceability**

- **Packaging Records**: Track primary, secondary, and tertiary packaging materials per order product
- **Supplier Linkage**: Associate packaging with specific suppliers for ESG and compliance reporting
- **Consumption Tracking**: Record material consumption in pounds or kilograms

### 📊 **Interactive Analytics**

- **EPR Fee Forecast Dashboard**: Multi-page CRM Analytics dashboard with desktop and mobile layouts
- **Rich Visualizations**: Bubble maps, Sankey diagrams, stack pyramids, line charts, pie/donut charts, gauge charts, and data tables
- **What-If Adjustments**: Six material-category sliders (-100% to +100%) for scenario modeling across Glass & Ceramics, Metals, Paper/Fiber, Printing & Writing Paper, Plastics, and Wood & Organic Materials
- **Program Fee Savings**: Visualize fee reductions from enrolled programs

### 📋 **Guided Compliance Wizard**

- **Oregon EPR Report Preparation**: 13-screen guided flow covering associated producers, subsidiaries, brands, methodology selection, low-volume eligibility, and supplied weights
- **Flow-Embedded Task Page**: Launch the wizard directly from Task records for streamlined compliance workflows

---

## 🚀 Getting Started

### 📋 Prerequisites

Before you begin, ensure you have the following:

- ✅ **Git** installed on your local machine (for CLI deployment)
- ✅ **Salesforce CLI** v2+ (latest version recommended)
- ✅ **Salesforce user** with System Administrator or deployment permissions
- ✅ **Active Salesforce org** (Sandbox or Developer Edition)

#### Prerequisite Matrix by Deployment Tier

| Tier              | Required                                                                                 |
| ----------------- | ---------------------------------------------------------------------------------------- |
| Baseline          | Lightning Experience, metadata deploy permissions                                        |
| Analytics Add-on  | Everything in Baseline + CRM Analytics enabled                                           |
| Industries Add-on | Everything in Baseline + Net Zero/Industries components and dependent objects/list views |

### 🔧 Installation

Choose your preferred deployment method:

#### 🎯 Option 1: One-Click GitHub Deploy _(Recommended)_

Use the tiered buttons above:

1. **Deploy Baseline** (recommended first)
2. **Deploy Analytics Add-on** (if CRM Analytics is enabled)
3. **Deploy Industries Add-on** (if Net Zero/Industries dependencies are present)

These buttons are branch-based:

- `deploy-baseline`
- `deploy-analytics`
- `deploy-industries`

#### 📦 Option 2: Workbench Deployment

For environments where GitHub access is restricted:

1. **Download** the pre-built deployment package:
   - Direct download: [NZC-EPR-Central-Deploy.zip](./NZC-EPR-Central-Deploy.zip)
   - Or download from the [GitHub Releases](https://github.com/salesforce-misc/NZC-EPR-Central/releases) tab
2. **Navigate** to [Salesforce Workbench](https://workbench.developerforce.com/login.php)
3. **Login** to your target org
4. **Go to** Migration → Deploy
5. **Upload** the zip file and deploy

**Alternative Tools:** You can also deploy using [Salesforce Inspector](https://chrome.google.com/webstore/detail/salesforce-inspector/aodjmnfhjibkcdimpodiifdjnnncaafh) or the [Ant Migration Tool](https://developer.salesforce.com/docs/atlas.en-us.daas.meta/daas/forcemigrationtool_install.htm).

#### 🛠️ Option 3: Salesforce CLI Deployment

For developers who prefer command-line tools:

##### 3.1 Clone the Repository

```bash
git clone https://github.com/salesforce-misc/NZC-EPR-Central.git
cd NZC-EPR-Central
```

##### 3.2 Install Dependencies

```bash
npm install
```

##### 3.3 Authorize Your Org

```bash
# For sandbox/production orgs
sf org login web --set-default --alias MyOrg --instance-url https://test.salesforce.com

# For developer orgs
sf org login web --set-default --alias MyOrg
```

##### 3.4 Deploy by Tier

```bash
# Baseline (works in most orgs)
./scripts/deploy/deploy-baseline.sh MyOrg

# Optional: analytics package
./scripts/deploy/deploy-optional.sh MyOrg analytics

# Optional: industries package
./scripts/deploy/deploy-optional.sh MyOrg industries

# Optional: deploy both optional tiers
./scripts/deploy/deploy-optional.sh MyOrg all
```

You can also deploy directly with manifests:

```bash
sf project deploy start --target-org MyOrg --manifest manifest/package-baseline.xml
sf project deploy start --target-org MyOrg --manifest manifest/package-analytics.xml
sf project deploy start --target-org MyOrg --manifest manifest/package-industries.xml
```

**Note:** This accelerator is compatible with CI/CD tools like Gearset, Copado, and Flosum.

#### ⚡ Post-Deployment Configuration

After deploying with any method above, complete these manual steps:

1. **Activate the EPR Central App**
   - Navigate to Setup → App Manager
   - Find **EPR Central** and verify it is active
   - Assign the app to appropriate user profiles

2. **Assign Custom Object Permissions**
   - Navigate to Setup → Profiles or Permission Sets
   - Grant Read/Create/Edit access to `EPR_Fee_Schedule__c`, `EPR_Applied_Fee__c`, and `Product_Packaging__c`
   - Ensure field-level security is configured for all custom fields

3. **Activate Lightning Record Pages**
   - Navigate to Setup → Lightning App Builder
   - Activate `Order_Product_Record_Page` for the OrderItem object
   - Activate `Task_Record_Page` for the Task object
   - Activate `Document_Clause_Record_Page` for the DocumentClause object

4. **Configure CRM Analytics** _(Analytics Add-on only)_
   - Open the **EPR** Analytics app and verify the dataset is accessible
   - Refresh the `Oregon_EPR_Forecasted_Fee_Program_Dataset` if needed
   - Confirm the **EPR Fee Forecast Dashboard** renders on the EPR Home page

5. **Load Fee Schedule Data**
   - Import EPR fee schedule records for your applicable states and years
   - Follow the [Usage instructions](#-usage) below to begin tracking applied fees

---

### 🧯 Deployment Troubleshooting

- **`WaveApplication ... no User named ... found`**  
  Remove org-specific sharing from wave app metadata (already done in this repo) and redeploy the Analytics add-on.
- **`Application 'EPR' does not exist` (Wave dashboard/dataset/content asset)**  
  Deploy baseline first, then deploy `manifest/package-analytics.xml`.
- **`Error retrieving filter [EPR_Programs]` or `[Oregon_Orders]`**  
  Deploy Industries add-on only in orgs where those objects/list views are available, or use baseline only.
- **`Could not find related list [Generated_Waste__r] for entity [OrderItem]`**  
  Deploy Industries add-on metadata (`GeneratedWaste` relationship) before pages that reference it.
- **`EPR_Home does not exist or is not a valid override for action Tab`**  
  Baseline app intentionally removes the home override to keep deployment generic.

---

## 🎯 Usage

### 💰 **Managing EPR Fee Schedules**

1. **Navigate** to the **EPR Fee Schedule** tab in the EPR Central app
2. **Create** fee schedule records for each state, year, and material combination
3. **Enter** LOW and HIGH fee rates (base, SIM portion, disposal portion, total) in cents per pound
4. **Review** fee schedules using the EPR Home page dashboard filters

### 📦 **Tracking Product Packaging**

1. **Open** an Order Product record from the **Order** tab
2. **Navigate** to the **Packaging** related list on the Order Product page
3. **Create** Product Packaging records specifying material, type (Primary/Secondary/Tertiary), supplier, and consumption
4. **Link** packaging materials to Product2 records and Supplier records for full traceability

### 📊 **Using the Analytics Dashboard**

1. **Open** the **EPR Central** app and land on the EPR Home page
2. **Interact** with the EPR Fee Forecast Dashboard embedded at the top
3. **Filter** by State, Year, Material Class, Covered Material Type, Product, or Program
4. **Adjust** the material-category sliders to model what-if scenarios for fee projections
5. **Review** Fee Savings by Program and Estimated High/Low End Fees visualizations

### 📋 **Running the Oregon EPR Wizard**

1. **Create** or **open** a Task record related to EPR reporting
2. **Click** the **EPR Wizard** tab on the Task record page
3. **Follow** the 13-screen guided flow: About → Instructions → Questions → Associated Producers → Subsidiaries → Brands → Methodology → Low Volume Eligibility → Supplied Weights → Finish
4. **Complete** all required fields and submit the report preparation

---

## 🏗️ Technical Architecture

This accelerator contains the following metadata:

- **3 Custom Objects** (`EPR_Fee_Schedule__c`, `EPR_Applied_Fee__c`, `Product_Packaging__c`)
- **1 Screen Flow** (`Oregon_EPR_Producer_Report_Preparation_Wizard`)
- **1 Lightning Console App** (`EPR_Central`)
- **6 FlexiPages** (`EPR_Home`, `EPR_Central_UtilityBar`, `Order_Product_Record_Page`, `Task_Record_Page`, `Document_Clauses`, `Document_Clause_Record_Page`)
- **3 Page Layouts** (EPR Fee Schedule, EPR Applied Fee, Product Packaging)
- **3 Custom Tabs** (EPR Fee Schedule, EPR Applied Fee, Product Packaging)
- **1 CRM Analytics App** (`EPR`)
- **1 CRM Analytics Dashboard** (`EPR_Fee_Forecast_Dashboard`)
- **1 CRM Analytics Dataset** (`Oregon_EPR_Forecasted_Fee_Program_Dataset`)
- **2 Content Assets** (NZC logos)

### Architecture Diagram

```mermaid
graph TB
    A[EPR Central Console App] --> B[EPR Home Page]
    A --> C[Order Product Record Page]
    A --> D[Task Record Page]
    B --> E[CRM Analytics Dashboard]
    B --> F[Fee Schedules / Orders / Programs]
    C --> G[EPR Applied Fees]
    C --> H[Product Packaging]
    C --> I[Generated Waste]
    D --> J[Oregon EPR Wizard Flow]
    G --> K[EPR Fee Schedule]
    H --> L[Product2 / Supplier]
    E --> M[Oregon EPR Dataset]
```

### 🧩 **Key Components**

| Component                                       | Description                                                                                      |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `EPR_Fee_Schedule__c`                           | Stores fee rate schedules by state, year, and material with LOW/HIGH rate tiers                  |
| `EPR_Applied_Fee__c`                            | Calculates applied fees per order product via formula fields linked to fee schedules             |
| `Product_Packaging__c`                          | Tracks packaging materials, types, suppliers, and consumption per order product                  |
| `Oregon_EPR_Producer_Report_Preparation_Wizard` | 13-screen guided flow for Oregon EPR producer report preparation                                 |
| `EPR_Fee_Forecast_Dashboard`                    | Interactive CRM Analytics dashboard with filters, visualizations, and what-if adjustment sliders |
| `EPR_Home`                                      | Lightning home page with embedded dashboard, tasks, and tabbed object lists                      |

---

## 🤝 Contributing

We welcome contributions to improve NZC EPR Central! Please follow these steps:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/amazing-feature`)
3. **Commit** your changes (`git commit -m 'Add amazing feature'`)
4. **Push** to the branch (`git push origin feature/amazing-feature`)
5. **Open** a Pull Request

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

### 📝 **Development Guidelines**

- Follow [Salesforce coding standards](https://developer.salesforce.com/docs/atlas.en-us.apexcode.meta/apexcode/apex_classes_best_practices.htm) and [fflib Apex Enterprise Patterns](https://github.com/apex-enterprise-patterns)
- Include comprehensive test coverage (>75%, target ≥85%)
- Update documentation for new features
- Test thoroughly in multiple org types
- Run `npm run lint` and `npm run prettier` before committing (enforced via pre-commit hooks)

---

## 📄 License

This project is licensed under the **Apache License 2.0** - see the [LICENSE.txt](LICENSE.txt) file for details.

---

## 🐛 How to Report Bugs

Found a bug or have a feature request? Please report it via [GitHub Issues](https://github.com/salesforce-misc/NZC-EPR-Central/issues).

When reporting bugs, please include:

- Steps to reproduce the issue
- Expected vs. actual behavior
- Salesforce org version and edition
- Screenshots or error messages (if applicable)

## 🆘 Support

- 📚 **Documentation**: Check our [Wiki](https://github.com/salesforce-misc/NZC-EPR-Central/wiki) for detailed guides
- 🐛 **Issues**: Report bugs via [GitHub Issues](https://github.com/salesforce-misc/NZC-EPR-Central/issues)
- 💬 **Discussions**: Join the conversation in [GitHub Discussions](https://github.com/salesforce-misc/NZC-EPR-Central/discussions)
- 📧 **Contact**: Reach out to the maintainers for enterprise support

## ⚠️ Disclaimer

**This accelerator is open-source, not an official Salesforce product, and is community-supported.** Salesforce does not provide official support for this accelerator. Use at your own risk and test thoroughly in a sandbox environment before deploying to production.

---

<div align="center">

**Made with ❤️ for the Salesforce Community**

⭐ **Star this repo** if you find it helpful!

</div>
