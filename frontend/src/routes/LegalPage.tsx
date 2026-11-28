// The privacy policy and terms of use, in plain language. They describe what
// FinBot actually does (masking, encryption, consent, deletion) so a visitor can
// check it before signing up. Have them reviewed by a lawyer before a public
// launch: they are the project's own wording, not legal advice.
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

import { Aurora } from '../shared/components/Aurora';
import { BackButton } from '../shared/components/BackButton';
import { Logo } from '../shared/components/Logo';

const UPDATED = '12 November 2026';

interface Section {
  heading: string;
  body: ReactNode;
}

const PRIVACY: readonly Section[] = [
  {
    heading: 'What FinBot collects',
    body: (
      <ul>
        <li>
          Your account: name, email address and a hashed password (we never store it as typed).
        </li>
        <li>
          What you add: tax questions, documents such as salary certificates and invoices, and bank
          records you import.
        </li>
        <li>
          What FinBot works out from them: extracted values, calculations and reconciliation
          findings.
        </li>
        <li>Records of actions on your account, kept for security and to show what happened.</li>
      </ul>
    ),
  },
  {
    heading: 'Your consent comes first',
    body: (
      <p>
        FinBot reads your documents and records only after you give consent in your profile. You can
        withdraw it at any time: queued work is cancelled, your documents are discarded, imported
        records are deleted and the text of your questions is cleared. Your profile shows exactly
        what withdrawal will remove before you confirm.
      </p>
    ),
  },
  {
    heading: 'How your information is protected',
    body: (
      <ul>
        <li>Everything travels over HTTPS.</li>
        <li>Each document is encrypted with its own key before it is stored.</li>
        <li>
          CNIC, NTN and bank account numbers are masked before any text reaches an AI model, and
          only a keyed fingerprint of them is kept for matching.
        </li>
        <li>
          Sessions expire, repeated failed sign-ins lock the account for a while, and requests are
          rate-limited.
        </li>
      </ul>
    ),
  },
  {
    heading: 'AI models',
    body: (
      <p>
        To draft and check answers, FinBot sends the masked text of your question and the relevant
        law to a hosted language model (currently Anthropic’s Claude). Your documents’ images and
        your unmasked identifiers are never sent. Under the provider’s API terms, it does not train
        its models on this text by default.
      </p>
    ),
  },
  {
    heading: 'Bot protection',
    body: (
      <p>
        The sign-up and sign-in pages use Google reCAPTCHA (the “I’m not a robot” box) to keep
        automated attacks out. When the box loads, Google receives your IP address and details of
        your browser, under Google’s{' '}
        <a href="https://policies.google.com/privacy" className="text-link underline">
          Privacy Policy
        </a>{' '}
        and{' '}
        <a href="https://policies.google.com/terms" className="text-link underline">
          Terms of Service
        </a>
        . FinBot itself only receives a yes-or-no answer.
      </p>
    ),
  },
  {
    heading: 'Sharing',
    body: (
      <p>
        FinBot does not sell your information or share it for advertising. It is shared only with
        the services needed to run FinBot (hosting, email delivery, bot protection and the AI model
        above), or when the law requires it.
      </p>
    ),
  },
  {
    heading: 'Keeping and deleting',
    body: (
      <p>
        You can delete any chat from the sidebar; its questions go with it. Withdrawing consent
        removes your documents and records as described above. To close your account entirely, ask
        the team that runs this FinBot deployment and it will be deleted.
      </p>
    ),
  },
];

const TERMS: readonly Section[] = [
  {
    heading: 'What FinBot is',
    body: (
      <p>
        FinBot gives decision support on Pakistan’s income tax: explanations of the law,
        calculations from tested rules, and checks of your documents against your bank records. It
        is <strong>not legal or tax advice</strong>. For important decisions, and before filing,
        check with a qualified tax professional.
      </p>
    ),
  },
  {
    heading: 'Accuracy',
    body: (
      <p>
        Every answer is checked against the Income Tax Ordinance 2001 before it is shown, and FinBot
        says so when it cannot verify one. The law changes and documents can be misread, so review
        flagged values and findings yourself. FinBot covers the tax years it lists; it is not
        responsible for decisions made on its output.
      </p>
    ),
  },
  {
    heading: 'Your account',
    body: (
      <p>
        Keep your password private, and upload only documents you are entitled to share. Do not try
        to access other people’s data, overload the service or work around its limits.
      </p>
    ),
  },
  {
    heading: 'Changes',
    body: (
      <p>
        These terms may change as FinBot improves; the date above shows the latest version.
        Continuing to use FinBot after a change means you accept it.
      </p>
    ),
  },
];

function Legal({ title, sections }: { title: string; sections: readonly Section[] }) {
  return (
    <div className="relative min-h-dvh">
      <Aurora />
      <header className="relative mx-auto max-w-3xl px-6 py-5">
        <div className="flex items-center gap-2.5">
          <BackButton />
          <span aria-hidden className="bg-line h-5 w-px" />
          <Link to="/" aria-label="FinBot home" className="flex items-center">
            <Logo size={28} className="text-lg" />
          </Link>
        </div>
      </header>
      <main className="relative mx-auto max-w-3xl px-6 pt-8 pb-20">
        <h1 className="font-display text-4xl font-semibold tracking-[-0.03em]">{title}</h1>
        <p className="text-muted mt-2 text-sm">{`Last updated ${UPDATED}`}</p>
        <div className="card-light bg-solid/90 border-line mt-8 space-y-8 rounded-2xl border p-6 leading-relaxed sm:p-8 [&_li]:mt-1.5 [&_ul]:list-disc [&_ul]:pl-5">
          {sections.map((section) => (
            <section key={section.heading}>
              <h2 className="font-display text-xl font-semibold tracking-tight">
                {section.heading}
              </h2>
              <div className="text-ink/80 mt-2">{section.body}</div>
            </section>
          ))}
        </div>
      </main>
    </div>
  );
}

export function PrivacyPage() {
  return <Legal title="Privacy policy" sections={PRIVACY} />;
}

export function TermsPage() {
  return <Legal title="Terms of use" sections={TERMS} />;
}
