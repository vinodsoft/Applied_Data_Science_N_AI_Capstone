import { useRef, useState } from 'react';
import { Download, RefreshCcwDotIcon, X, Square } from 'lucide-react';
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { CompliancePdfDownload } from './CompliancePdfDownload';
import { Toast } from '@/components/ui/toast';
import {
    FileService,
    type CitationPayload,
    type RemediationResult,
} from '@/services/FileService';
import {
    Dialog,
    DialogBackdrop,
    DialogClose,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogPopup,
    DialogPortal,
    DialogTitle,
} from '@/components/ui/dialog';

interface FooterActionProps {
  selectedDocumentId: string | null;
  selectedPatches: number;
  anomaliesDetected: number;
  citations: CitationPayload[];
  selectedPatchIds: Record<string, boolean>;
}

export function FooterAction({ selectedDocumentId, selectedPatches, anomaliesDetected, citations, selectedPatchIds }: FooterActionProps) {
    const [isSubmitting, setIsSubmitting] = useState(false);
    const [isApplying, setIsApplying] = useState(false);
    const [isDialogOpen, setIsDialogOpen] = useState(false);
    const [remediations, setRemediations] = useState<RemediationResult[]>([]);
    const [status, setStatus] = useState<{ title: string; description: string; variant: 'default' | 'destructive' } | null>(null);
    const remediationAbortControllerRef = useRef<AbortController | null>(null);

    const severityStyles = {
        high: {
            strip: 'bg-red-500',
            badge: 'border-red-200 bg-red-50 text-red-700',
            border: 'border-dotted border-red-300',
        },
        medium: {
            strip: 'bg-amber-500',
            badge: 'border-amber-200 bg-amber-50 text-amber-700',
            border: 'border-dotted border-amber-300',
        },
        low: {
            strip: 'bg-emerald-500',
            badge: 'border-emerald-200 bg-emerald-50 text-emerald-700',
            border: 'border-dotted border-emerald-300',
        },
    };

    const handleExport = async () => {
        if (!selectedDocumentId || selectedPatches === 0) return;

        const patches = citations
            .filter((citation) => citation.severity !== 'none' && selectedPatchIds[citation.chunk_id])
            .map((citation) => ({
                chunk_id: citation.chunk_id,
                compliance_status: citation.compliance_status ?? 'issue_found',
                severity: citation.severity,
                original_clause: citation.original_clause,
                issues: citation.issues,
                reference_document_name: citation.reference_document_name,
                recommended_fix: citation.recommended_fix,
                confidence: citation.confidence,
            }));

        if (patches.length === 0) return;

        setIsSubmitting(true);
        setStatus(null);
        const abortController = new AbortController();
        remediationAbortControllerRef.current = abortController;
        try {
            const response = await FileService.applyRemediation({
                document_id: selectedDocumentId,
                patches,
            }, abortController.signal);

            if (!response.data.success) {
                throw new Error(response.data.message || 'Unable to prepare remediation patches.');
            }

            setRemediations(response.data.data.remediations.map((remediation) => ({ ...remediation })));
            setIsDialogOpen(true);
        } catch (error) {
            if (abortController.signal.aborted) {
                setStatus({
                    title: 'Generation stopped',
                    description: 'Revised contract generation was cancelled.',
                    variant: 'default',
                });
            } else {
                const message = error instanceof Error ? error.message : 'Unable to export the revised contract.';
                setStatus({ title: 'Export failed', description: message, variant: 'destructive' });
            }
        } finally {
            if (remediationAbortControllerRef.current === abortController) {
                remediationAbortControllerRef.current = null;
            }
            setIsSubmitting(false);
        }
    };

    const handleStopRemediationGeneration = async () => {
        if (!selectedDocumentId) return;

        remediationAbortControllerRef.current?.abort();

        try {
            await FileService.stopActivity({
                document_id: selectedDocumentId,
                activity: 'apply_remidiation',
            });
        } catch (error) {
            console.error('Failed to stop revised contract generation', error);
        }
    };

    const updatePatchedClause = (chunkId: string, patchedClause: string) => {
        setRemediations((current) => current.map((remediation) =>
            remediation.chunk_id === chunkId
                ? { ...remediation, patched_clause: patchedClause }
                : remediation,
        ));
    };

    const closeDialog = () => {
        setIsDialogOpen(false);
        setRemediations([]);
    };

    const handleApplyAndDownload = async () => {
        if (!selectedDocumentId || remediations.length === 0) return;

        setIsApplying(true);
        setStatus(null);
        try {
            const response = await FileService.applyDownload({
                document_id: selectedDocumentId,
                patches:remediations,
            });

            const disposition = response.headers['content-disposition'] as string | undefined;
            const filenameMatch = disposition?.match(/filename[^;=]*=((['"]).*?\2|[^;]+)/i);
            const filename = filenameMatch?.[1]?.replace(/^['"]|['"]$/g, '') || 'revised-contract.docx';
            const downloadUrl = window.URL.createObjectURL(response.data);
            const link = document.createElement('a');
            link.href = downloadUrl;
            link.download = filename;
            document.body.appendChild(link);
            link.click();
            link.remove();
            window.URL.revokeObjectURL(downloadUrl);

            closeDialog();
            setStatus({
                title: 'Revised contract downloaded',
                description: `${remediations.length} remediation${remediations.length === 1 ? '' : 's'} applied successfully.`,
                variant: 'default',
            });
        } catch (error) {
            const message = error instanceof Error ? error.message : 'Unable to apply and download the revised contract.';
            setStatus({ title: 'Download failed', description: message, variant: 'destructive' });
        } finally {
            setIsApplying(false);
        }
    };

    return (
        <div className="flex items-center space-x-3">
            {selectedDocumentId && anomaliesDetected > 0 && (
              <CompliancePdfDownload compliances={citations} />
            )}
            {selectedDocumentId && selectedPatches > 0 && anomaliesDetected > 0 && (
                isSubmitting ? (
                    <Button
                        type="button"
                        variant="destructive"
                        className="cursor-pointer"
                        onClick={handleStopRemediationGeneration}
                    >
                        <Square size={16} /> <span className="text-xs">Stop Revised Contract Generation</span>
                    </Button>
                ) : (
                    <Button className="cursor-pointer" onClick={handleExport}>
                        <RefreshCcwDotIcon />
                        <span className="text-xs">Generate Revised Contract</span>
                    </Button>
                )
            )}
            {status && <Toast title={status.title} description={status.description} variant={status.variant} position="top-center" swipeDirection="up" onClose={() => setStatus(null)} />}

            <Dialog open={isDialogOpen} onOpenChange={(open) => open ? setIsDialogOpen(true) : closeDialog()}>
                <DialogPortal>
                    <DialogBackdrop />
                    <DialogPopup className="flex max-h-[88vh] max-w-4xl flex-col overflow-hidden rounded-3xl">
                        <div className="shrink-0 border-b border-slate-200 px-6 py-5">
                            <div className="flex items-start justify-between gap-4">
                                <DialogHeader className="gap-1">
                                    <DialogTitle className="text-slate-950">Review revised contract</DialogTitle>
                                    <DialogDescription>Review and edit each remediation before applying it.</DialogDescription>
                                </DialogHeader>
                                <DialogClose onClick={closeDialog} className="h-8 w-8 shrink-0 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200">
                                    <X className="h-4 w-4" />
                                </DialogClose>
                            </div>
                        </div>

                        <div className="modern-scrollbar min-h-0 flex-1 overflow-y-auto p-6">
                            <div className="space-y-5">
                                {remediations.map((remediation, index) => {
                                    const styles = remediation.severity === 'high' || remediation.severity === 'medium' || remediation.severity === 'low'
                                        ? severityStyles[remediation.severity]
                                        : severityStyles.low;
                                    return (
                                        <section key={remediation.chunk_id} className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
                                            <div className="p-5">
                                                <div className="mb-4 flex items-center justify-between gap-3">
                                                    <div>
                                                        <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-slate-400">Patch {index + 1} of {remediations.length}</p>
                                                    </div>
                                                    <span className={`rounded-full border px-3 py-1 text-xs font-bold uppercase ${styles.badge}`}>
                                                        {remediation.severity} severity
                                                    </span>
                                                </div>

                                                <div className="mb-4 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3">
                                                    <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">Change Summary</p>
                                                    <p className="mt-1 text-sm leading-6 text-slate-700">{remediation.change_summary}</p>
                                                </div>

                                                <div className="space-y-4">
                                                    <div>
                                                        <p className="mb-2 text-[10px] font-bold uppercase tracking-wide text-slate-500">Original Clause</p>
                                                        <div className={`min-h-36 whitespace-pre-wrap rounded-xl border-2 ${styles.border} bg-slate-50/60 p-4 text-sm leading-6 text-slate-600`}>
                                                            {remediation.original_clause}
                                                        </div>
                                                    </div>
                                                    <div>
                                                        <p className="mb-2 text-[10px] font-bold uppercase tracking-wide text-slate-500">Patched Clause</p>
                                                        <Textarea
                                                            value={remediation.patched_clause}
                                                            onChange={(event) => updatePatchedClause(remediation.chunk_id, event.target.value)}
                                                            className={`min-h-36 resize-y rounded-xl border-2 bg-white p-4 text-sm leading-6 text-slate-800 ${styles.border}`}
                                                        />
                                                    </div>
                                                </div>
                                            </div>
                                        </section>
                                    );
                                })}
                            </div>
                        </div>

                        <DialogFooter className="shrink-0 border-t border-slate-200 bg-slate-50/80 px-6 py-4">
                            <Button type="button" variant="outline" className="cursor-pointer" onClick={closeDialog} disabled={isApplying}>
                                Cancel
                            </Button>
                            <Button type="button" className="cursor-pointer" onClick={handleApplyAndDownload} disabled={isApplying || remediations.length === 0}>
                                <Download className="h-4 w-4" />
                                {isApplying ? 'Applying...' : 'Apply & Download'}
                            </Button>
                        </DialogFooter>
                    </DialogPopup>
                </DialogPortal>
            </Dialog>
        </div>
    )
}