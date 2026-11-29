# Product Specifications: CloudSync Pro
**Document ID:** KB-DOC-003\
**Category:** Product Specifications\
**Classification:** SAMPLE / DEMO REFERENCE ONLY\
**Last Updated:** 2026-11-27\

## Technical Specifications and Supported Cloud Storage Platforms
What cloud storage platforms do you support? CloudSync Pro provides native multi-cloud synchronization across verified object storage targets: Amazon Web Services (AWS S3), Google Cloud Platform (GCS), and Microsoft Azure Blob Storage.

### Supported Cloud Storage Platforms and Targets
- Amazon Web Services: AWS S3 Standard, S3 Intelligent-Tiering, S3 Glacier Instant Retrieval.
- Google Cloud Platform (GCP): Google Cloud Storage Standard, Nearline, and Coldline buckets.
- Microsoft Azure: Azure Blob Storage (Hot and Cool tiers).

### Security & Encryption Standards
- Data in Transit: TLS 1.3 enforced for all API communication.
- Data at Rest: AES-256 server-side encryption via cloud KMS integrations.
- Zero Knowledge Pipeline: Customer data blocks are encrypted prior to network transit using customer-managed keys.

### Throughput & Performance
- Delta Block Sync: Incremental chunking in 1MB to 4MB blocks to minimize egress bandwidth.
- Concurrency: Up to 64 parallel transfer streams per sync node.
- Latency: Sub-minute replication for objects under 100MB under normal network conditions.

### Supported Client Operating Systems
- macOS 13 (Ventura) and macOS 14+ (Apple Silicon and Intel).
- Ubuntu Linux 22.04 LTS and 24.04 LTS.
- Windows 11 and Windows Server 2022.

### Unsupported Features (Critical Exclusions)
- Legacy protocols: FTP, FTPS, and raw SFTP without S3 gateway are NOT supported.
- Tape storage: LTO tape systems are NOT supported.
- Direct bare-metal SAN/NAS block-level iSCSI sync is NOT supported.
