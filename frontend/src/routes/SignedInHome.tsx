// The signed-in home: a new chat in the chat shell. Its own chunk (HomeRoute).
import { ChatRoute } from './ChatRoute';
import { ChatShell } from './ChatShell';

export default function SignedInHome() {
  return (
    <ChatShell>
      <ChatRoute />
    </ChatShell>
  );
}
