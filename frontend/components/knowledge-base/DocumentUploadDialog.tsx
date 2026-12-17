"use client";

import { ChangeEvent, DragEvent, FormEvent, useState } from "react";
import { FileUp, Upload, X } from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import { uploadKnowledgeDocument } from "@/lib/api";
import { KnowledgeCategory, KnowledgeDocumentItem } from "@/lib/types";

const ALLOWED_EXTENSIONS = [".pdf", ".txt", ".md", ".docx"];
const CATEGORIES: KnowledgeCategory[] = [
  "FAQ",
  "Payments",
  "Account",
  "Technical",
  "Policy",
  "Other",
];

interface DocumentUploadDialogProps {
  open: boolean;
  onClose: () => void;
  onUploaded: (doc: KnowledgeDocumentItem, message: string) => void;
}

function stripExtension(filename: string): string {
  const dot = filename.lastIndexOf(".");
  if (dot <= 0) return filename;
  return filename.slice(0, dot).replace(/[-_]+/g, " ").trim();
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DocumentUploadDialog({
  open,
  onClose,
  onUploaded,
}: DocumentUploadDialogProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState<KnowledgeCategory | "">("Policy");
  const [isDragging, setIsDragging] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  function validateAndSelectFile(file: File | null) {
    setError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = file.name.toLowerCase();
    const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!hasAllowedExt) {
      setError("Unsupported file type. Upload a .pdf, .txt, .md, or .docx document.");
      return;
    }
    if (file.size === 0) {
      setError("The selected file is empty.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError("File exceeds the 10 MB upload limit.");
      return;
    }
    setSelectedFile(file);
    if (!title.trim()) {
      setTitle(stripExtension(file.name).slice(0, 200));
    }
  }

  function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    validateAndSelectFile(e.target.files?.[0] ?? null);
  }

  function handleDrop(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    setIsDragging(false);
    validateAndSelectFile(e.dataTransfer.files?.[0] ?? null);
  }

  function handleResetAndClose() {
    if (isSubmitting) return;
    setSelectedFile(null);
    setTitle("");
    setDescription("");
    setCategory("Policy");
    setError(null);
    onClose();
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (isSubmitting) return;
    setError(null);

    if (!selectedFile) {
      setError("Select a PDF, TXT, Markdown, or DOCX document to upload.");
      return;
    }
    const trimmedTitle = title.trim();
    if (trimmedTitle.length < 2) {
      setError("Enter a descriptive document title (at least 2 characters).");
      return;
    }

    setIsSubmitting(true);
    try {
      const response = await uploadKnowledgeDocument({
        file: selectedFile,
        title: trimmedTitle,
        description: description.trim() || undefined,
        category,
      });
      setSelectedFile(null);
      setTitle("");
      setDescription("");
      setCategory("Policy");
      onUploaded(response.document, response.message);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Document upload and indexing failed."
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="upload-kb-dialog-title"
    >
      <div className="w-full max-w-lg rounded-lg border border-[#E4E7EC] bg-white shadow-lg">
        <div className="flex items-center justify-between border-b border-[#E4E7EC] px-5 py-4">
          <div>
            <h2
              id="upload-kb-dialog-title"
              className="text-base font-semibold text-[#17212B]"
            >
              Upload Knowledge Document
            </h2>
            <p className="mt-0.5 text-xs text-[#667085]">
              Supported: .pdf, .txt, .md, .docx up to 10 MB. Uploaded docs start as Indexed until published.
            </p>
          </div>
          <button
            type="button"
            onClick={handleResetAndClose}
            disabled={isSubmitting}
            aria-label="Close upload dialog"
            className="rounded p-1 text-[#667085] hover:bg-[#F2F4F7] hover:text-[#17212B] disabled:opacity-50"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 px-5 py-4">
          {error && (
            <InlineAlert variant="error" title="Upload error" message={error} />
          )}

          <div>
            <label
              htmlFor="kb-file-input"
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-4 py-6 text-center transition-colors ${
                isDragging
                  ? "border-[#285779] bg-[#EEF4F8]"
                  : "border-[#D0D5DD] bg-[#F7F8FA] hover:border-[#285779]"
              }`}
            >
              <FileUp className="h-6 w-6 text-[#285779]" aria-hidden="true" />
              <p className="mt-2 text-xs font-medium text-[#17212B]">
                {selectedFile
                  ? `${selectedFile.name} (${formatBytes(selectedFile.size)})`
                  : "Click to choose a file or drag and drop here"}
              </p>
              <p className="mt-1 text-[11px] text-[#667085]">
                Text PDF, UTF-8 TXT/Markdown, or Word DOCX
              </p>
              <input
                id="kb-file-input"
                type="file"
                accept=".pdf,.txt,.md,.docx"
                onChange={handleFileChange}
                disabled={isSubmitting}
                className="sr-only"
              />
            </label>
          </div>

          <div>
            <label
              htmlFor="kb-doc-title"
              className="block text-xs font-medium text-[#17212B]"
            >
              Title <span className="text-[#B42318]">*</span>
            </label>
            <input
              id="kb-doc-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              maxLength={200}
              required
              disabled={isSubmitting}
              placeholder="e.g., Duplicate Card Charge Refund Policy"
              className="mt-1 w-full rounded-md border border-[#D0D5DD] px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            />
          </div>

          <div>
            <label
              htmlFor="kb-doc-category"
              className="block text-xs font-medium text-[#17212B]"
            >
              Category
            </label>
            <select
              id="kb-doc-category"
              value={category}
              onChange={(e) =>
                setCategory(e.target.value as KnowledgeCategory | "")
              }
              disabled={isSubmitting}
              className="mt-1 w-full rounded-md border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="">Uncategorized</option>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="kb-doc-description"
              className="block text-xs font-medium text-[#17212B]"
            >
              Description (optional)
            </label>
            <textarea
              id="kb-doc-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              maxLength={2000}
              rows={2}
              disabled={isSubmitting}
              placeholder="Brief summary for Admins reviewing this policy document..."
              className="mt-1 w-full rounded-md border border-[#D0D5DD] px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            />
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-[#E4E7EC] pt-3">
            <button
              type="button"
              onClick={handleResetAndClose}
              disabled={isSubmitting}
              className="rounded-md border border-[#D0D5DD] bg-white px-3.5 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting || !selectedFile}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:cursor-not-allowed disabled:opacity-60"
            >
              <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isSubmitting ? "Extracting & Indexing..." : "Upload & Index"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
