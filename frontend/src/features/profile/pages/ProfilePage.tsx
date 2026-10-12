// UC-03 Manage Profile and Consent: the signed-in user's own account.
import { useQuery } from '@tanstack/react-query';

import { FormAlert } from '../../../shared/components/FormAlert';
import { describeError } from '../../../shared/lib/problemMessages';
import { PROFILE_QUERY_KEY } from '../../../shared/lib/queryKeys';
import { fetchProfile } from '../api/profileApi';
import { AccountDetailsForm } from '../components/AccountDetailsForm';
import { ConsentSection } from '../components/ConsentSection';
import { PasswordChangeForm } from '../components/PasswordChangeForm';
import { VerificationNotice } from '../components/VerificationNotice';

export function ProfilePage() {
  const profile = useQuery({ queryKey: PROFILE_QUERY_KEY, queryFn: fetchProfile });

  return (
    <main className="mx-auto max-w-2xl space-y-10 p-8">
      <h1 className="text-2xl font-bold">Your profile</h1>
      {profile.isPending && <p role="status">Loading your profile…</p>}
      {profile.isError && <FormAlert tone="error">{describeError(profile.error)}</FormAlert>}
      {profile.isSuccess && (
        <>
          {!profile.data.email_verified && <VerificationNotice email={profile.data.email} />}
          <AccountDetailsForm key={profile.data.email} account={profile.data} />
          <ConsentSection account={profile.data} />
          <PasswordChangeForm />
        </>
      )}
    </main>
  );
}
