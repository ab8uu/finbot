import { ProfilePage } from '../features/profile/pages/ProfilePage';
import { YourFilesSection } from './YourFilesSection';

export function ProfileRoute() {
  return <ProfilePage files={<YourFilesSection />} />;
}
