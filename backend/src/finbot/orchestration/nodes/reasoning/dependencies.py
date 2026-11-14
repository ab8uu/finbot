"""What the question and calculation nodes need, injected once by the composition root."""

from __future__ import annotations

from dataclasses import dataclass

from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.pii_masker import IPiiMasker
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.orchestration.evidence_retrieval import EvidenceRetrieval
from finbot.services.reasoning.explanation_drafter import ExplanationDrafter
from finbot.services.reasoning.general_replier import GeneralReplier
from finbot.services.reasoning.question_translator import QuestionTranslator
from finbot.services.reasoning.rule_registry import RuleRegistry
from finbot.services.verification.verification_service import VerificationService


class SubjectGoneError(Exception):
    """The question or calculation finished, or was deleted, while the worker had it."""


@dataclass(frozen=True, slots=True)
class ReasoningDependencies:
    """Stores, models and rules for one worker process."""

    unit_of_work: UnitOfWorkFactory
    cipher: IDocumentCipher
    masker: IPiiMasker
    retrieval: EvidenceRetrieval
    translator: QuestionTranslator
    drafter: ExplanationDrafter
    general: GeneralReplier
    verifier: VerificationService
    rules: RuleRegistry
    clock: IClock
