// Frame for every page: restores the session once per load (from the httpOnly
// refresh cookie) and names the browser tab after the page. Each page brings
// its own navigation: the chat shell's sidebar when signed in, and the landing,
// sign-in and information pages their own header.
import { useEffect } from 'react';
import { Outlet, useMatches } from 'react-router-dom';

import { useRestoreSession } from '../shared/session/useSession';

const SITE_TITLE = 'FinBot - tax answers you can trust';

/** Each route names its page in ``handle.title``; the tab shows it beside FinBot's name. */
function useDocumentTitle() {
  const matches = useMatches();
  const named = [...matches]
    .reverse()
    .map((match) => (match.handle as { title?: string } | undefined)?.title)
    .find((title) => title !== undefined);
  useEffect(() => {
    document.title = named === undefined ? SITE_TITLE : `${named} · FinBot`;
  }, [named]);
}

export function AppLayout() {
  useDocumentTitle();
  const { isRestoring } = useRestoreSession();

  if (isRestoring) {
    return (
      <p role="status" className="text-muted p-8">
        Loading…
      </p>
    );
  }
  return <Outlet />;
}
