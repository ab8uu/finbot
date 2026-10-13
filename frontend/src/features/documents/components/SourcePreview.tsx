// UC-06 step 4: the page the value was read from, with its region outlined,
// so the user can check rather than guess. Without layout data (E2.4) the
// field stays editable and this view simply says so.
import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';

import type { DocumentField } from '../api/documentsApi';
import { getPageImage } from '../api/documentsApi';
import { fieldLabel } from '../documentWording';

type Region = NonNullable<DocumentField['source_region']>;

const percent = (fraction: number) => `${String(fraction * 100)}%`;

export function SourcePreview({ documentId, field }: { documentId: string; field: DocumentField }) {
  const region = field.source_region;
  if (region === null) {
    return (
      <p className="rounded bg-gray-50 p-3 text-gray-700">
        FinBot could not record where this value is on the page, so it cannot be shown beside it.
        You can still check and correct it.
      </p>
    );
  }
  return <RegionOnPage documentId={documentId} region={region} label={fieldLabel(field.name)} />;
}

function RegionOnPage({
  documentId,
  region,
  label,
}: {
  documentId: string;
  region: Region;
  label: string;
}) {
  // The image is fetched with the session's token and shown through an object URL,
  // revoked when the preview goes away. Not cached: the URL dies with the component.
  const page = useQuery({
    queryKey: ['documents', documentId, 'page', region.page],
    queryFn: async () => URL.createObjectURL(await getPageImage(documentId, region.page)),
    gcTime: 0,
  });
  const url = page.data ?? null;

  useEffect(
    () => () => {
      if (url !== null) {
        URL.revokeObjectURL(url);
      }
    },
    [url],
  );

  if (page.isError) {
    return <p role="alert">The page image could not be loaded.</p>;
  }
  if (url === null) {
    return <p role="status">Loading the page…</p>;
  }
  return (
    <figure className="space-y-2">
      <div className="relative">
        <img src={url} alt={`Page ${String(region.page)} of the document`} className="w-full" />
        <div
          data-testid="source-region"
          aria-hidden="true"
          className="absolute border-4 border-amber-500 bg-amber-200/30"
          style={{
            left: percent(region.x),
            top: percent(region.y),
            width: percent(region.width),
            height: percent(region.height),
          }}
        />
      </div>
      <figcaption className="text-sm text-gray-600">{`Where "${label}" was read`}</figcaption>
    </figure>
  );
}
