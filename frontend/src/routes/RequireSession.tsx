import { Navigate, Outlet, useLocation } from 'react-router-dom';

import { useSession } from '../shared/session/useSession';

export function RequireSession() {
  const { account } = useSession();
  const location = useLocation();

  if (account === null) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
