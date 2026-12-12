"""Metadata shared by discovery, acquisition and conversion."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SourceMetadata(BaseModel):
    # Preserve extra fields from existing manifests and Firecrawl.
    model_config = ConfigDict(extra="allow")

    url: str | None = None
    title: str | None = None
    description: str | None = None
    source: str | None = None
    discovery_query: str | None = None
    parent_url: str | None = None
    parent_document_id: str | None = None
    depth: int | None = None


class DiscoveredLink(SourceMetadata):
    url: str


class SourceRecord(DiscoveredLink):
    document_id: str


class DownloadMetadata(SourceRecord):
    final_url: str
    http_status: int
    retrieved_at: datetime
    rendered: bool = True
    sha256: str


class DocumentRecord(SourceMetadata):
    document_id: str
    canonical_document_id: str
    sha256: str
    file: str
