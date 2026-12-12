# Security policy

StockFlow is a local portfolio project, not a supported commercial service or a production-certified ERP.

## Reporting a vulnerability

Do not include exploitable details, live credentials, database URLs or personal data in public issues. If GitHub private vulnerability reporting is enabled, use the repository's Security tab. Otherwise use a non-sensitive issue to request a private reporting channel from the repository owner; do not post the vulnerability details publicly.

## Local demo and production boundary

The shared sample password and fictional seed records are intended only for local development. Production mode blocks the sample password, disables demo seeding and requires PostgreSQL and a persistent JWT signing secret. Production configuration alone does not guarantee secure deployment.

- Never commit .env files, real database credentials, access tokens or private keys.
- Use HTTPS, a fresh non-demo database, appropriate proxy configuration, backups and monitoring before public hosting.
- The built-in login throttle is per process; distributed deployments require shared or edge controls.
- Account recovery and refresh-token handling are not complete self-service workflows.
- Dependency audits are advisory and should be reviewed regularly.

See [setup notes](docs/setup.md) and [architecture](docs/architecture.md).
