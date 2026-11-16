// The chat and the user's own pages are for members. An administrator signs in
// to the admin dashboard only, so any of these addresses sends them there.
import { Navigate, Outlet } from 'react-router-dom';

import { useSession } from '../shared/session/useSession';

export function RequireMember() {
  const { account } = useSession();
  if (account?.role === 'PLATFORM_ADMIN') {
    return <Navigate to="/admin" replace />;
  }
  return <Outlet />;
}
