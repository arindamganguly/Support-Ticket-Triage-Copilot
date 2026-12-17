"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Archive,
  CheckCircle2,
  Eye,
  FileText,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { EmptyState, InlineAlert } from "@/components/ui/feedback";
import {
  archiveKnowledgeDocument,
  deleteKnowledgeDocument,
  fetchKnowledgeDocumentPreview,
  fetchKnowledgeDocuments,
  publishKnowledgeDocument,
  reindexKnowledgeDocument,
  updateKnowledgeDocument,
} from "@/lib/api";
import {
  KnowledgeCategory,
  KnowledgeDocumentItem,
  KnowledgeDocumentPreviewResponse,
  KnowledgeDocumentStatus,
} from "@/lib/types";
import { DocumentUploadDialog } from "./DocumentUploadDialog";

const CATEGORIES: KnowledgeCategory[] = [
  "FAQ",
  "Payments",
  "Account",
  "Technical",
  "Policy",
  "Other",
];

const STATUSES: KnowledgeDocumentStatus[] = [
  "PUBLISHED",
  "INDEXED",
  "PROCESSING",
  "ARCHIVED",
  "FAILED",
];

function formatDateTime(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function StatusBadge({ status }: { status: KnowledgeDocumentStatus }) {
  const styles: Record<KnowledgeDocumentStatus, string> = {
    PUBLISHED: "border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]",
    INDEXED: "border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]",
    PROCESSING: "border-[#E4E7EC] bg-[#F2F4F7] text-[#475467]",
    ARCHIVED: "border-[#F5D0A9] bg-[#FEF6EE] text-[#B54708]",
    FAILED: "border-[#FECDCA] bg-[#FEF3F2] text-[#B42318]",
  };
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-semibold ${styles[status]}`}
    >
      {status}
    </span>
  );
}

export function AdminKnowledgeBase() {
  const [items, setItems] = useState<KnowledgeDocumentItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<KnowledgeDocumentStatus | "">("");
  const [categoryFilter, setCategoryFilter] = useState<KnowledgeCategory | "">("");
  const [isLoading, setIsLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [banner, setBanner] = useState<{
    variant: "success" | "error";
    title: string;
    message: string;
  } | null>(null);

  const [uploadOpen, setUploadOpen] = useState(false);

  // Preview modal state
  const [previewData, setPreviewData] =
    useState<KnowledgeDocumentPreviewResponse | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);

  // Edit modal state
  const [editingDoc, setEditingDoc] = useState<KnowledgeDocumentItem | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDescription, setEditDescription] = useState("");
  const [editCategory, setEditCategory] = useState<KnowledgeCategory | "">("");
  const [isSavingEdit, setIsSavingEdit] = useState(false);

  // Delete confirmation modal state
  const [deletingDoc, setDeletingDoc] = useState<KnowledgeDocumentItem | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const loadDocuments = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await fetchKnowledgeDocuments({
        page,
        pageSize: 10,
        status: statusFilter,
        category: categoryFilter,
        search: appliedSearch,
      });
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(Math.max(1, res.total_pages));
    } catch (err) {
      setBanner({
        variant: "error",
        title: "Failed to load Knowledge Base",
        message:
          err instanceof Error ? err.message : "Could not load documents.",
      });
    } finally {
      setIsLoading(false);
    }
  }, [page, statusFilter, categoryFilter, appliedSearch]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  function handleSearchSubmit(e: FormEvent) {
    e.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  }

  async function handlePreview(doc: KnowledgeDocumentItem) {
    setPreviewLoading(true);
    setPreviewData({
      id: doc.id,
      title: doc.title,
      status: doc.status,
      version: doc.version,
      chunk_count: doc.chunk_count,
      total_characters: 0,
      truncated: false,
      preview_text: "",
    });
    try {
      const res = await fetchKnowledgeDocumentPreview(doc.id);
      setPreviewData(res);
    } catch (err) {
      setPreviewData(null);
      setBanner({
        variant: "error",
        title: "Preview failed",
        message: err instanceof Error ? err.message : "Unable to load preview.",
      });
    } finally {
      setPreviewLoading(false);
    }
  }

  function openEditModal(doc: KnowledgeDocumentItem) {
    setEditingDoc(doc);
    setEditTitle(doc.title);
    setEditDescription(doc.description || "");
    setEditCategory(doc.category || "");
  }

  async function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editingDoc || isSavingEdit) return;
    setIsSavingEdit(true);
    try {
      const res = await updateKnowledgeDocument(editingDoc.id, {
        title: editTitle.trim(),
        description: editDescription.trim() || null,
        category: editCategory || null,
      });
      setEditingDoc(null);
      setBanner({
        variant: "success",
        title: "Document updated",
        message: res.message,
      });
      await loadDocuments();
    } catch (err) {
      setBanner({
        variant: "error",
        title: "Update failed",
        message: err instanceof Error ? err.message : "Failed to save changes.",
      });
    } finally {
      setIsSavingEdit(false);
    }
  }

  async function handleLifecycleAction(
    doc: KnowledgeDocumentItem,
    action: "publish" | "archive" | "reindex"
  ) {
    if (busyId) return;
    setBusyId(doc.id);
    setBanner(null);
    try {
      const res =
        action === "publish"
          ? await publishKnowledgeDocument(doc.id)
          : action === "archive"
          ? await archiveKnowledgeDocument(doc.id)
          : await reindexKnowledgeDocument(doc.id);
      setBanner({
        variant: "success",
        title:
          action === "publish"
            ? "Document published"
            : action === "archive"
            ? "Document archived"
            : "Document re-indexed",
        message: res.message,
      });
      await loadDocuments();
    } catch (err) {
      setBanner({
        variant: "error",
        title: "Action failed",
        message:
          err instanceof Error ? err.message : "Could not update document.",
      });
    } finally {
      setBusyId(null);
    }
  }

  async function handleConfirmDelete() {
    if (!deletingDoc || isDeleting) return;
    setIsDeleting(true);
    setBanner(null);
    try {
      const res = await deleteKnowledgeDocument(deletingDoc.id);
      setDeletingDoc(null);
      setBanner({
        variant: "success",
        title: "Document deleted",
        message: res.message,
      });
      await loadDocuments();
    } catch (err) {
      setBanner({
        variant: "error",
        title: "Delete failed",
        message:
          err instanceof Error ? err.message : "Failed to delete document.",
      });
    } finally {
      setIsDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-[#17212B]">
            Knowledge Base Documents
          </h2>
          <p className="mt-1 text-sm text-[#475467]">
            Upload, preview, publish, re-index, or archive official support guides used by RAG ticket assistance.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setUploadOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          <span>Upload Document</span>
        </button>
      </div>

      {banner && (
        <InlineAlert
          variant={banner.variant}
          title={banner.title}
          message={banner.message}
        />
      )}

      {/* Search & Filters */}
      <section className="rounded-lg border border-[#E4E7EC] bg-white p-4">
        <form
          onSubmit={handleSearchSubmit}
          className="grid grid-cols-1 gap-3 md:grid-cols-12"
        >
          <div className="relative md:col-span-5">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#667085]"
              aria-hidden="true"
            />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search title, filename, or description..."
              aria-label="Search documents"
              className="w-full rounded-md border border-[#D0D5DD] py-2 pl-9 pr-3 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            />
          </div>

          <div className="md:col-span-3">
            <select
              value={statusFilter}
              onChange={(e) => {
                setPage(1);
                setStatusFilter(e.target.value as KnowledgeDocumentStatus | "");
              }}
              aria-label="Filter by status"
              className="w-full rounded-md border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="">All statuses</option>
              {STATUSES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <select
              value={categoryFilter}
              onChange={(e) => {
                setPage(1);
                setCategoryFilter(e.target.value as KnowledgeCategory | "");
              }}
              aria-label="Filter by category"
              className="w-full rounded-md border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="">All categories</option>
              {CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div className="flex gap-2 md:col-span-2">
            <button
              type="submit"
              className="w-full rounded-md border border-[#D0D5DD] bg-[#F7F8FA] px-3 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#EAECF0]"
            >
              Apply
            </button>
          </div>
        </form>
      </section>

      {/* Documents List */}
      {isLoading ? (
        <div className="rounded-lg border border-[#E4E7EC] bg-white p-6">
          <div className="animate-pulse space-y-3">
            <div className="h-5 w-48 rounded bg-[#E4E7EC]" />
            <div className="h-12 rounded bg-[#F2F4F7]" />
            <div className="h-12 rounded bg-[#F2F4F7]" />
            <div className="h-12 rounded bg-[#F2F4F7]" />
          </div>
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No Knowledge Base documents found"
          description="Upload a PDF, TXT, Markdown, or DOCX document and publish it so Agents can search and cite verified answers."
          actions={
            <button
              type="button"
              onClick={() => setUploadOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661]"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Upload First Document</span>
            </button>
          }
        />
      ) : (
        <section className="rounded-lg border border-[#E4E7EC] bg-white">
          <div className="hidden overflow-x-auto md:block">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[#E4E7EC] bg-[#F7F8FA] text-xs font-semibold text-[#475467]">
                  <th className="px-4 py-3">Document</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Version / Chunks</th>
                  <th className="px-4 py-3">Updated</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E7EC]">
                {items.map((doc) => {
                  const isBusy = busyId === doc.id;
                  return (
                    <tr key={doc.id} className="hover:bg-[#F9FAFB]">
                      <td className="px-4 py-3.5 align-top">
                        <div className="font-medium text-[#17212B]">
                          {doc.title}
                        </div>
                        <div className="mt-0.5 text-xs text-[#667085]">
                          {doc.original_filename} &middot; {formatBytes(doc.file_size)}
                        </div>
                        {doc.description && (
                          <p className="mt-1 line-clamp-2 max-w-md text-xs text-[#475467]">
                            {doc.description}
                          </p>
                        )}
                        {doc.error_message && (
                          <p className="mt-1 text-xs font-medium text-[#B42318]">
                            Error: {doc.error_message}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs text-[#475467]">
                        {doc.category || "Uncategorized"}
                      </td>
                      <td className="px-4 py-3.5 align-top">
                        <StatusBadge status={doc.status} />
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs text-[#475467] tabular-nums">
                        <div>
                          v{doc.version}
                          {doc.published_version !== null
                            ? ` (pub v${doc.published_version})`
                            : ""}
                        </div>
                        <div className="text-[11px] text-[#667085]">
                          {doc.chunk_count} chunks
                        </div>
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs text-[#667085] tabular-nums">
                        {formatDateTime(doc.updated_at)}
                      </td>
                      <td className="px-4 py-3.5 align-top">
                        <div className="flex flex-wrap items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => void handlePreview(doc)}
                            title="Preview extracted text"
                            aria-label={`Preview ${doc.title}`}
                            className="rounded border border-[#E4E7EC] bg-white p-1.5 text-[#475467] hover:bg-[#F2F4F7] hover:text-[#17212B]"
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </button>

                          <button
                            type="button"
                            onClick={() => openEditModal(doc)}
                            title="Edit metadata"
                            aria-label={`Edit ${doc.title}`}
                            className="rounded border border-[#E4E7EC] bg-white p-1.5 text-[#475467] hover:bg-[#F2F4F7] hover:text-[#17212B]"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>

                          {(doc.status === "INDEXED" ||
                            doc.status === "ARCHIVED") && (
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() =>
                                void handleLifecycleAction(doc, "publish")
                              }
                              className="inline-flex items-center gap-1 rounded border border-[#ABEFC6] bg-[#ECFDF3] px-2 py-1 text-xs font-medium text-[#067647] hover:bg-[#D1FADF] disabled:opacity-50"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              <span>Publish</span>
                            </button>
                          )}

                          {(doc.status === "PUBLISHED" ||
                            doc.status === "INDEXED") && (
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() =>
                                void handleLifecycleAction(doc, "archive")
                              }
                              className="inline-flex items-center gap-1 rounded border border-[#F5D0A9] bg-[#FEF6EE] px-2 py-1 text-xs font-medium text-[#B54708] hover:bg-[#FDE8D2] disabled:opacity-50"
                            >
                              <Archive className="h-3.5 w-3.5" />
                              <span>Archive</span>
                            </button>
                          )}

                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() =>
                              void handleLifecycleAction(doc, "reindex")
                            }
                            title="Re-index embeddings"
                            aria-label={`Re-index ${doc.title}`}
                            className="rounded border border-[#E4E7EC] bg-white p-1.5 text-[#475467] hover:bg-[#F2F4F7] hover:text-[#17212B] disabled:opacity-50"
                          >
                            <RefreshCw
                              className={`h-3.5 w-3.5 ${
                                isBusy ? "animate-spin" : ""
                              }`}
                            />
                          </button>

                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => setDeletingDoc(doc)}
                            title="Delete document"
                            aria-label={`Delete ${doc.title}`}
                            className="rounded border border-[#FECDCA] bg-[#FEF3F2] p-1.5 text-[#B42318] hover:bg-[#FEE4E2] disabled:opacity-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile cards */}
          <ul className="divide-y divide-[#E4E7EC] md:hidden">
            {items.map((doc) => {
              const isBusy = busyId === doc.id;
              return (
                <li key={doc.id} className="space-y-2.5 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-[#17212B]">
                        {doc.title}
                      </p>
                      <p className="text-xs text-[#667085]">
                        {doc.original_filename} &middot; {formatBytes(doc.file_size)}
                      </p>
                    </div>
                    <StatusBadge status={doc.status} />
                  </div>
                  <div className="flex flex-wrap gap-3 text-xs text-[#475467]">
                    <span>{doc.category || "Uncategorized"}</span>
                    <span>v{doc.version}</span>
                    <span>{doc.chunk_count} chunks</span>
                  </div>
                  {doc.error_message && (
                    <p className="text-xs font-medium text-[#B42318]">
                      Error: {doc.error_message}
                    </p>
                  )}
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    <button
                      type="button"
                      onClick={() => void handlePreview(doc)}
                      className="rounded border border-[#E4E7EC] px-2.5 py-1 text-xs font-medium text-[#475467]"
                    >
                      Preview
                    </button>
                    <button
                      type="button"
                      onClick={() => openEditModal(doc)}
                      className="rounded border border-[#E4E7EC] px-2.5 py-1 text-xs font-medium text-[#475467]"
                    >
                      Edit
                    </button>
                    {(doc.status === "INDEXED" || doc.status === "ARCHIVED") && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleLifecycleAction(doc, "publish")}
                        className="rounded border border-[#ABEFC6] bg-[#ECFDF3] px-2.5 py-1 text-xs font-medium text-[#067647]"
                      >
                        Publish
                      </button>
                    )}
                    {(doc.status === "PUBLISHED" || doc.status === "INDEXED") && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleLifecycleAction(doc, "archive")}
                        className="rounded border border-[#F5D0A9] bg-[#FEF6EE] px-2.5 py-1 text-xs font-medium text-[#B54708]"
                      >
                        Archive
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleLifecycleAction(doc, "reindex")}
                      className="rounded border border-[#E4E7EC] px-2.5 py-1 text-xs font-medium text-[#475467]"
                    >
                      Re-index
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => setDeletingDoc(doc)}
                      className="rounded border border-[#FECDCA] bg-[#FEF3F2] px-2.5 py-1 text-xs font-medium text-[#B42318]"
                    >
                      Delete
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>

          <div className="flex items-center justify-between border-t border-[#E4E7EC] px-4 py-3 text-xs text-[#667085]">
            <span>
              Showing {items.length} of {total} documents (Page {page} of{" "}
              {totalPages})
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-[#D0D5DD] px-2.5 py-1 font-medium text-[#17212B] disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded border border-[#D0D5DD] px-2.5 py-1 font-medium text-[#17212B] disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </section>
      )}

      <DocumentUploadDialog
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={(_doc, message) => {
          setBanner({
            variant: "success",
            title: "Document uploaded",
            message,
          });
          setPage(1);
          void loadDocuments();
        }}
      />

      {/* Preview Modal */}
      {previewData && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="kb-preview-title"
        >
          <div className="flex max-h-[85vh] w-full max-w-2xl flex-col rounded-lg border border-[#E4E7EC] bg-white shadow-lg">
            <div className="flex items-center justify-between border-b border-[#E4E7EC] px-5 py-3.5">
              <div>
                <h3
                  id="kb-preview-title"
                  className="text-sm font-semibold text-[#17212B]"
                >
                  {previewData.title} — Extracted Text Preview
                </h3>
                <p className="text-xs text-[#667085]">
                  v{previewData.version} &middot; {previewData.chunk_count} chunks
                  {!previewLoading &&
                    ` · ${previewData.total_characters.toLocaleString()} characters`}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPreviewData(null)}
                aria-label="Close preview"
                className="rounded p-1 text-[#667085] hover:bg-[#F2F4F7]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="overflow-y-auto p-5">
              {previewLoading ? (
                <p className="text-xs text-[#667085]">Loading preview...</p>
              ) : (
                <>
                  {previewData.truncated && (
                    <p className="mb-3 rounded border border-[#F5D0A9] bg-[#FEF6EE] px-3 py-1.5 text-xs text-[#B54708]">
                      Preview truncated to the first 12,000 characters.
                    </p>
                  )}
                  <pre className="whitespace-pre-wrap rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-4 font-mono text-xs leading-relaxed text-[#17212B]">
                    {previewData.preview_text || "No extracted text stored."}
                  </pre>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Edit Metadata Modal */}
      {editingDoc && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="kb-edit-title"
        >
          <div className="w-full max-w-md rounded-lg border border-[#E4E7EC] bg-white shadow-lg">
            <div className="flex items-center justify-between border-b border-[#E4E7EC] px-5 py-3.5">
              <h3
                id="kb-edit-title"
                className="text-sm font-semibold text-[#17212B]"
              >
                Edit Document Details
              </h3>
              <button
                type="button"
                onClick={() => setEditingDoc(null)}
                aria-label="Close edit modal"
                className="rounded p-1 text-[#667085] hover:bg-[#F2F4F7]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleSaveEdit} className="space-y-4 p-5">
              <div>
                <label className="block text-xs font-medium text-[#17212B]">
                  Title
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  maxLength={200}
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[#D0D5DD] px-3 py-2 text-sm text-[#17212B]"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#17212B]">
                  Category
                </label>
                <select
                  value={editCategory}
                  onChange={(e) =>
                    setEditCategory(e.target.value as KnowledgeCategory | "")
                  }
                  className="mt-1 w-full rounded-md border border-[#D0D5DD] bg-white px-3 py-2 text-sm text-[#17212B]"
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
                <label className="block text-xs font-medium text-[#17212B]">
                  Description
                </label>
                <textarea
                  rows={3}
                  maxLength={2000}
                  value={editDescription}
                  onChange={(e) => setEditDescription(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[#D0D5DD] px-3 py-2 text-sm text-[#17212B]"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingDoc(null)}
                  className="rounded-md border border-[#D0D5DD] px-3 py-1.5 text-xs font-semibold text-[#17212B]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSavingEdit}
                  className="rounded-md bg-[#285779] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-60"
                >
                  {isSavingEdit ? "Saving..." : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deletingDoc && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="kb-delete-title"
        >
          <div className="w-full max-w-md rounded-lg border border-[#E4E7EC] bg-white p-5 shadow-lg">
            <h3
              id="kb-delete-title"
              className="text-sm font-semibold text-[#17212B]"
            >
              Delete Knowledge Document?
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-[#475467]">
              This permanently removes <strong>{deletingDoc.title}</strong>, its{" "}
              {deletingDoc.chunk_count} indexed vector chunks, and the stored file.
              This action cannot be undone.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                disabled={isDeleting}
                onClick={() => setDeletingDoc(null)}
                className="rounded-md border border-[#D0D5DD] px-3 py-1.5 text-xs font-semibold text-[#17212B]"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isDeleting}
                onClick={() => void handleConfirmDelete()}
                className="rounded-md bg-[#B42318] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#912018] disabled:opacity-60"
              >
                {isDeleting ? "Deleting..." : "Delete Document"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
