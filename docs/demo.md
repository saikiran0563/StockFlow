# Local demo walkthrough

[Back to README](../README.md)

Use a fresh fictional demo database, not operational data. Start both services. Sign in with the local sample accounts documented in the README.

1. As sales, create a draft order for Apex Retail at Hyderabad Central with 7 USB-C docks.
2. Confirm the order: physical 70, reserved 7, available 63 on a fresh seed.
3. Attempt to confirm another order for more than 63 docks; expect HTTP 409 and unchanged draft state.
4. As warehouse, ship the first confirmed order: physical 63, reserved 0, available 63.
5. Confirm and cancel a separate order; inspect released reservations and the Stock ledger.
6. As manager, inspect Audit trail. As viewer, verify write controls are absent and export inventory CSV.
7. As admin, create a temporary non-admin staff account, test password change and sign-in, disable it, verify login fails, then reactivate it.

These actions change stock and order records. Use a disposable seed database for a repeatable demo.

## Screenshots

The [main-branch CI run](https://github.com/saikiran0563/StockFlow/actions/runs/48007554056) captured real dashboard and order screens with fictional data. [Screenshot capture and upload guide](screenshots/README.md).

## Suggested walkthrough recording

A short screen recording can show the dashboard, stock reservation, order shipment, viewer restrictions and Swagger documentation. Do not display real account credentials or personal data. No recording or live deployment is claimed.
