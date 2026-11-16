// The admin dashboard is shown only to Platform Admins. Anyone else sees the
// not-found page, so the dashboard's existence is not advertised. The server
// refuses every admin call on its own, whatever the browser shows.
import { Outlet } from 'react-router-dom';

import { useSession } from '../shared/session/useSession';
import { NotFoundPage } from './ErrorPage';

export function RequireAdmin() {
  const { account } = useSession();
  if (account?.role !== 'PLATFORM_ADMIN') {
    return <NotFoundPage />;
  }
  return <Outlet />;
}
