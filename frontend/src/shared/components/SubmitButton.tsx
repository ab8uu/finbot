interface SubmitButtonProps {
  isPending: boolean;
  label: string;
  pendingLabel: string;
  tone?: 'primary' | 'danger';
}

/** A form's submit button; disabled and relabelled while the request is in flight. */
export function SubmitButton({
  isPending,
  label,
  pendingLabel,
  tone = 'primary',
}: SubmitButtonProps) {
  const colour = tone === 'danger' ? 'bg-red-700' : 'bg-blue-700';
  return (
    <button
      type="submit"
      disabled={isPending}
      className={`rounded px-4 py-2 font-medium text-white disabled:opacity-60 ${colour}`}
    >
      {isPending ? pendingLabel : label}
    </button>
  );
}
