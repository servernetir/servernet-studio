# Hosted maintenance deployment

`deploy_hosted_maintenance.py` deploys only the eight formatting-only customer-service files in `hosted-maintenance-20261202.json`, pinned to published Studio source `3b66d023b91195f294c24eb151090c7c8d95c4e9`.

This is the separate Python Passenger service. The shared Laravel web-release operator has no Studio profile; its profiles and authorization checks are not modified or bypassed. The owner explicitly authorized this Studio installation through the exact-command Infrastructure channel. Install this reviewed tool and manifest privately with pinned SHA-256 checks before running it.

The command accepts `prepare`, `apply`, `verify` and `rollback`. It verifies the registered application, original host wrapper, file preimages and pinned candidate bytes. Both existing core/Studio release locks are held. AST equivalence is required for every installed Python file. Backups and configuration copies stay private on the host. Only the corresponding-source URL changes in configuration; application settings, credentials and database are otherwise preserved.

Each apply has a durable intent. An existing intent or stage stops replay and requires reconciliation. An ordinary install failure restores only its own unchanged postimages. Explicit rollback refuses newer file/config changes. Only the registered Studio application's Passenger restart marker is touched; the local engine, Laravel files, desktop packages, dependencies and shared caches are not installed or reset.

`installed_pending_http_acceptance` is not a completed release. Verify public health, the exact new source link, the customer UI and required static assets before recording production acceptance. The private deployment receipt and current release report hold the observed result. A failure during acceptance requires scoped rollback and renewed acceptance.

Tests: `python -m pytest -c servernet/pytest.ini servernet/tests -q`. The deployment cases use disposable files only and cover install/rollback, semantic and digest rejection, staging/backup/config/live conflicts, interrupted-attempt replay refusal, partial-write recovery and preservation of later changes.
