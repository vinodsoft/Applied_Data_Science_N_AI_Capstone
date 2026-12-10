interface SelectedPatchProps {
  selectedDocumentId: string | null;
  selectedPatches: number;
  anomaliesDetected: number;
}

export function SelectedPatch({ selectedDocumentId, selectedPatches, anomaliesDetected }: SelectedPatchProps) {
    if(!selectedDocumentId) {
        return (
            <div className="flex items-center justify-center space-x-3 space-y-3 bg-white">
                <div>
                    <p className="text-[10px] font-bold text-slate-900">0 anomalies detected. Upload/Select a document to begin</p>
                </div>
            </div>
        )
    }
    if(selectedDocumentId && selectedPatches === 0) {
        return (
            <div className="flex items-center justify-center space-x-3 space-y-3 bg-white">
                <div>
                    <p className="text-[10px] font-bold text-slate-900">0 patches selected out of {anomaliesDetected} anomalies.</p>
                </div>
            </div>
        )
    }
    return (
        <div className="flex items-center justify-center space-x-3 space-y-3 bg-white">
            <div>
                <p className="text-[10px] font-bold text-slate-900">{selectedPatches} patch selected out of {anomaliesDetected} anomalies</p>
            </div>
        </div>
    )
}