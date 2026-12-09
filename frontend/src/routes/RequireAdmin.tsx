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
