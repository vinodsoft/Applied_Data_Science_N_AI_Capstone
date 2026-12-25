import { useCallback, useEffect, useRef, useState } from "react";
import { Tabs, TabsContent } from "@/components/ui/tabs";
import { ChevronLeft, ChevronRight, FileText, RefreshCcw } from "lucide-react";

import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox"
import { FileService } from "@/services/FileService";
import { useApi } from "@/hooks/useApi";
import { InputGroupAddon } from "./ui/input-group";
import { Button } from "./ui/button";

import { Document as PdfDocument, Page as PdfPage, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/build/pdf.worker.min.mjs",
    import.meta.url,
).toString();

const originalContract = ``;

export interface Document {
  session_id:string;
  document_id: string;
  doc_name:string;
  original_name?: string;
  file_name?: string;
  page_count?: number;
}

export interface Option {
    label: string;
    value: string;
}
const DEFAULT_OPTION : Option = { label: "None", value: "" };
const document_list: Array<Document> = [];
const item_list : Array<Option> = [DEFAULT_OPTION];

const formatDocumentLabel = (name: string | undefined) => {
   const rawName = (name ?? "").trim();
   const lastDotIndex = rawName.lastIndexOf(".");
   const extension = lastDotIndex >= 0 ? rawName.slice(lastDotIndex) : "";
   const nameWithoutExtension = lastDotIndex >= 0 ? rawName.slice(0, lastDotIndex) : rawName;
   const maxLabelLength = 25;

   if (rawName.length <= maxLabelLength) {
       return rawName;
   }

   const baseLength = Math.max(8, maxLabelLength - extension.length - 1);
   return `${nameWithoutExtension.slice(0, baseLength).trimEnd()}…${extension}`;
};
 
const getDocumentPageText = (payload: unknown): string => {
   if (typeof payload === "string") {
       return payload;
   }

   if (!payload || typeof payload !== "object") {
       return originalContract;
   }

   const record = payload as Record<string, unknown>;
   const nestedValue = record.page_content ?? record.content ?? record.text ?? record.document_content ?? record.data;

   if (typeof nestedValue === "string") {
       return nestedValue;
   }

   if (nestedValue && typeof nestedValue === "object") {
      const nestedObject = nestedValue as Record<string, unknown>;
      const nestedDocumentContent = nestedObject.content ?? nestedObject.text ?? nestedObject.page_content ?? nestedObject.document_content;
      if (typeof nestedDocumentContent === "string") {
          return nestedDocumentContent;
      }
   }

   return originalContract;
};
 
interface LeftPanelProps {
    onSelectionChange?: (docId: string | null) => void;
    onBeforeSelection?: () => void;
}

