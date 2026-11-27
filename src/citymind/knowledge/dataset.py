"""Initial environmental knowledge dataset."""

from citymind.knowledge.models import KnowledgeDocument


KNOWLEDGE_DOCUMENTS = (
    KnowledgeDocument(
        document_id="knowledge-pm25",
        title="PM2.5 Air Pollution",
        content=(
            "PM2.5 refers to fine particulate matter with "
            "an aerodynamic diameter of 2.5 micrometers "
            "or smaller. Exposure can harm human health."
        ),
        source_reference="https://www.who.int/health-topics/air-pollution",
    ),
    KnowledgeDocument(
        document_id="knowledge-pm10",
        title="PM10 Air Pollution",
        content=(
            "PM10 includes airborne particles with an "
            "aerodynamic diameter of 10 micrometers "
            "or smaller, including fine particles."
        ),
        source_reference="https://www.who.int/health-topics/air-pollution",
    ),
    KnowledgeDocument(
        document_id="knowledge-weather",
        title="Meteorological Influence",
        content=(
            "Wind, precipitation and atmospheric stability "
            "can influence pollutant dispersion and "
            "ambient particulate matter concentrations."
        ),
        source_reference="citymind:domain-notes:weather:v1",
    ),
    KnowledgeDocument(
        document_id="knowledge-freshness",
        title="Environmental Data Freshness",
        content=(
            "Historical measurements must not be treated "
            "as current environmental conditions. "
            "Measurement timestamps must be validated."
        ),
        source_reference="citymind:policy:data-freshness:v1",
    ),
    KnowledgeDocument(
        document_id="knowledge-quality",
        title="Environmental Data Quality",
        content=(
            "Environmental measurements require validation "
            "of units, timestamps, source information "
            "and numerical values before interpretation."
        ),
        source_reference="citymind:policy:data-quality:v1",
    ),
    KnowledgeDocument(
        document_id="knowledge-safety",
        title="Safe Environmental Decisions",
        content=(
            "Retrieved knowledge and historical incidents "
            "are advisory context. They must not independently "
            "authorize live alerts or external actions."
        ),
        source_reference="citymind:policy:safe-decisions:v1",
    ),
)
