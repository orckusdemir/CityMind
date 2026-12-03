# CITYMIND — Azure Cloud Deployment

## Deployment Checkpoint

- Date: 2026-12-03
- Phase: 12
- Milestone: 204.9
- Status: Completed — Private Demo Scope
- Subscription: Azure for Students
- Region: France Central
- Resource group: rg-citymind-dev
- Source checkpoint: 79bd80d
- Cost target: EUR 0.00
- Production approval: NOT APPROVED

## Architecture

CITYMIND uses a layered cloud architecture:

    Authorized Google User
             |
           HTTPS
             |
    Azure EasyAuth / Google OAuth
             |
    Principal ID Authorization
             |
    Streamlit Private Dashboard
             |
    Internal HTTPS / Viewer API Key
             |
         FastAPI Backend
             |
       SQLite + Embedded ChromaDB

The dashboard is externally reachable but authenticated.
The FastAPI backend uses internal ingress only.

Cloud investigation execution remains disabled.

## Azure Resources

| Resource | Name |
|---|---|
| Container Registry | citymindregistry |
| Container Apps Environment | cae-citymind-standard |
| Managed Identity | id-citymind-dev |
| FastAPI Container App | ca-citymind-api-v2 |
| Streamlit Container App | ca-citymind-dashboard-v2 |

The environment uses WorkloadProfiles mode with
the Consumption workload profile only.

The original Express environment and its two
container apps were removed after successful migration.

Azure resource count reduced from eight to five.

## Container Configuration

| Setting | FastAPI | Streamlit |
|---|---|---|
| CPU | 0.5 vCPU | 0.25 vCPU |
| Memory | 1 GiB | 0.5 GiB |
| Minimum replicas | 0 | 0 |
| Maximum replicas | 1 | 1 |
| Ingress | Internal | External |
| Target port | 8000 | 8501 |
| Authentication | API key | Google OAuth |
| HTTPS | Enabled | Required |
| Observed health | Healthy | Healthy |

## Container Images

### FastAPI

Source checkpoint: 6608b69

Digest:

sha256:efd116bc28feeecb01fcb1b635c9a9c785cba74de7e8f677192d00985df87caf

### Streamlit

Source checkpoint: 79bd80d

Digest:

sha256:ad494c74aa3dd174c498e0c61d8251c9a1d24745417ae513ff89a22b7f29ce45

Verified dashboard revision:

ca-citymind-dashboard-v2--0000004

Observed revision health: Healthy
Observed traffic allocation: 100%

## Authentication and Authorization

Authentication and authorization are separate controls.

Azure EasyAuth authenticates users through Google OAuth.

Unauthenticated browser requests are redirected
to the Google identity provider.

The dashboard independently validates the
authenticated identity against an explicitly
configured personal Principal ID.

The application uses:

- CITYMIND_DASHBOARD_AUTH_MODE
- CITYMIND_ALLOWED_PRINCIPAL_ID
- X-MS-CLIENT-PRINCIPAL-ID
- X-MS-CLIENT-PRINCIPAL-IDP

Authorization fails closed when identity
information is missing or does not match.

The identity comparison uses hmac.compare_digest.

The dashboard uses a centralized authorization
gate before rendering protected views.

Automatic Streamlit page discovery was replaced
with explicitly controlled navigation.

No OAuth secrets, personal identity values,
API credentials or authentication tokens
are committed to the repository.

Microsoft Entra ID remains on hold because
the university tenant restricts application
registration and identity configuration.

## Security Controls

- User-assigned Managed Identity
- AcrPull registry permissions
- Tenant Reuse registry DNS protection
- Internal FastAPI ingress
- HTTPS-only dashboard ingress
- Azure EasyAuth authentication
- Google identity provider
- Exact Principal ID allowlist
- Fail-closed application authorization
- Centralized navigation authorization
- Azure Container Apps secret references
- Separate viewer and operator API credentials
- Dashboard receives viewer credentials only
- Exact dashboard API endpoint allowlist
- Immutable image digest deployment
- Cloud investigation execution disabled
- No public ChromaDB server

## Validation Results

| Test | Result |
|---|---|
| Google OAuth browser login | PASS |
| Azure EasyAuth activation | PASS |
| HTTPS enforcement configuration | PASS |
| Default deny without configured identity | PASS |
| Authorized personal account login | PASS |
| Anonymous browser access protection | PASS |
| Dashboard authorization unit tests | 8/8 PASS |
| Dashboard functional checks | 6/6 PASS |
| Anonymous forged identity headers | HTTP 401 |
| FastAPI internal ingress configuration | PASS |
| Dashboard after Express cleanup | PASS |
| Git working tree after diagnostic cleanup | Clean |
| Different authenticated Google account | Not verified |
| Authenticated WebSocket header spoofing | Not verified |
| Full cloud agent investigation | Disabled / Not tested |
| Persistent storage recovery | Not tested |
| Production security approval | NOT APPROVED |