export function LeftPanel({ onSelectionChange, onBeforeSelection }: LeftPanelProps) {
   
   const [activeView, setActiveView] = useState("raw");
   const [docList, setDocList] = useState<Array<Document>>(document_list);
   const [itemList, setItemList] = useState<Array<Option>>(item_list);
   const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
   const [currentPage, setCurrentPage] = useState(1);
   const [totalPages, setTotalPages] = useState(1);
   const [documentContent, setDocumentContent] = useState(originalContract);
   const [documentUrl, setDocumentUrl] = useState<string | null>(null);
   const [isLoadingDocuments, setIsLoadingDocuments] = useState(false);
//    const [selectedValue, setSelectedValue] = useState<string | null>(null)

   const { request: fetchDocumentsRequest } = useApi(FileService.fetchDocuments);
   const { request: fetchDocumentPageRequest } = useApi(FileService.fetchDocumentPage);
   const { request: fetchDocumentFileRequest } = useApi(FileService.fetchDocumentFile);
   const hasLoadedDocsRef = useRef(false);
   const documentUrlRef = useRef<string | null>(null);
   const selectedDocument = docList.find((doc) => doc.document_id === selectedDocId) ?? null;

   const clearDocumentUrl = useCallback(() => {
       if (documentUrlRef.current) {
           URL.revokeObjectURL(documentUrlRef.current);
           documentUrlRef.current = null;
       }
       setDocumentUrl(null);
   }, []);

   useEffect(() => () => {
       if (documentUrlRef.current) {
           URL.revokeObjectURL(documentUrlRef.current);
       }
   }, []);
   const loadDocumentPage = useCallback(async (docId: string, pageNo: number) => {
       try {
           const response = await fetchDocumentPageRequest(docId, pageNo);
           const nextDocumentContent = getDocumentPageText(response);
           setDocumentContent(nextDocumentContent);
           setCurrentPage(pageNo);

           const pageCountFromResponse = typeof response === "object" && response && "page_count" in response
               ? Number((response as Record<string, unknown>).page_count)
               : NaN;

           if (!Number.isNaN(pageCountFromResponse) && pageCountFromResponse > 0) {
               setTotalPages(pageCountFromResponse);
               return;
           }

           const normalizedSelectedDoc = docList.find((doc) => doc.document_id === docId);
           if (normalizedSelectedDoc?.page_count) {
               setTotalPages(Math.max(normalizedSelectedDoc.page_count, 1));
           }
       } catch (error) {
           console.error("Failed to fetch document page", error);
       }
   }, [docList, fetchDocumentPageRequest]);
 
   const handleDocumentSelection = useCallback((document_id:string | null) => {
         
       if (!document_id || document_id == 'None') {
           onBeforeSelection?.();
           setSelectedDocId(null);
           setCurrentPage(1);
           setTotalPages(1);
           setDocumentContent(originalContract);
           clearDocumentUrl();
           onSelectionChange?.(null);
           return;
       }
       const doc = docList.find((i) => i.document_id == document_id);
       console.log('handleDocumentSelection', doc);
       if(doc) {
           onBeforeSelection?.();
           setSelectedDocId(doc.document_id);
           onSelectionChange?.(doc.document_id);
           const nextTotalPages = Math.max(Number(doc.page_count ?? 1), 1);
           setTotalPages(nextTotalPages);
           setCurrentPage(1);
           setDocumentContent(originalContract);
           clearDocumentUrl();

           if (doc.file_name) {
               void fetchDocumentFileRequest(doc.file_name)
                   .then((blob) => {
                       if (!(blob instanceof Blob)) {
                           throw new Error("Document file API did not return a blob.");
                       }
                       const nextUrl = URL.createObjectURL(blob);
                       if (documentUrlRef.current) {
                           URL.revokeObjectURL(documentUrlRef.current);
                       }
                       documentUrlRef.current = nextUrl;
                       setDocumentUrl(nextUrl);
                   })
                   .catch((error) => console.error("Failed to fetch document file", error));
           }

           void loadDocumentPage(doc.document_id, 1);
       }
   }, [clearDocumentUrl, docList, fetchDocumentFileRequest, loadDocumentPage, onBeforeSelection, onSelectionChange]);

   const handlePageChange = useCallback((nextPage: number) => {
       if (!selectedDocId) {
           return;
       }

       const safePage = Math.min(Math.max(nextPage, 1), totalPages);
       if (safePage === currentPage) {
           return;
       }

       void loadDocumentPage(selectedDocId, safePage);
   }, [currentPage, loadDocumentPage, selectedDocId, totalPages]);
 
   const loadDocuments = useCallback(async () => {
        setIsLoadingDocuments(true);
        setDocList([]);
        setItemList([DEFAULT_OPTION]); 
        try {
            const response = await fetchDocumentsRequest();
            if (response?.doc_list) {
                const nextDocList = response.doc_list as Array<Document>;
                setDocList(nextDocList);
                const tmp:Array<Option> = nextDocList.map((i)=>{
                    return {
                        value: i.document_id,
                        label: formatDocumentLabel(i.original_name)
                    }
                })
                const full_list = [DEFAULT_OPTION, ...tmp];
                setItemList(full_list);
            }
        } catch (error) {
            console.error("Failed to fetch documents", error);
        } finally {
            setIsLoadingDocuments(false);
        }
   }, [fetchDocumentsRequest]);
 
   useEffect(() => {
       if (!hasLoadedDocsRef.current) {
           hasLoadedDocsRef.current = true;
           void loadDocuments();
       }
   }, [loadDocuments]);

   useEffect(() => {
       window.addEventListener("documents:updated", loadDocuments);
       return () => window.removeEventListener("documents:updated", loadDocuments);
   }, [loadDocuments]);

   return (
        // 1. Wrap the entire view page in the Tabs provider component
        <Tabs value={activeView} onValueChange={setActiveView} className="flex h-full min-h-0 flex-col p-0">
            <div className="h-12 bg-white  px-2 flex items-center justify-between shrink-0 gap-3">
                <div className="flex w-full max-w-[360px] items-center gap-2">
                    <Combobox
                        items={itemList} 
                        onValueChange={(item: Option | null) =>
                            handleDocumentSelection(item?.value ?? null)
                        }
                        >
                        <ComboboxInput placeholder="Select a document">
                            <InputGroupAddon>
                                <FileText size={16} />
                            </InputGroupAddon>             
                            {/* <InputGroupAddon align="inline-end">
                                <InputGroupButton size="icon-xs" variant="ghost" onClick={loadDocuments}>
                                    <RefreshCcw size={16} />
                                </InputGroupButton>
                            </InputGroupAddon>                */}
                        </ComboboxInput>
                        <ComboboxContent>
                            <ComboboxEmpty>No document found.</ComboboxEmpty>
                            <ComboboxList>
                            {(items) => (
                                <ComboboxItem key={items.value} value={items}>
                                {items.label}
                                </ComboboxItem>
                            )}
                            </ComboboxList>
                            
                        </ComboboxContent>
                    </Combobox>
                    <Button 
                        variant="secondary" 
                        size="icon"
                        type="button"
                        aria-label="Refresh available AI models"
                        title="Refresh available AI models"
                        disabled={isLoadingDocuments}
                        onClick={() => void loadDocuments()}
                    >
                        <RefreshCcw size={16} className={isLoadingDocuments ? 'animate-spin' : ''} />
                    </Button>
                </div>
                 {selectedDocument && (
                    <div className="flex items-center gap-3 border border-slate-300 rounded-md px-1 py-1 bg-white text-sm text-gray-600">
                        <button
                          type="button"
                          className="hover:text-gray-900 disabled:cursor-not-allowed disabled:opacity-40"
                          disabled={currentPage <= 1}
                          onClick={() => handlePageChange(currentPage - 1)}
                        >
                          <span aria-hidden="true"><ChevronLeft  size={16} /></span>
                        </button>
                        <span>Page {currentPage} of {totalPages}</span>
                        <button
                          type="button"
                          className="hover:text-gray-900 disabled:cursor-not-allowed disabled:opacity-40"
                          disabled={currentPage >= totalPages}
                          onClick={() => handlePageChange(currentPage + 1)}
                        >
                          <span aria-hidden="true"><ChevronRight  size={16} /></span>
                        </button>
                    </div>
                )}
            </div>
            <div className="flex h-full min-h-0 flex-1 px-2 mb-2">
                <div id="document-main-container" className="flex h-full min-h-0 w-full max-w-4xl flex-1 flex-col overflow-hidden rounded-xl bg-white p-3 leading-relaxed text-gray-800 shadow-sm">
 
                    <TabsContent value="raw" className="modern-scrollbar mt-0 flex min-h-0 flex-1 overflow-y-auto overflow-x-hidden focus-visible:outline-none">
                        {!selectedDocument ? (
                            <div className="flex min-h-0 flex-1 items-center justify-center p-6">
                                <div className="flex max-w-sm flex-col items-center rounded-xl border border-dashed border-slate-200 bg-white px-6 py-8 text-center shadow-xs">
                                    <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                                        <FileText className="h-5 w-5" />
                                    </div>
                                    <h3 className="text-sm font-semibold text-slate-900">
                                        {docList.length === 0
                                            ? "No Document Uploaded."
                                            : "No Document selected."}
                                    </h3>
                                    <p className="mt-1.5 text-xs leading-relaxed text-slate-500">
                                        {docList.length === 0
                                            ? "Upload a Contract Document to get Started"
                                            : "Select Document to get started"}
                                    </p>
                                </div>
                            </div>
                        ) : documentUrl ? (
                            <div className="flex w-full justify-center border-0">
                                <PdfDocument
                                    className="border-0"
                                    file={documentUrl}
                                    loading={<div className="p-6 text-sm text-slate-500">Loading document…</div>}
                                    onLoadSuccess={({ numPages }) => setTotalPages(numPages)}
                                    onLoadError={(error) => console.error("Failed to render PDF", error)}
                                >
                                    <PdfPage
                                        className="border-0 outline-none"
                                        pageNumber={currentPage}
                                        width={Math.min(760, document.documentElement?.clientWidth - 48 || 760)}
                                        loading={<div className="p-6 text-sm text-slate-500">Loading page…</div>}
                                    />
                                </PdfDocument>
                            </div>
                        ) : (
                            <pre className="m-0 w-full whitespace-pre-wrap break-words font-mono text-sm">
                                {documentContent}
                            </pre>
                        )}
                    </TabsContent>
 
                </div>
            </div> 
        </Tabs>
    );
}
