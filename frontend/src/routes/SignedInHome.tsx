import { ChatRoute } from './ChatRoute';
import { ChatShell } from './ChatShell';

export default function SignedInHome() {
  return (
    <ChatShell>
      <ChatRoute />
    </ChatShell>
  );
}
