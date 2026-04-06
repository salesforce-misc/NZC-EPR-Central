# Contributing to NZC EPR Central

Thank you for your interest in contributing to NZC EPR Central! We welcome contributions from the community and are grateful for any help you can provide.

## Code of Conduct

Participation in this project is governed by the [Salesforce Open Source Community Code of Conduct](CODE_OF_CONDUCT.md). By participating, you agree to uphold this code.

## How to Contribute

### Reporting Bugs

If you find a bug, please report it by [opening an issue](https://github.com/salesforce-misc/NZC-EPR-Central/issues/new) on GitHub. Include:

- A clear and descriptive title
- Steps to reproduce the issue
- Expected behavior vs. actual behavior
- Your Salesforce org edition and API version
- Screenshots or error messages (if applicable)

### Suggesting Features

Feature requests are welcome! Please [open an issue](https://github.com/salesforce-misc/NZC-EPR-Central/issues/new) and describe:

- The problem your feature would solve
- Your proposed solution
- Any alternatives you've considered

### Submitting Changes

1. **Fork** the repository
2. **Create** a feature branch from `main`:

```bash
git checkout -b feature/your-feature-name
```

3. **Make** your changes following the development guidelines below
4. **Test** your changes thoroughly in a Salesforce org
5. **Commit** your changes with a clear message:

```bash
git commit -m "Add: brief description of your change"
```

6. **Push** to your fork:

```bash
git push origin feature/your-feature-name
```

7. **Open** a Pull Request against the `main` branch

## Development Guidelines

### Salesforce Standards

- Follow [Salesforce Apex coding best practices](https://developer.salesforce.com/docs/atlas.en-us.apexcode.meta/apexcode/apex_classes_best_practices.htm)
- Use [fflib Apex Enterprise Patterns](https://github.com/apex-enterprise-patterns) (Selector / Service / Controller layering)
- Route all DML through `fflib_SObjectUnitOfWork`
- Use `inherited sharing` for Selectors, `with sharing` for Services and Controllers

### Code Quality

- Maintain test coverage of at least 75% (target 85%+)
- Use `fflib_ApexMocks` for unit tests with Arrange-Act-Assert structure
- Never use `@IsTest(SeeAllData=true)`
- No SOQL or DML inside loops
- No hard-coded record IDs

### Formatting

This project uses automated formatting via pre-commit hooks:

```bash
npm install          # Install dev dependencies (includes Husky, Prettier, ESLint)
npm run lint         # Run ESLint
npm run prettier     # Run Prettier
npm run test         # Run LWC Jest tests
```

Pre-commit hooks automatically run Prettier, ESLint, and Jest on staged files.

### Commit Messages

Use clear, descriptive commit messages:

- `Add: description` for new features
- `Fix: description` for bug fixes
- `Update: description` for enhancements
- `Refactor: description` for code restructuring
- `Docs: description` for documentation changes
- `Test: description` for test additions or fixes

## Pull Request Process

1. Ensure your PR description clearly explains the changes and their purpose
2. Link any related issues using `Closes #issue-number`
3. Verify all pre-commit checks pass
4. Request a review from a maintainer
5. Address any feedback promptly

## License

By contributing to this project, you agree that your contributions will be licensed under the [Apache License 2.0](LICENSE.txt).

## Questions?

If you have questions about contributing, please [open a discussion](https://github.com/salesforce-misc/NZC-EPR-Central/discussions) on GitHub.
