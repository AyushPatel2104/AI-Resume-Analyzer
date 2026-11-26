/** Parse RFC 5987 / quoted filename from Content-Disposition. */
export function parseContentDispositionFilename(header: string | null): string | null {
  if (!header) return null;
  const star = /filename\*=(?:UTF-8'')?([^;]+)/i.exec(header);
  if (star?.[1]) {
    try {
      return decodeURIComponent(star[1].trim().replace(/^"|"$/g, ""));
    } catch {
      return star[1].trim().replace(/^"|"$/g, "");
    }
  }
  const plain = /filename="([^"]+)"/i.exec(header) ?? /filename=([^;]+)/i.exec(header);
  if (plain?.[1]) {
    return plain[1].trim().replace(/^"|"$/g, "");
  }
  return null;
}

const UNSAFE_FILENAME = /[<>:"/\\|?*\x00-\x1f]/g;

/** Safe attachment basename — never use server storage paths. */
export function sanitizeDownloadFilename(name: string, fileType?: string): string {
  const base = name.replace(UNSAFE_FILENAME, "_").replace(/\s+/g, " ").trim() || "resume";
  const ext = fileType?.toLowerCase();
  if (ext === ".pdf" || ext === ".docx") {
    if (!base.toLowerCase().endsWith(ext)) {
      return `${base}${ext}`;
    }
  }
  return base;
}

export function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.rel = "noopener";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}