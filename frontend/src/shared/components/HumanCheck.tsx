// Google reCAPTCHA v2, the "I'm not a robot" box, on sign-up and sign-in.
// It appears only when VITE_RECAPTCHA_SITE_KEY is set; the server checks the
// token with its secret key. Google's script loads only on the pages that show
// the box, and Google sees the visitor's IP address when it does (privacy policy).
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';

interface Grecaptcha {
  ready: (callback: () => void) => void;
  render: (
    element: HTMLElement,
    options: {
      sitekey: string;
      callback: (token: string) => void;
      'expired-callback': () => void;
      'error-callback': () => void;
      theme?: 'light' | 'dark';
    },
  ) => number;
  reset: (widget?: number) => void;
}

declare global {
  interface Window {
    grecaptcha?: Grecaptcha;
    finbotRecaptchaLoaded?: () => void;
  }
}

export const RECAPTCHA_SITE_KEY =
  (import.meta.env.VITE_RECAPTCHA_SITE_KEY as string | undefined) ?? '';
export const HUMAN_CHECK_ON = RECAPTCHA_SITE_KEY !== '';
const SCRIPT_ID = 'finbot-recaptcha';
export const NEED_HUMAN = 'Tick “I’m not a robot” first.';

let loading: Promise<Grecaptcha> | null = null;

function loadRecaptcha(): Promise<Grecaptcha> {
  loading ??= new Promise((resolve, reject) => {
    window.finbotRecaptchaLoaded = () => {
      if (window.grecaptcha) resolve(window.grecaptcha);
    };
    if (document.getElementById(SCRIPT_ID) === null) {
      const script = document.createElement('script');
      script.id = SCRIPT_ID;
      script.src =
        'https://www.google.com/recaptcha/api.js?onload=finbotRecaptchaLoaded&render=explicit';
      script.async = true;
      script.defer = true;
      script.onerror = () => {
        loading = null;
        reject(new Error('reCAPTCHA could not load'));
      };
      document.head.appendChild(script);
    }
  });
  return loading;
}

export interface HumanCheckHandle {
  /** Clear the tick, after a refused form: each token can be used once. */
  reset: () => void;
}

export const HumanCheck = forwardRef<
  HumanCheckHandle,
  { onToken: (token: string | null) => void; error?: string | undefined }
>(function HumanCheck({ onToken, error }, ref) {
  const box = useRef<HTMLDivElement>(null);
  const widget = useRef<number | null>(null);
  const [failed, setFailed] = useState(false);
  const report = useRef(onToken);
  report.current = onToken;

  useImperativeHandle(ref, () => ({
    reset: () => {
      if (widget.current !== null) window.grecaptcha?.reset(widget.current);
      report.current(null);
    },
  }));

  useEffect(() => {
    if (!HUMAN_CHECK_ON) return;
    let cancelled = false;
    loadRecaptcha()
      .then((grecaptcha) => {
        grecaptcha.ready(() => {
          if (cancelled || box.current === null || widget.current !== null) return;
          widget.current = grecaptcha.render(box.current, {
            sitekey: RECAPTCHA_SITE_KEY,
            callback: (token) => {
              report.current(token);
            },
            'expired-callback': () => {
              report.current(null);
            },
            'error-callback': () => {
              report.current(null);
            },
          });
        });
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (!HUMAN_CHECK_ON) return null;
  return (
    <div className="space-y-1">
      <div ref={box} className="min-h-[78px]" />
      {failed && (
        <p role="alert" className="text-danger text-xs">
          The &ldquo;I&rsquo;m not a robot&rdquo; check could not load. Check your connection and
          reload the page.
        </p>
      )}
      {error !== undefined && (
        <p role="alert" className="text-danger text-xs">
          {error}
        </p>
      )}
    </div>
  );
});
