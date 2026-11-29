# Technical Troubleshooting Guide
**Document ID:** KB-DOC-007\
**Category:** Technical Troubleshooting\
**Classification:** SAMPLE / DEMO REFERENCE ONLY\
**Last Updated:** 2026-11-27\

## Common Issues and Resolution Procedures

### Issue 1: Authentication Error (HTTP 401 / 403 Access Denied)
- Symptom: Sync logs report access denied or expired token when connecting to AWS S3, GCP, or Azure.
- Resolution: Navigate to Dashboard > Integrations > Cloud Accounts. Re-authenticate OAuth credentials or regenerate IAM access keys with required read/write bucket permissions.

### Issue 2: File Conflict Resolution
- Symptom: Simultaneous modifications on two clouds generate a conflict flag.
- Resolution: CloudSync Pro uses deterministic timestamping. In conflict mode, the later file is preserved and the earlier revision is renamed with suffix `.conflict-[timestamp]` to prevent silent data loss.

### Issue 3: Network Timeout and Bandwidth Saturation
- Symptom: Large dataset transfers cause upload timeouts during peak business hours.
- Resolution: Enable "Bandwidth Throttling" under Settings > Transfer Rules. Allocate maximum 60% of network upload pipe between 9 AM and 5 PM.

### Issue 4: Local Sync Agent Disconnected
- Symptom: Local client icon displays offline amber status.
- Resolution: Verify local daemon is running via `systemctl status cloudsync` or Activity Monitor on macOS. Restart the daemon if necessary.
