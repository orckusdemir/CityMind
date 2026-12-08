"""CITYMIND environmental knowledge document model."""

from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeDocument:
    """A source-attributed environmental knowledge record."""

    document_id: str
    title: str
    content: str
    source_reference: str
    city_id: str | None = None

    def __post_init__(self):
        if self.city_id is not None:
            from citymind.city_registry import get_city_config

            get_city_config(self.city_id)

        for field, limit in (
            ("document_id", 256),
            ("title", 256),
            ("content", 15000),
            ("source_reference", 2048),
        ):
            value = getattr(self, field)
            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > limit
            ):
                raise ValueError(
                    f"Invalid knowledge document: {field}"
                )

    def to_text(self) -> str:
        return f"{self.title}\n\n{self.content}"