Dashboard functional checks were manually
confirmed by the project operator.

The anonymous HTTP header spoofing result
does not establish complete protection against
authenticated WebSocket header manipulation.

## Resolved Deployment Issues

### VM Deployment

The virtual machine approach was abandoned
in favor of managed container deployment.

### Registry Authentication

Managed Identity and AcrPull permissions
were configured for container image retrieval.

Expired developer registry authentication
was resolved through a new ACR login.

### Express Environment Limitation

The original Container Apps environment
used Express mode.

Authentication configuration failed with:

ExpressAuthConfigNotSupported

A new WorkloadProfiles environment was created
using the Consumption workload profile.

Google EasyAuth configuration subsequently
succeeded.

### Microsoft Entra ID Restrictions

University tenant permissions prevented
application registration.

Google OAuth was selected as an alternative
identity provider for the private demonstration.

Entra ID remains blocked/on hold.

### Principal ID Authorization Failure

Google authentication succeeded, but the
dashboard continued to reject the personal account.

Diagnostic revisions established that
the configured Principal ID contained 23
characters while the incoming identity
contained 21 characters.

The additional characters were surrounding
double quotes introduced during copying.

The stored configuration was corrected.

The authorization implementation was not weakened.

The original secure image was redeployed
and personal account login succeeded.

### Diagnostic Cleanup

Temporary diagnostic code was removed
from the local working tree.

The diagnostic code was not committed.

Temporary diagnostic image manifests
and their associated tags were deleted
from Azure Container Registry.

Inactive diagnostic revision records may remain
but must not be used for rollback.

### Infrastructure Cleanup

The following obsolete resources were removed:

- ca-citymind-api
- ca-citymind-dashboard
- cae-citymind-dev

The replacement dashboard remained operational.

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
- Subscription spending limit retained
- Monthly budget and email alerts configured
- No additional token-store storage provisioned
- Azure OpenAI and Gemini remain on hold

Budget name: citymind-zero-cost-guard

Monthly budget: EUR 1.00

Configured thresholds:

- Actual 1 percent
- Actual 10 percent
- Forecasted 50 percent
- Actual 100 percent

The cost target remains EUR 0.00.

Budget alerts are not hard spending caps.
Automatic free-quota monitoring is not implemented.
Current billing, alert delivery and scale-to-zero
behavior require further verification.

## Data Persistence

SQLite and embedded ChromaDB remain
part of the application architecture.

Cloud container-local storage is not considered
durable storage.

Persistent storage, safe backup and restore,
and migration of historical data are deferred
to milestone 204.10.

No production durability guarantee is provided.

## Demonstration Strategy

### Private Enterprise Demo

- Hosted on Azure Container Apps
- Google OAuth authentication
- Personal identity allowlist
- Private FastAPI backend
- Read-only dashboard access
- Cloud agent investigation disabled
- Intended for controlled technical demonstrations

### Public Portfolio Demo

Planned separately for recruiters and reviewers.

The public demonstration will use sanitized
historical or explicitly labeled synthetic data.

It must not expose the private Azure backend,
API credentials, personal identity information,
ChromaDB services or live agent execution.

Hosting selection and cost eligibility
require separate verification.

## Known Limitations

- Microsoft Entra ID remains blocked/on hold
- Different authenticated Google account test pending
- Authenticated WebSocket spoofing test pending
- Persistent SQLite and ChromaDB storage pending
- Cloud backup and restore pending
- Automatic free-quota monitoring pending
- Cost and scale-to-zero validation pending
- ChromaDB dependency vulnerabilities unresolved
- Full cloud agent investigation disabled
- Historical dashboard tag 6608b69 was overwritten
- Deployment is not yet fully automated
- Public portfolio demonstration not deployed
- Production release is not approved

## Next Milestones

1. 204.10 — Persistent Storage and Monitoring
2. Backup and restore validation
3. Free-quota monitoring and cost safeguards
4. Public Portfolio Demo
5. 204.11 — Final Documentation
6. 204.12 — v1.0.0 Demo Release

Milestone 204.9 is complete within the
private demonstration scope.

This milestone does not constitute
production deployment approval.
