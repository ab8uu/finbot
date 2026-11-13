// A live strength meter and checklist for a new password, using zxcvbn - the
// same estimator the server applies (score 3 or more is required). It loads
// its dictionaries only when someone starts typing a password, so no other
// page pays for them. The server has the last word, and also checks known
// data breaches, which a browser cannot.
import { Check, Circle } from 'lucide-react';
import { useEffect, useState } from 'react';

export const MIN_PASSWORD_LENGTH = 12;
const REQUIRED_SCORE = 3;
const SCORE_DELAY_MS = 150;
const LABELS = ['Very weak', 'Weak', 'Fair', 'Strong', 'Very strong'] as const;
const COLOURS = ['bg-danger', 'bg-danger', 'bg-warn', 'bg-ok', 'bg-ok'] as const;

type Estimate = (password: string, userInputs: string[]) => number;

let loading: Promise<Estimate> | null = null;

function loadEstimator(): Promise<Estimate> {
  loading ??= Promise.all([
    import('@zxcvbn-ts/core'),
    import('@zxcvbn-ts/language-common'),
    import('@zxcvbn-ts/language-en'),
  ]).then(([core, common, en]) => {
    core.zxcvbnOptions.setOptions({
      dictionary: { ...common.dictionary, ...en.dictionary },
      graphs: common.adjacencyGraphs,
      translations: en.translations,
    });
    return (password, userInputs) => core.zxcvbn(password, userInputs).score;
  });
  return loading;
}

function useScore(password: string, userInputs: readonly string[]): number | null {
  const [score, setScore] = useState<number | null>(null);
  const inputs = userInputs.join('\u0000');
  useEffect(() => {
    let current = true;
    if (password === '') {
      return undefined;
    }
    // Score once typing pauses, not on every keystroke.
    const timer = window.setTimeout(() => {
      void loadEstimator().then((estimate) => {
        if (current) setScore(estimate(password, inputs.split('\u0000').filter(Boolean)));
      });
    }, SCORE_DELAY_MS);
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [password, inputs]);
  return password === '' ? null : score;
}

function Rule({ met, children }: { met: boolean; children: string }) {
  return (
    <li className={`flex items-center gap-1.5 ${met ? 'text-ok' : 'text-muted'}`}>
      {met ? <Check size={13} aria-hidden /> : <Circle size={11} aria-hidden />}
      <span>{children}</span>
      <span className="sr-only">{met ? '(done)' : '(not yet)'}</span>
    </li>
  );
}

/** Words of the user's name and email that a password must not contain. */
function personalWords(userInputs: readonly string[]): string[] {
  return userInputs
    .flatMap((value) => value.toLowerCase().split(/[\s@.]+/))
    .filter((word) => word.length >= 4);
}

export function PasswordStrength({
  password,
  userInputs = [],
}: {
  password: string;
  userInputs?: readonly string[];
}) {
  const score = useScore(password, userInputs);
  if (password === '') {
    return null;
  }
  const lowered = password.toLowerCase();
  const personal = personalWords(userInputs).some((word) => lowered.includes(word));
  const long = password.length >= MIN_PASSWORD_LENGTH;
  const shown = score ?? 0;
  return (
    <div className="space-y-2" aria-live="polite">
      <div className="flex items-center gap-3">
        <div className="flex flex-1 gap-1">
          {[1, 2, 3, 4].map((step) => (
            <span
              key={step}
              className={`h-1 flex-1 rounded-full transition-colors duration-300 ${
                score !== null && step <= Math.max(shown, 1)
                  ? (COLOURS[shown] ?? 'bg-line')
                  : 'bg-line'
              }`}
            />
          ))}
        </div>
        <span className="ui-mono text-muted w-20 text-right text-xs">
          {score === null ? '…' : LABELS[shown]}
        </span>
      </div>
      <ul className="grid gap-1 text-xs sm:grid-cols-2">
        <Rule met={long}>{`At least ${String(MIN_PASSWORD_LENGTH)} characters`}</Rule>
        <Rule met={score !== null && score >= REQUIRED_SCORE}>Hard to guess</Rule>
        <Rule met={!personal}>Not your name or email</Rule>
        <Rule met={long && score !== null && score >= REQUIRED_SCORE && !personal}>
          Ready to use
        </Rule>
      </ul>
    </div>
  );
}
