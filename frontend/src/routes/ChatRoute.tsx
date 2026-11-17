// The chat, composed with the work other features own. The composer's + menu
// adds a document or bank records to the message (uploaded when it is sent), or adds one
// already uploaded; reconcile mode starts a run over the user's records. Each
// is linked to the conversation and shown in the thread as a card.
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FileText, FileUp, ReceiptText } from 'lucide-react';
import { useRef, useState } from 'react';

import {
  discardDocument,
  DOCUMENTS_QUERY_KEY,
  listDocuments,
  uploadDocument,
  type DocumentType,
} from '../features/documents/api/documentsApi';
import { documentTitle } from '../features/documents/documentWording';
import { listImports, uploadRecords } from '../features/reconciliation/api/importsApi';
import {
  DEFAULT_THRESHOLDS,
  listReconcilableDocuments,
  requestRun,
} from '../features/reconciliation/api/reconciliationApi';
import { badgeOf } from '../features/tax/chat/Attachments';
import { ChatPage, type ChatActions } from '../features/tax/chat/ChatPage';
import { PlusTrigger } from '../features/tax/chat/Composer';
import { Dropdown, type DropdownOption } from '../shared/components/Dropdown';
import { UserFacingError } from '../shared/lib/problemMessages';
import { ItemCard } from './chat/ItemCards';

const IMPORTS_QUERY_KEY = ['transaction-imports'] as const;
const RECENT_FILES = 6;

type UploadChoice = `upload:${DocumentType}` | 'records';
type PlusChoice = UploadChoice | `document:${string}` | `import:${string}`;

const UPLOADS: readonly DropdownOption<UploadChoice>[] = [
  {
    value: 'upload:SALARY_CERTIFICATE',
    label: 'Salary certificate',
    description: 'From your employer · PDF or photo',
    icon: <FileUp size={17} aria-hidden />,
  },
  {
    value: 'upload:WITHHOLDING_CERTIFICATE',
    label: 'Withholding certificate',
    description: 'Tax deducted at source · PDF or photo',
    icon: <FileUp size={17} aria-hidden />,
  },
  {
    value: 'upload:INVOICE',
    label: 'Invoice',
    description: 'For work you were paid for · PDF or photo',
    icon: <FileUp size={17} aria-hidden />,
  },
  {
    value: 'upload:BANK_STATEMENT',
    label: 'Bank statement',
    description: 'A scanned or PDF statement',
    icon: <FileUp size={17} aria-hidden />,
  },
  {
    value: 'records',
    label: 'Bank records file',
    description: 'CSV, XLSX or JSON export from your bank',
    icon: <ReceiptText size={17} aria-hidden />,
  },
];

const DOCUMENT_FILES = 'application/pdf,image/png,image/jpeg';
const RECORD_FILES = '.csv,.xlsx,.json,text/csv,application/json';

function PlusMenu({ actions }: { actions: ChatActions }) {
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [choice, setChoice] = useState<UploadChoice | null>(null);
  const documents = useQuery({ queryKey: DOCUMENTS_QUERY_KEY, queryFn: listDocuments });
  const imports = useQuery({ queryKey: IMPORTS_QUERY_KEY, queryFn: listImports });

  // A chosen file waits in the composer; it is uploaded when the message is sent.
  const stage = (file: File, chosen: UploadChoice) => {
    const isImage = file.type.startsWith('image/');
    actions.stage({
      id: `${file.name}-${String(Date.now())}`,
      name: file.name,
      label: UPLOADS.find((option) => option.value === chosen)?.label ?? 'File',
      badge: badgeOf(file.name),
      previewUrl: isImage ? URL.createObjectURL(file) : undefined,
      upload: async (taxYear) => {
        let linked: { kind: 'DOCUMENT' | 'TRANSACTION_IMPORT'; subjectId: string };
        if (chosen === 'records') {
          const preview = await uploadRecords(file);
          linked = { kind: 'TRANSACTION_IMPORT', subjectId: preview.transaction_import.import_id };
        } else {
          const documentType = chosen.slice('upload:'.length) as DocumentType;
          const document = await uploadDocument({ file, documentType, taxYear });
          linked = { kind: 'DOCUMENT', subjectId: document.document_id };
        }
        await queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY });
        await queryClient.invalidateQueries({ queryKey: IMPORTS_QUERY_KEY });
        return linked;
      },
    });
  };
  const add = (picked: string) => {
    const [kind, id = ''] = picked.split(':');
    actions.run(() => actions.attach(kind === 'document' ? 'DOCUMENT' : 'TRANSACTION_IMPORT', id));
  };

  const recent: DropdownOption<PlusChoice>[] = [
    ...(documents.data ?? [])
      .filter((document) => document.status !== 'DISCARDED')
      .slice(0, RECENT_FILES)
      .map((document) => ({
        value: `document:${document.document_id}` as const,
        label: documentTitle(document),
        description: 'Already uploaded · add it to this chat',
        icon: <FileText size={17} aria-hidden />,
      })),
    ...(imports.data ?? [])
      .filter((found) => found.status === 'IMPORTED' || found.status === 'AWAITING_MAPPING')
      .slice(0, RECENT_FILES)
      .map((found) => ({
        value: `import:${found.import_id}` as const,
        label: found.source_filename,
        description: 'Bank records already imported · add them to this chat',
        icon: <ReceiptText size={17} aria-hidden />,
      })),
  ];

  return (
    <>
      <input
        ref={input}
        type="file"
        hidden
        aria-label="File to add"
        accept={choice === 'records' ? RECORD_FILES : DOCUMENT_FILES}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = '';
          if (file !== undefined && choice !== null) {
            stage(file, choice);
          }
        }}
      />
      <Dropdown
        label="Add to the chat"
        heading="Upload to the chat"
        options={[...UPLOADS, ...recent]}
        onChoose={(value) => {
          if (value.startsWith('document:') || value.startsWith('import:')) {
            add(value);
            return;
          }
          setChoice(value as UploadChoice);
          // Let the accept list update before the picker opens.
          window.setTimeout(() => input.current?.click(), 0);
        }}
        triggerClassName="text-muted hover:bg-raised hover:text-ink flex h-9 w-9 items-center justify-center rounded-full transition-colors"
        trigger={(open) => <PlusTrigger open={open} />}
      />
    </>
  );
}

/** Reconcile mode: every confirmed certificate and invoice against every imported record set. */
async function reconcile(actions: ChatActions): Promise<void> {
  const [documents, imports] = await Promise.all([listReconcilableDocuments(), listImports()]);
  const importIds = imports.filter((found) => found.status === 'IMPORTED').map((f) => f.import_id);
  if (documents.length === 0 || importIds.length === 0) {
    throw new UserFacingError(
      'To reconcile, first add a confirmed certificate or invoice and your bank records with the + button.',
    );
  }
  const run = await requestRun({
    documentIds: documents.map((document) => document.document_id),
    importIds,
    thresholds: DEFAULT_THRESHOLDS,
  });
  await actions.attach('RECONCILIATION_RUN', run.run_id);
}

export function ChatRoute() {
  const queryClient = useQueryClient();
  return (
    <ChatPage
      plus={(actions) => <PlusMenu actions={actions} />}
      renderItem={(item) => <ItemCard item={item} />}
      deleteItem={async (item) => {
        await discardDocument(item.subject_id);
        await queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY });
      }}
      reconcile={reconcile}
    />
  );
}
