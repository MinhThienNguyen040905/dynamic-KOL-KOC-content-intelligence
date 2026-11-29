"""Provider boundary: no model/provider has been chosen yet."""

from typing import Protocol

from kol.multimodal import AnalysisValidationRequest, PreparationRequest, TopicAnalysis
from pydantic import BaseModel, ConfigDict, Field


class LabelProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    analysis: TopicAnalysis
    rationale: str = ""


class LabelingProvider(Protocol):
    def label(self, request: PreparationRequest, prompt: dict) -> LabelProposal: ...


def validate_proposal(request, proposal):
    AnalysisValidationRequest(request=request, analysis=proposal.analysis)
    return proposal


def get_provider(settings):
    raise ValueError(
        "No model adapter has been implemented yet. Collect/demo/prepare are available; "
        "choose a provider before labeling. No model request was sent."
    )
