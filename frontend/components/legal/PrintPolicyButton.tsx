"use client";

import { Printer } from "lucide-react";

export function PrintPolicyButton() {
  return (
    <button
      type="button"
      onClick={() => window.print()}
      className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] print:hidden"
    >
      <Printer className="h-3.5 w-3.5 text-[#667085]" aria-hidden="true" />
      <span>Print policy</span>
    </button>
  );
}
