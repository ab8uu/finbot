// UC-10 step 8 for one question: the verified answer with its citations, confidence
// and the date the law was read at - or, when there is no verified answer, the law
// found and a case summary. A generated answer is shown only when the server marks
// it SUPPORTED; this component has no way to show anything else.
import { Link } from 'react-router-dom';

import { FormAlert } from '../../../shared/components/FormAlert';
import { WORKING_STATUSES, type Question } from '../api/taxApi';
import {
  CASE_REASON_TEXT,
  DATE_SOURCE_TEXT,
  DEGRADED_TEXT,
  ESCALATION_TEXT,
  FAILURE_TEXT,
  OUTCOME_TEXT,
  percent,
  QUESTION_EXPLAINED,
  WORKING_TEXT,
} from '../taxWording';
import { Disclaimer, EvidenceList } from './EvidenceList';

function LawDate({ question }: { question: Question }) {
  if (question.effective_date === null || question.effective_date_source === null) {
    return null;
  }
  return (
    <p className="text-sm text-gray-600">
      {`The law as it stood on ${question.effective_date}, ${DATE_SOURCE_TEXT[question.effective_date_source]}.`}
    </p>
  );
}

function Answer({ question }: { question: Question }) {
  const degraded =
    question.retrieval_mode === null ? undefined : DEGRADED_TEXT[question.retrieval_mode];
  return (
    <div className="space-y-3">
      <p className="whitespace-pre-line">{question.answer}</p>
      {question.confidence !== null && (
        <p className="text-sm">{`Confidence: ${percent(question.confidence)} of its claims were verified against the law.`}</p>
      )}
      {degraded !== undefined && <FormAlert tone="error">{degraded}</FormAlert>}
      <LawDate question={question} />
      <h3 className="font-semibold">Sources</h3>
      <EvidenceList evidence={question.citations} label="Sources" />
    </div>
  );
}

function NoAnswer({ question }: { question: Question }) {
  const outcome = question.outcome;
  const reason = question.case_summary?.reason;
  return (
    <div className="space-y-3">
      {outcome !== null && QUESTION_EXPLAINED[outcome] !== undefined && (
        <p>{QUESTION_EXPLAINED[outcome]}</p>
      )}
      {typeof reason === 'string' && CASE_REASON_TEXT[reason] !== undefined && (
        <p className="text-sm text-gray-600">{CASE_REASON_TEXT[reason]}</p>
      )}
      <LawDate question={question} />
      {question.evidence.length > 0 && (
        <>
          <h3 className="font-semibold">Law FinBot found</h3>
          <EvidenceList evidence={question.evidence} label="Law FinBot found" />
        </>
      )}
      {question.case_summary !== null && <p className="text-sm">{ESCALATION_TEXT}</p>}
    </div>
  );
}

export function QuestionCard({ question }: { question: Question }) {
  const working = WORKING_STATUSES.includes(question.status);
  return (
    <article aria-label="Question" className="space-y-3 rounded border p-4">
      <p className="font-medium">{question.question ?? 'Your question'}</p>
      {working && <p role="status">{`${WORKING_TEXT[question.status]}…`}</p>}
      {question.status === 'FAILED' && (
        <FormAlert tone="error">
          {FAILURE_TEXT[question.failure_reason ?? ''] ?? FAILURE_TEXT.processing_failed ?? ''}
        </FormAlert>
      )}
      {question.status === 'COMPLETED' && question.outcome !== null && (
        <>
          <h2 className="text-lg font-semibold">{OUTCOME_TEXT[question.outcome]}</h2>
          {question.answer !== null && question.support_status === 'SUPPORTED' ? (
            <Answer question={question} />
          ) : (
            <NoAnswer question={question} />
          )}
          {question.calculation_offer !== null && (
            <p>
              <Link
                className="underline"
                to={
                  question.calculation_offer.tax_year === null
                    ? '/calculate'
                    : `/calculate?tax_year=${String(question.calculation_offer.tax_year)}`
                }
              >
                Calculate the figure with FinBot’s tested rule
              </Link>
            </p>
          )}
        </>
      )}
      <Disclaimer text={question.disclaimer} />
    </article>
  );
}
