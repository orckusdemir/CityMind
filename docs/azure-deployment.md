# CITYMIND — Azure Cloud Deployment

## Deployment Checkpoint

- Date: 2026-12-03
- Phase: 12
- Milestone: 204.9
- Status: In Progress
- Subscription: Azure for Students
- Region: France Central
- Resource group: rg-citymind-dev
- Cost target: EUR 0.00

## Architecture

- Azure Container Registry (Standard)
- Azure Container Apps (Consumption)
- User-assigned Managed Identity
- FastAPI backend
- Streamlit dashboard
- Embedded ChromaDB
- SQLite

## Azure Resources

| Resource | Name |
|---|---|
| Container Registry | citymindregistry |
| Container Apps Environment | cae-citymind-dev |
| Managed Identity | id-citymind-dev |
| FastAPI Container App | ca-citymind-api |
| Streamlit Container App | ca-citymind-dashboard |

## Container Configuration

| Setting | FastAPI | Streamlit |
|---|---|---|
| CPU | 0.5 vCPU | 0.25 vCPU |
| Memory | 1 GiB | 0.5 GiB |
| Minimum replicas | 0 | 0 |
| Maximum replicas | 1 | 1 |
| Ingress | Internal | Internal |
| Target port | 8000 | 8501 |
| Observed health | Healthy | Healthy |

## Container Images

### FastAPI

Source checkpoint: 6608b69

Digest:
sha256:efd116bc28feeecb01fcb1b635c9a9c785cba74de7e8f677192d00985df87caf

### Streamlit

Source checkpoint: 79ea997

Digest:
sha256:042b6d265b60fecc1a92331b1e18bb632c2aa41451974703afaaec5acbc469f6

## Security Controls

- Managed Identity authentication
- AcrPull registry permissions
- Tenant Reuse registry DNS protection
- Internal ingress for both applications
- Azure Container Apps secret references
- Separate viewer and operator API credentials
- Exact dashboard API endpoint allowlist
- Five successful dashboard URL security checks
- Immutable image digest deployment
- Cloud investigation execution disabled
- No public ChromaDB server

## Cost Controls

- Azure for Students subscription
- ACR Standard free-service allowance
- Consumption workload profile
- No dedicated compute profile
- Minimum replicas set to zero
- Maximum replicas limited to one per application
- Log Analytics disabled
- No ACR Tasks
- No private endpoints
- Azure budget and email alerts configured
- Azure OpenAI and Gemini remain on hold

Expected cost target is zero.
Actual billing and scale-to-zero remain unverified.
Budget alerts are not a hard spending cap.

## Resolved Deployment Issues

- Virtual machine approach abandoned
- Azure CLI installed in GitHub Codespaces
- ACR images uploaded without unnecessary rebuilds
- Consumption profile verified despite CLI listing error
- Automatic registry role assignment warning bypassed
  through previously verified AcrPull permissions
- Dashboard Azure endpoint compatibility implemented
- Dashboard image rebuilt and published
- GitHub source checkpoint synchronized

## Known Limitations

- Microsoft Entra ID authentication is pending
- Dashboard external ingress remains disabled
- End-to-end cloud functionality is not yet verified
- Persistent SQLite and ChromaDB storage is pending
- Automatic free-quota monitoring is pending
- ChromaDB dependency vulnerabilities remain unresolved
- Production release is not approved
- Historical dashboard tag 6608b69 was overwritten
- Deployment is documented but not yet fully automated

## Next Steps

1. Configure Microsoft Entra ID authentication.
2. Restrict access to explicitly authorized users.
3. Enable authenticated dashboard ingress.
4. Validate end-to-end cloud communication.
5. Configure persistent storage and backups.
6. Complete monitoring and cost safeguards.
7. Complete final documentation and release.

