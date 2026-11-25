// "/": the chat for a signed-in user; for a visitor, the landing page. The chat
// is loaded only for a signed-in user, so visitors download the landing page alone.
import { lazy, Suspense } from 'react';

import { PageLoader } from '../shared/components/Loading';
import { Navigate } from 'react-router-dom';

import { useSession } from '../shared/session/useSession';
import { LandingPage } from './LandingPage';

const SignedInHome = lazy(() => import('./SignedInHome'));

export function HomeRoute() {
  const { account } = useSession();
  if (account?.role === 'PLATFORM_ADMIN') {
    return <Navigate to="/admin" replace />;
  }
  if (account !== null) {
    return (
      <Suspense fallback={<PageLoader />}>
        <SignedInHome />
      </Suspense>
    );
  }
  return <LandingPage />;
}
