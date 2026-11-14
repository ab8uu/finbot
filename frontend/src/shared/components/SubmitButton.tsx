import { ArrowRight, LoaderCircle } from 'lucide-react';

interface SubmitButtonProps {
  isPending: boolean;
  label: string;
  pendingLabel: string;
  tone?: 'primary' | 'danger';
  /** Stretch across the form, as on the sign-in pages. */
  block?: boolean;
}

/** A form's submit button; disabled and relabelled while the request is in flight. */
export function SubmitButton({
  isPending,
  label,
  pendingLabel,
  tone = 'primary',
  block = false,
}: SubmitButtonProps) {
  const colour = tone === 'danger' ? 'bg-danger text-white' : 'bg-[#0a0a0a] text-white';
  return (
    <button
      type="submit"
      disabled={isPending}
      className={`group inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 font-medium transition-all hover:-translate-y-px hover:shadow-[0_8px_20px_-8px_rgb(0_0_0/0.5)] active:translate-y-0 disabled:translate-y-0 disabled:opacity-60 disabled:shadow-none ${colour} ${block ? 'w-full' : ''}`}
    >
      {isPending && <LoaderCircle size={16} aria-hidden className="animate-spin" />}
      {isPending ? pendingLabel : label}
      {!isPending && block && (
        <ArrowRight
          size={16}
          aria-hidden
          className="transition-transform group-hover:translate-x-0.5"
        />
      )}
    </button>
  );
}
