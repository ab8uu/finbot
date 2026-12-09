import { Navigate, Outlet } from 'react-router-dom';

import { useSession } from '../shared/session/useSession';

export function RequireMember() {
  const { account } = useSession();
  if (account?.role === 'PLATFORM_ADMIN') {
    return <Navigate to="/admin" replace />;
  }
  return <Outlet />;
}
