// A live strength meter and checklist for a new password, using zxcvbn - the
// same estimator and the same bar as the server: a password must need at least
// ten billion guesses, however it is made. It loads
// its dictionaries only when someone starts typing a password, so no other
// page pays for them. The server has the last word, and also checks known
// data breaches, which a browser cannot.
import { Check, Circle } from 'lucide-react';
import { useEffect, useState } from 'react';

import { MIN_PASSWORD_LENGTH } from '../lib/fieldSchemas';

// The server's bar: at least ten billion guesses (log10).
const MIN_GUESSES_LOG10 = 10;
// Where each meter label starts, in log10 guesses: Strong is the bar. The
// steps below it are spread out so the meter moves while someone types an
// everyday password ("Karachi" is about 4, "Karachi92!" about 7).
const LEVELS = [0, 4, 7, 10, 12] as const;
// How many of the four bars fill at each level: Strong and above fill all four.
const BARS = [1, 2, 3, 4, 4] as const;
const SCORE_DELAY_MS = 150;
const LABELS = ['Very weak', 'Weak', 'Fair', 'Strong', 'Very strong'] as const;
const COLOURS = ['bg-danger', 'bg-danger', 'bg-warn', 'bg-ok', 'bg-ok'] as const;

interface Estimate {
  guessesLog10: number;
  warning: string;
}

type Estimator = (password: string, userInputs: string[]) => Estimate;

let loading: Promise<Estimator> | null = null;

function loadEstimator(): Promise<Estimator> {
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
    return (password, userInputs) => {
      const result = core.zxcvbn(password, userInputs);
      return { guessesLog10: result.guessesLog10, warning: result.feedback.warning ?? '' };
    };
  });
  return loading;
}

function useScore(password: string, userInputs: readonly string[]): Estimate | null {
  const [score, setScore] = useState<Estimate | null>(null);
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

/** A plain-language next step for a password that is not strong enough yet. */
function advice(password: string, warning: string): string {
  if (password.length < MIN_PASSWORD_LENGTH) {
    return `Keep going: at least ${String(MIN_PASSWORD_LENGTH)} characters.`;
  }
  const lead = warning === '' ? 'Not strong enough yet.' : warning;
  return `${lead} Add another word, or a few more characters.`;
}

export function PasswordStrength({
  password,
  userInputs = [],
}: {
  password: string;
  userInputs?: readonly string[];
}) {
  const estimate = useScore(password, userInputs);
  if (password === '') {
    return null;
  }
  const lowered = password.toLowerCase();
  const personal = personalWords(userInputs).some((word) => lowered.includes(word));
  const long = password.length >= MIN_PASSWORD_LENGTH;
  const guesses = estimate?.guessesLog10 ?? null;
  const strong = guesses !== null && guesses >= MIN_GUESSES_LOG10;
  const score = guesses === null ? null : LEVELS.filter((start) => guesses >= start).length - 1;
  const shown = score ?? 0;
  return (
    <div className="space-y-2" aria-live="polite">
      <div className="flex items-center gap-3">
        <div className="flex flex-1 gap-1">
          {[1, 2, 3, 4].map((step) => (
            <span
              key={step}
              className={`h-1 flex-1 rounded-full transition-colors duration-300 ${
                score !== null && step <= (BARS[shown] ?? 1)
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
      <ul className="space-y-1 text-xs">
        <Rule met={long}>{`At least ${String(MIN_PASSWORD_LENGTH)} characters`}</Rule>
        <Rule met={long && strong}>Strong enough</Rule>
        <Rule met={!personal}>Doesn&rsquo;t include your name or email</Rule>
      </ul>
      {estimate !== null && !(long && strong) && (
        <p className="text-muted text-xs">{advice(password, estimate.warning)}</p>
      )}
    </div>
  );
}
