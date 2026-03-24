import { useState } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import { X } from 'lucide-react';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';

// Required for react-pdf worker
pdfjs.GlobalWorkerOptions.workerSrc = `//cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.min.js`;

export default function CitationSplitScreen({ sourceUrl, pageNumber, onClose }) {
    const [numPages, setNumPages] = useState(null);

    return (
        <div className="fixed inset-0 z-[60] flex">
            {/* Dimmed left half — clicking closes */}
            <div className="w-1/2 bg-black/40 cursor-pointer" onClick={onClose} />

            {/* PDF panel slides in from right */}
            <div className="w-1/2 bg-white shadow-2xl flex flex-col animate-[slideInRight_0.3s_ease]">
                <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200 bg-gray-50">
                    <div>
                        <p className="font-semibold text-sm text-gray-800">Source Document</p>
                        <p className="text-xs text-gray-500">Page {pageNumber} of {numPages || '?'}</p>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-gray-200 rounded-lg">
                        <X size={18} />
                    </button>
                </div>
                <div className="flex-1 overflow-y-auto flex justify-center p-4 bg-gray-100">
                    <Document
                        file={sourceUrl}
                        onLoadSuccess={({ numPages }) => setNumPages(numPages)}
                        loading={<div className="text-gray-400 text-sm mt-10">Loading PDF…</div>}
                        error={<div className="text-red-500 text-sm mt-10">Failed to load PDF. Please ensure it is a valid PDF and the server allows access.</div>}
                    >
                        <Page
                            pageNumber={pageNumber}
                            width={Math.min(window.innerWidth * 0.45, 600)}
                            renderTextLayer={true}
                            renderAnnotationLayer={false}
                            className="shadow-md"
                        />
                    </Document>
                </div>
            </div>
        </div>
    );
}
