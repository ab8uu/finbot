// The chat, with the composer's + menu for adding things: a document, bank
// records, or something already added. They open their pages for now; they
// move into the chat itself once the interface is settled.
import { FileUp, FolderOpen, ReceiptText } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { ChatPage } from '../features/tax/chat/ChatPage';
import { PlusTrigger } from '../features/tax/chat/Composer';
import { Dropdown, type DropdownOption } from '../shared/components/Dropdown';

type PlusAction = 'document' | 'records' | 'library';

// The + menu adds things to the chat; what to do with them is the mode picker's job.
const PLUS_OPTIONS: readonly DropdownOption<PlusAction>[] = [
  {
    value: 'document',
    label: 'Upload a document',
    description: 'Salary or withholding certificate, invoice, bank statement (PDF or photo)',
    icon: <FileUp size={17} aria-hidden />,
  },
  {
    value: 'records',
    label: 'Import bank records',
    description: 'CSV, XLSX or JSON export from your bank',
    icon: <ReceiptText size={17} aria-hidden />,
  },
  {
    value: 'library',
    label: 'Choose from your files',
    description: 'A document or record set you have already added',
    icon: <FolderOpen size={17} aria-hidden />,
  },
];

const DESTINATIONS: Record<PlusAction, string> = {
  document: '/documents',
  records: '/transactions',
  library: '/documents',
};

function PlusMenu() {
  const navigate = useNavigate();
  return (
    <Dropdown
      label="Add to the chat"
      heading="Add to the chat"
      options={PLUS_OPTIONS}
      onChoose={(action) => {
        void navigate(DESTINATIONS[action]);
      }}
      triggerClassName="text-muted hover:bg-raised hover:text-ink flex h-9 w-9 items-center justify-center rounded-full transition-colors"
      trigger={(open) => <PlusTrigger open={open} />}
    />
  );
}

export function ChatRoute() {
  return <ChatPage plus={<PlusMenu />} />;
}
