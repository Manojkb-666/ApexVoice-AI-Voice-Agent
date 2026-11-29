# Frequently Asked Questions (FAQ)
**Document ID:** KB-DOC-008\
**Category:** FAQs\
**Classification:** SAMPLE / DEMO REFERENCE ONLY\
**Last Updated:** 2026-11-27\

## General FAQs

### Q: Does CloudSync Pro delete files if they are deleted in the source cloud?
A: By default, two-way sync mirrors deletions only if "Mirror Deletions" is explicitly enabled in sync policies. In default safe mode, deletions are quarantined in a temporary staging trash bucket for 30 days.

### Q: Can multiple team members share the same CloudSync Pro account?
A: Starter plans support up to 3 team members. Pro plans include 10 seats with role-based access control (Admin, Operator, Read-Only). Enterprise plans offer unlimited seats with Single Sign-On (SAML/Okta).

### Q: Does CloudSync Pro inspect or read the contents of files?
A: No. CloudSync Pro operates as a zero-knowledge pipeline. File metadata and binary payload blocks are transferred over TLS 1.3 with customer-side encryption. Contents are never read or stored on ApexCloud intermediary servers.

### Q: What happens if our Internet connection drops during an active sync?
A: CloudSync Pro uses resumable delta chunking. When connectivity resumes, the transfer picks up exactly at the last verified block hash without re-transmitting previous chunks.
