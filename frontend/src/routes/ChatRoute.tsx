// The chat, with the composer's + menu: add a document or bank records, or
// start a calculation or a reconciliation. Uploads open their pages for now;
// they move into the chat itself once the interface is settled.
import { Calculator, FileUp, GitCompareArrows, ReceiptText } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { ChatPage } from '../features/tax/chat/ChatPage';
import { PlusTrigger } from '../features/tax/chat/Composer';
import { Dropdown, type DropdownOption } from '../shared/components/Dropdown';

type PlusAction = 'document' | 'records' | 'calculate' | 'reconcile';

const PLUS_OPTIONS: readonly DropdownOption<PlusAction>[] = [
  {
    value: 'document',
    label: 'Upload a document',
    description: 'Salary or withholding certificate, invoice, bank statement',
    icon: <FileUp size={17} aria-hidden />,
  },
  {
    value: 'records',
    label: 'Import bank records',
    description: 'CSV, XLSX or JSON export from your bank',
    icon: <ReceiptText size={17} aria-hidden />,
  },
  {
    value: 'calculate',
    label: 'Calculate tax',
    description: 'Income tax on a salary, by FinBot’s tested rules',
    icon: <Calculator size={17} aria-hidden />,
  },
  {
    value: 'reconcile',
    label: 'Reconcile records',
    description: 'Find missing, duplicate and mismatched payments',
    icon: <GitCompareArrows size={17} aria-hidden />,
  },
];

const DESTINATIONS: Record<PlusAction, string> = {
  document: '/documents',
  records: '/transactions',
  calculate: '/calculate',
  reconcile: '/reconciliation',
};

function PlusMenu() {
  const navigate = useNavigate();
  return (
    <Dropdown
      label="Add to the chat"
      heading="Add or start"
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
