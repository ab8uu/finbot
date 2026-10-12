// The outcome of a form submission: an error read out immediately, or a
// confirmation announced politely.
interface FormAlertProps {
  tone: 'error' | 'success';
  children: string;
}

export function FormAlert({ tone, children }: FormAlertProps) {
  return tone === 'error' ? (
    <p role="alert" className="rounded bg-red-50 p-3 text-red-800">
      {children}
    </p>
  ) : (
    <p role="status" className="rounded bg-green-50 p-3 text-green-800">
      {children}
    </p>
  );
}
