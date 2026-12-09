import { useEffect } from 'react';
import { Outlet, ScrollRestoration, useMatches } from 'react-router-dom';

import { PageLoader, RouteProgress } from '../shared/components/Loading';
import { useRestoreSession } from '../shared/session/useSession';

const SITE_TITLE = 'FinBot - tax answers you can trust';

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
    return <PageLoader />;
  }
  return (
    <>
      <ScrollRestoration />
      <RouteProgress />
      <Outlet />
    </>
  );
}
