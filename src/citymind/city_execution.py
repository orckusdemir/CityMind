"""Multi-city offline execution and graceful degradation.

No network requests, automatic activation, paid fallback
or operational data permissions are introduced.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from citymind.city_registry import list_city_configs
from citymind.city_activation import (
    ActivationStatus,
    CityActivationManager,
    CityActivationError,
)
from citymind.city_quota import (
    CityQuotaManager,
    QuotaError,
    QuotaExceeded,
)
from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)
from citymind.ingestion.provider_router import ProviderRouter
from citymind.ingestion.provider_assessment import (
    ProviderAssessment,
    assess_provider_result,
)
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
)


class ExecutionStatus(str, Enum):
    SUCCESS = "success"
    DEGRADED = "degraded"
    SKIPPED = "skipped"
    BLOCKED = "blocked"
    FAILED = "failed"


class ExecutionReason(str, Enum):
    COMPLETED = "completed"
    QUALITY_ISSUES = "quality_issues"
    PAYLOAD_UNAVAILABLE = "payload_unavailable"
    CITY_INACTIVE = "city_inactive"
    CITY_EXPIRED = "city_expired"
    ACTIVATION_ERROR = "activation_error"
    QUOTA_EXHAUSTED = "quota_exhausted"
    QUOTA_UNAVAILABLE = "quota_unavailable"
    INVALID_REQUEST = "invalid_request"
    PROVIDER_FAILURE = "provider_failure"
    INTERNAL_ERROR = "internal_error"


@dataclass(frozen=True, slots=True)
class CityExecutionInput:
    request: ProviderRequest
    payload: object

    def __post_init__(self):
        if type(self.request) is not ProviderRequest:
            raise TypeError("Invalid provider request")


@dataclass(frozen=True, slots=True)
class CityExecutionOutcome:
    city_id: str
    provider_id: ProviderId
    status: ExecutionStatus
    reason: ExecutionReason
    quota_reserved: bool = False
    assessment: ProviderAssessment | None = None

    @property
    def network_authorized(self):
        return False

    @property
    def operational_use_authorized(self):
        return False


@dataclass(frozen=True, slots=True)
class MultiCityExecutionReport:
    outcomes: tuple[CityExecutionOutcome, ...]

    @property
    def core_available(self):
        return any(
            item.provider_id is ProviderId.IZMIR
            and item.assessment is not None
            and item.assessment.result.quality.valid > 0
            for item in self.outcomes
        )

    @property
    def successful_cities(self):
        return tuple(
            item.city_id
            for item in self.outcomes
            if item.status is ExecutionStatus.SUCCESS
        )

    @property
    def degraded_cities(self):
        return tuple(
            item.city_id
            for item in self.outcomes
            if item.status is ExecutionStatus.DEGRADED
        )

    @property
    def unavailable_cities(self):
        return tuple(
            item.city_id
            for item in self.outcomes
            if item.status in (
                ExecutionStatus.SKIPPED,
                ExecutionStatus.BLOCKED,
                ExecutionStatus.FAILED,
            )
        )

    @property
    def status(self):
        if not self.core_available:
            return ExecutionStatus.FAILED

        if all(
            item.status is ExecutionStatus.SUCCESS
            for item in self.outcomes
        ):
            return ExecutionStatus.SUCCESS

        return ExecutionStatus.DEGRADED

    @property
    def reserved_units(self):
        return sum(
            item.quota_reserved
            for item in self.outcomes
        )

    @property
    def network_authorized(self):
        return False

    @property
    def operational_use_authorized(self):
        return False

    @property
    def paid_fallback_allowed(self):
        return False


class MultiCityExecutionManager:
    """Coordinate existing synthetic offline components."""

    def __init__(
        self,
        *,
        activation: CityActivationManager,
        quota: CityQuotaManager,
    ):
        if type(activation) is not CityActivationManager:
            raise TypeError("Invalid activation manager")

        if type(quota) is not CityQuotaManager:
            raise TypeError("Invalid quota manager")

        self._activation = activation
        self._quota = quota

        self._router = ProviderRouter(
            origin=DataOrigin.SYNTHETIC_FIXTURE,
            purpose=DataUsagePurpose.OFFLINE_TEST,
        )

    def _execute_city(self, config, item, now):

        reserved = False

        def outcome(status, reason, assessment=None):
            return CityExecutionOutcome(
                city_id=config.city_id,
                provider_id=config.provider_id,
                status=status,
                reason=reason,
                quota_reserved=reserved,
                assessment=assessment,
            )

        try:
            activation_status = self._activation.status(
                config.city_id,
                now=now,
            )
        except CityActivationError:
            return outcome(
                ExecutionStatus.BLOCKED,
                ExecutionReason.ACTIVATION_ERROR,
            )
        except Exception:
            return outcome(
                ExecutionStatus.BLOCKED,
                ExecutionReason.INTERNAL_ERROR,
            )

        if activation_status is ActivationStatus.INACTIVE:
            return outcome(
                ExecutionStatus.SKIPPED,
                ExecutionReason.CITY_INACTIVE,
            )

        if activation_status is ActivationStatus.EXPIRED:
            return outcome(
                ExecutionStatus.SKIPPED,
                ExecutionReason.CITY_EXPIRED,
            )

        expected_status = (
            ActivationStatus.CORE
            if config.is_core
            else ActivationStatus.ACTIVE
        )

        if activation_status is not expected_status:
            return outcome(
                ExecutionStatus.BLOCKED,
                ExecutionReason.ACTIVATION_ERROR,
            )

        if item is None:
            return outcome(
                ExecutionStatus.FAILED
                if config.is_core
                else ExecutionStatus.SKIPPED,
                ExecutionReason.PAYLOAD_UNAVAILABLE,
            )

        try:
            request = ProviderRequest(
                provider_id=item.request.provider_id,
                requested_date=item.request.requested_date,
                retrieved_at=item.request.retrieved_at,
                now=item.request.now,
            )

            if (
                request.provider_id is not config.provider_id
                or request.now != now
            ):
                raise ValueError("Request mismatch")

            capability = config.capability

            if capability.supports_requested_date != (
                request.requested_date is not None
            ):
                raise ValueError("Invalid requested date")

        except (TypeError, ValueError):
            return outcome(
                ExecutionStatus.BLOCKED,
                ExecutionReason.INVALID_REQUEST,
            )

        try:
            self._quota.reserve(
                config.city_id,
                now=now,
                units=1,
                estimated_cost_micros=0,
                paid_fallback=False,
            )

            reserved = True

        except QuotaExceeded:
            return outcome(
                ExecutionStatus.BLOCKED,
                ExecutionReason.QUOTA_EXHAUSTED,
            )

        except QuotaError:
            return outcome(
                ExecutionStatus.BLOCKED,
                ExecutionReason.QUOTA_UNAVAILABLE,
            )

        except Exception:
            return outcome(
                ExecutionStatus.BLOCKED,
                ExecutionReason.INTERNAL_ERROR,
            )

        try:
            result = self._router.process_payload(
                item.payload,
                request=request,
            )

            assessment = assess_provider_result(
                result,
                origin=DataOrigin.SYNTHETIC_FIXTURE,
                purpose=DataUsagePurpose.OFFLINE_TEST,
            )

            if (
                assessment.provider_id is not config.provider_id
                or assessment.city_id != config.city_id
                or assessment.result.request != request
            ):
                raise ValueError("Assessment identity mismatch")

        except (ValueError, TypeError, PermissionError):
            return outcome(
                ExecutionStatus.FAILED,
                ExecutionReason.PROVIDER_FAILURE,
            )

        except Exception:
            return outcome(
                ExecutionStatus.FAILED,
                ExecutionReason.INTERNAL_ERROR,
            )

        if assessment.has_quality_issues:
            return outcome(
                ExecutionStatus.DEGRADED,
                ExecutionReason.QUALITY_ISSUES,
                assessment,
            )

        return outcome(
            ExecutionStatus.SUCCESS,
            ExecutionReason.COMPLETED,
            assessment,
        )

    def execute(
        self,
        inputs: tuple[CityExecutionInput, ...],
        *,
        now: datetime,
    ) -> MultiCityExecutionReport:

        if (
            type(now) is not datetime
            or now.tzinfo is None
            or now.utcoffset() is None
        ):
            raise ValueError("Timezone-aware timestamp required")

        now = now.astimezone(timezone.utc)

        if type(inputs) is not tuple:
            raise TypeError("Execution inputs must be a tuple")

        indexed = {}

        for item in inputs:
            if type(item) is not CityExecutionInput:
                raise TypeError("Invalid execution input")

            if type(item.request) is not ProviderRequest:
                raise TypeError("Invalid provider request")

            provider_id = item.request.provider_id

            if type(provider_id) is not ProviderId:
                raise TypeError("Invalid provider identity")

            if provider_id in indexed:
                raise ValueError("Duplicate provider input")

            indexed[provider_id] = item

        configs = sorted(
            list_city_configs(),
            key=lambda config: not config.is_core,
        )

        return MultiCityExecutionReport(
            outcomes=tuple(
                self._execute_city(
                    config,
                    indexed.get(config.provider_id),
                    now,
                )
                for config in configs
            ),
        )
