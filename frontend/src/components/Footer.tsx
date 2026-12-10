import { FooterAction } from './FooterAction';
import { ModelSelector } from './ModelSelector';
import type { CitationPayload } from '@/services/FileService';

interface FooterProps {
  selectedDocumentId: string | null;
  selectedPatches: number;
  anomaliesDetected: number;
  citations: CitationPayload[];
  selectedPatchIds: Record<string, boolean>;
}

export function Footer({ selectedDocumentId, selectedPatches, anomaliesDetected, citations, selectedPatchIds }: FooterProps) {
    return (
        <aside className="h-12 bottom-0 left-0 right-0 bg-white/95 backdrop-blur border-t border-slate-300/80 px-3 py-3.5 shadow-2xl flex items-center justify-between z-40" data-purpose="bulk-action-bar">
            <div className="flex items-center">
                <ModelSelector />
            </div>
            <FooterAction
                selectedDocumentId={selectedDocumentId}
                selectedPatches={selectedPatches}
                anomaliesDetected={anomaliesDetected}
                citations={citations}
                selectedPatchIds={selectedPatchIds}
            />
        </aside>
    )
}