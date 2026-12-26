import { useRef, useState } from 'react';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogBackdrop,
  DialogClose,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogPopup,
  DialogPortal,
  DialogTrigger,
} from '@/components/ui/dialog';
import { FileText, PlusIcon, Upload, UploadCloud, X } from 'lucide-react';

import { Toast } from '@/components/ui/toast';
import { FileService } from '@/services/FileService';
import { useApi } from '@/hooks/useApi';

const MAX_FILE_SIZE_MB = Number(import.meta.env.VITE_MAX_FILE_SIZE_MB || '5');
const ALLOWED_TYPES = (import.meta.env.VITE_ALLOWED_TYPES || '').split(',');

const formatFileSize = (bytes: number) => {
  if (bytes === 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** index;
  return `${value.toFixed(value >= 10 || index === 0 ? 0 : 1)} ${units[index]}`;
};

export function UploadDocumentForm() {
  const [isOpen, setIsOpen] = useState<boolean>(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [statusAlert, setStatusAlert] = useState<{
    title: string;
    description?: string;
    variant: 'default' | 'destructive';
  } | null>(null);
  const [uploadResponse, setUploadResponse] = useState<{
    title: string;
    description?: string;
    variant: 'default' | 'destructive';
  } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const uploadApi = useApi((file: File) => FileService.uploadFile(file));

  const resetForm = () => {
    setSelectedFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleDialogChange = (open: boolean) => {
    setIsOpen(open);
    if (!open) {
      if (!uploadApi.isLoading) {
        resetForm();
      }
      setStatusAlert(null);
    }
  };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setStatusAlert(null);

    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);

    if (event.target.files && event.target.files.length > 0) {
      const file = event.target.files[0];
      // 1. Validate File Format Type using parsed Env array
      if (!ALLOWED_TYPES.includes(file.type)) {
        setStatusAlert({
          title: 'Invalid file type',
          description: 'The selected format is not allowed.',
          variant: 'destructive',
        });
        resetForm();
        return;
      }
      // 2. Validate File Size Capacity using parsed Env number
      const fileSizeInMB = file.size / (1024 * 1024);
      if (fileSizeInMB > MAX_FILE_SIZE_MB) {
        const message = `File is too large! Maximum limit is ${MAX_FILE_SIZE_MB}MB.`;
        setStatusAlert({
          title: 'File too large',
          description: message,
          variant: 'destructive',
        });
        resetForm();
        return;
      }
      setSelectedFile(file);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setUploadResponse(null);
    try {
      const result = await uploadApi.request(selectedFile);
      console.log('Upload result:', result);
      if(!result?.success) {
        throw new Error(result?.error || 'Upload failed');
      }
      setUploadResponse({
        title: 'Upload completed successfully!',
        description: result?.file_path ? 'Your document is now available for analysis.' : 'Your document has been uploaded successfully.',
        variant: 'default',
      });
      window.dispatchEvent(new CustomEvent('documents:updated'));
      console.log('File destination:', result?.file_path  ?? 'No file path returned');
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Something went wrong while uploading document';
      setUploadResponse({
        title: 'Upload failed',
        description: errorMessage,
        variant: 'destructive',
      });
    } finally {
      resetForm();
    }
  };

  const isAnyActionPending = uploadApi.isLoading;

  const handleInteraction = (event: React.MouseEvent<HTMLButtonElement> | React.KeyboardEvent<HTMLButtonElement>) => {
    if (event.type === 'click' || ('key' in event && event.key === 'Enter')) {
      event.preventDefault();
      resetForm();
    }
  };

  return (
    <>
    <Dialog open={isOpen} onOpenChange={handleDialogChange}>
      <DialogTrigger render={<Button aria-label="Upload document" title="Upload document"><PlusIcon/><span className="hidden sm:inline">Upload Document</span></Button>} />
      <DialogPortal>
        <DialogBackdrop />
        <DialogPopup className="overflow-hidden">
          <div className="border-b border-slate-200 p-5">
            <div className="flex items-start justify-between gap-3">
              {/* <DialogHeader className="gap-1">
                <DialogTitle>Upload a document</DialogTitle>
                <DialogDescription>Attach one contract document to begin analysis.</DialogDescription>
              </DialogHeader>
              <DialogClose className="h-8 w-8 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200">
                <X className="h-4 w-4" />
              </DialogClose> */}

              <DialogHeader className="gap-1">
                <div className="mb-1 flex items-center gap-2 text-indigo-600">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 ring-1 ring-indigo-100">
                    <Upload size={16} />
                  </div>
                  <span className="text-[16px] font-bold">Upload a document</span>
                </div>
                <DialogDescription>Attach one contract document to begin analysis.</DialogDescription>
              </DialogHeader>
              <DialogClose className="h-9 w-9 shrink-0 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200">
                <X className="h-4 w-4" />
              </DialogClose>

            </div>
          </div>

          <div className="space-y-4 p-5">
            <label
              htmlFor="doc-upload"
              className="flex cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50 px-4 py-8 text-center transition-all hover:border-indigo-300 hover:bg-indigo-50/50"
            >
              <input
                id="doc-upload"
                ref={fileInputRef}
                type="file"
                accept=".pdf,.doc,.docx,.txt"
                className="sr-only"
                onChange={handleFileChange}
              />

              <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
                <UploadCloud className="h-5 w-5 text-indigo-600" />
              </div>

              <div>
                <p className="text-sm font-semibold text-slate-800">
                  {selectedFile ? 'Replace file' : 'Drop a single file here'}
                </p>
                <p className="mt-1 text-xs text-slate-500">PDF, DOCX, or TXT up to 20 MB</p>
              </div>

              <Button type="button" variant="outline" className="pointer-events-none mt-1 select-none border-slate-200 bg-white text-slate-700 shadow-sm">
                Browse files
              </Button>
            </label>
            
            

              {statusAlert && (
                <Toast
                  title={statusAlert.title}
                  description={statusAlert.description}
                  variant={statusAlert.variant}
                  swipeDirection="up"
                  onClose={() => setStatusAlert(null)}
                />
              )}
            {selectedFile && (
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white text-emerald-600 shadow-sm ring-1 ring-emerald-100">
                    <FileText className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1 max-w-85">
                    <p className="truncate text-sm font-medium text-slate-800 w-75">{selectedFile.name}</p>
                    <p className="text-xs text-slate-500">
                      {formatFileSize(selectedFile.size)} • Ready to upload
                    </p>
                  </div>
                  <Button variant="outline" size="icon" onClick={handleInteraction} onKeyDown={handleInteraction} className="cursor-pointer">
                    <X className="text-red-500"/>
                  </Button>
                </div>
              </div>
            )}
            {/* VISUAL PROGRESS TRACKER BAR */}
            {uploadApi.isLoading && (
              <div className="w-full bg-gray-200 rounded-full h-2.5 dark:bg-gray-700 mt-2">
                <div 
                  className="bg-blue-600 h-2.5 rounded-full transition-all duration-150 ease-out" 
                  style={{ width: `${uploadApi.uploadProgress}%` }}
                />
                <p className="text-xs text-right text-gray-500 mt-1">Uploading: {uploadApi.uploadProgress}%</p>
              </div>
            )}
          </div>

          <DialogFooter className="border-t border-slate-200 bg-slate-50/80 px-5 py-4">
            {/* <DialogClose className="border-slate-200 bg-white text-slate-600 hover:bg-slate-100 cursor-pointer">
              Cancel
            </DialogClose> */}
            <DialogClose render={<Button type="button" variant="outline" className="cursor-pointer">Close</Button>} />
            <Button 
              onClick={handleUpload}
              className="cursor-pointer"
              type="button"
              disabled={isAnyActionPending || !selectedFile}
            >
              Upload Document
            </Button>
          </DialogFooter>
        </DialogPopup>
      </DialogPortal>
    </Dialog>
    {uploadResponse && (
      <Toast
        key={`${uploadResponse.title}-${uploadResponse.description}`}
        title={uploadResponse.title}
        description={uploadResponse.description}
        variant={uploadResponse.variant}
        position="top-right"
        swipeDirection="up"
        onClose={() => setUploadResponse(null)}
      />
    )}
    </>
  );
}
