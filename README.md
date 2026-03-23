# NZC-EPR-Central

Salesforce DX project for NZC EPR Central.

## Prerequisites

- [Salesforce CLI](https://developer.salesforce.com/tools/salesforcecli) (v2+)
- [Node.js](https://nodejs.org/) (LTS recommended)

## Getting Started

1. Clone the repository:

   ```bash
   git clone <your-repo-url>
   cd NZC-EPR-Central
   ```

2. Install dependencies:

   ```bash
   npm install
   ```

3. Authorize a Salesforce org:

   ```bash
   sf org login web --set-default --alias myorg
   ```

4. Push source to the org:

   ```bash
   sf project deploy start
   ```

## Project Structure

```
force-app/
  main/
    default/
      classes/       -- Apex classes
      triggers/      -- Apex triggers
      lwc/           -- Lightning Web Components
      aura/          -- Aura components
      objects/       -- Custom objects and fields
      layouts/       -- Page layouts
      permissionsets/-- Permission sets
      flexipages/    -- Lightning pages
      applications/  -- Custom applications
      tabs/          -- Custom tabs
config/
  project-scratch-def.json  -- Scratch org definition
scripts/
  apex/            -- Anonymous Apex scripts
  soql/            -- SOQL query scripts
```

## Development

- **Lint**: `npm run lint`
- **Test**: `npm run test`
- **Format**: `npm run prettier`

## Resources

- [Salesforce Extensions for VS Code](https://developer.salesforce.com/tools/vscode/)
- [Salesforce DX Developer Guide](https://developer.salesforce.com/docs/atlas.en-us.sfdx_dev.meta/sfdx_dev/sfdx_dev_intro.htm)
- [Salesforce CLI Command Reference](https://developer.salesforce.com/docs/atlas.en-us.sfdx_cli_reference.meta/sfdx_cli_reference/cli_reference.htm)
