# CITYMIND — Persistence and Disaster Recovery

## 1. Purpose

CITYMIND implements persistent local storage and
recoverable application state while minimizing cloud
infrastructure costs.

The current deployment is a controlled demonstration
environment, not a production-approved platform.

## 2. Storage Architecture

- External Docker volume: citymind_data
- SQLite investigation repository
- SQLite incident repository configuration
- Embedded ChromaDB vector memory
- Embedded ChromaDB semantic memory
- Historical OpenAQ raw data
- Structured audit logs

The API container accesses persistent data through
/app/data using non-root UID 10001.

The dashboard does not directly mount the data volume.

## 3. Persistent Storage Paths

| Component | Path |
|---|---|
| Investigation database | /app/data/citymind_investigations.db |
| Incident database | /app/data/citymind_incidents.db |
| ChromaDB | /app/data/chroma |
| Audit logs | /app/data/audit |
| Raw data | /app/data/raw |

## 4. Backup Strategy

Backups are compressed tar.gz archives.

SHA256 checksums are generated for integrity validation.

Backups are stored outside the Git repository.

Backup copies have also been downloaded to the
project operator's personal computer.

Independent checksum validation of the downloaded
copies remains pending.

## 5. Disaster Recovery

Recovery testing was performed using isolated
Docker volumes without modifying the original data.

Validated capabilities:

- SQLite database restoration
- SQLite integrity verification
- Original file checksum comparison
- ChromaDB synthetic vector restoration
- Non-root container access
- Cross-container persistence
- Codespaces restart persistence

## 6. Application Integration Testing

The investigation repository successfully retrieved
a persisted historical investigation record.

Validated repository operations:

- Database path resolution
- Persistent record listing
- Persistent record retrieval
- Record consistency
- Missing record handling

FastAPI router-level validation:

- Investigation history
- Investigation details
- Response consistency
- Missing record HTTP 404 exception

Router functions were tested directly.
HTTP authentication and middleware were not part
of this persistence test.

## 7. ChromaDB Application Persistence

Two isolated memory collections were tested:

### Numeric Incident Memory

- Collection: citymind_incidents
- Deterministic five-dimensional features
- L2 distance metric
- Stored vectors: 2
- Recovered vectors: 2
- Exact-match distance: 0.0

### Semantic Memory

- Collection: citymind_semantic
- Synthetic three-dimensional embeddings
- Cosine distance metric
- Stored documents: 2
- Recovered documents: 2
- Exact-match distance: 0.0

Additional validation:

- Source provenance preservation
- Incompatible embedding model rejection
- Original collection accessibility

These tests verify persistence and retrieval
mechanisms, not semantic model quality.

## 8. Security Controls

- Non-root container execution
- Read-only container root filesystem
- Explicit persistent volume mounts
- Isolated backend networking
- No network access during persistence tests
- No external embedding API calls
- No external LLM API calls
- No backup archives committed to Git

## 9. Verified Data State

Validation date: 2026-12-04

- Primary data volume: 288 KiB allocated
- Investigation database: 16 KiB
- Audit logs: approximately 244 KiB
- Raw OpenAQ data: approximately 12 KiB
- Persisted investigations: 1
- SQLite integrity check: PASS
- Original file SHA256 comparisons: 3/3 PASS
- Application memory test volume: 248 KiB

## 10. Known Limitations

- Azure persistent storage is not configured.
- Local Docker volumes are not cloud disaster
  recovery infrastructure.
- Codespaces deletion can remove local volumes.
- Automated offsite backup scheduling is not enabled.
- Downloaded backup checksums require local validation.
- The primary ChromaDB directory currently contains
  no verified operational vector records.
- ChromaDB security findings remain unresolved.
- Production release approval is not granted.
