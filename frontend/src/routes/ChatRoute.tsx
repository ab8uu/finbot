import { useQueryClient } from '@tanstack/react-query';
import { FileUp } from 'lucide-react';
import { useRef } from 'react';

import {
  discardDocument,
  DOCUMENTS_QUERY_KEY,
  uploadDocument,
} from '../features/documents/api/documentsApi';
import {
  IMPORTS_QUERY_KEY,
  listImports,
  uploadRecords,
} from '../features/reconciliation/api/importsApi';
import {
  DEFAULT_THRESHOLDS,
  listReconcilableDocuments,
  requestRun,
} from '../features/reconciliation/api/reconciliationApi';
import { badgeOf } from '../features/tax/chat/Attachments';
import { ChatPage, type ChatActions } from '../features/tax/chat/ChatPage';
import { PlusTrigger } from '../features/tax/chat/Composer';
import { Dropdown } from '../shared/components/Dropdown';
import { UserFacingError } from '../shared/lib/problemMessages';
import { ItemCard } from './chat/ItemCards';

const ACCEPTED_FILES =
  'application/pdf,image/png,image/jpeg,.csv,.xlsx,.json,text/csv,application/json';
const RECORD_FILE = /\.(csv|xlsx|json)$/i;

function PlusMenu({ actions }: { actions: ChatActions }) {
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);

  const stage = (file: File) => {
    const isRecords = RECORD_FILE.test(file.name);
    const isImage = file.type.startsWith('image/');
    actions.stage({
      id: `${file.name}-${String(Date.now())}`,
      name: file.name,
      label: isRecords ? 'Bank records' : 'Document',
      badge: badgeOf(file.name),
      previewUrl: isImage ? URL.createObjectURL(file) : undefined,
      upload: async (taxYear) => {
        let linked: { kind: 'DOCUMENT' | 'TRANSACTION_IMPORT'; subjectId: string };
        if (isRecords) {
          const preview = await uploadRecords(file);
          linked = { kind: 'TRANSACTION_IMPORT', subjectId: preview.transaction_import.import_id };
        } else {
          const document = await uploadDocument({ file, taxYear });
          linked = { kind: 'DOCUMENT', subjectId: document.document_id };
        }
        await queryClient.invalidateQueries({ queryKey: DOCUMENTS_QUERY_KEY });
        await queryClient.invalidateQueries({ queryKey: IMPORTS_QUERY_KEY });
        return linked;
      },
    });
  };

  return (
    <>
      <input
        ref={input}
        type="file"
        hidden
        aria-label="File to add"
        accept={ACCEPTED_FILES}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = '';
          if (file !== undefined) {
            stage(file);
          }
        }}
      />
      <Dropdown
        label="Add to the chat"
        options={[
          {
            value: 'upload',
            label: 'Upload a document',
            description: 'Certificate, invoice, statement or bank export · FinBot works out which',
            icon: <FileUp size={17} aria-hidden />,
          },
        ]}
        onChoose={() => {
          window.setTimeout(() => input.current?.click(), 0);
        }}
        triggerClassName="text-muted hover:bg-raised hover:text-ink flex h-9 w-9 items-center justify-center rounded-full transition-colors"
        trigger={(open) => <PlusTrigger open={open} />}
      />
    </>
  );
}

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
