import { describe, expect, it } from "vitest";

import { parseContentDispositionFilename, sanitizeDownloadFilename } from "./download-filename";

describe("download filename helpers", () => {
  it("parses quoted and star Content-Disposition filenames", () => {
    expect(parseContentDispositionFilename('attachment; filename="My Resume.pdf"')).toBe("My Resume.pdf");
    expect(parseContentDispositionFilename("attachment; filename*=UTF-8''engineer%2Edocx")).toBe("engineer.docx");
  });

  it("sanitizes unsafe characters and preserves extension", () => {
    expect(sanitizeDownloadFilename('bad<>:"/\\name.pdf', ".pdf")).toBe("bad______name.pdf");
    expect(sanitizeDownloadFilename("report", ".docx")).toBe("report.docx");
  });
});