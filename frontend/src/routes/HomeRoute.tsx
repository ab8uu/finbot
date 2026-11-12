// "/": the chat for a signed-in user; for a visitor, the landing page.
import { useSession } from '../shared/session/useSession';
import { ChatRoute } from './ChatRoute';
import { ChatShell } from './ChatShell';
import { LandingPage } from './LandingPage';

export function HomeRoute() {
  const { account } = useSession();
  if (account !== null) {
    return (
      <ChatShell>
        <ChatRoute />
      </ChatShell>
    );
  }
  return <LandingPage />;
}
