"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";

import { useToast } from "@/components/common/ToastProvider";
import { colors } from "@/constants/colors";
import { radius } from "@/constants/radius";
import { spacing } from "@/constants/spacing";
import { textStyles } from "@/constants/typography";
import { deleteResume, downloadResumeFile, renameResume } from "@/services/api";

type Props = {
  resumeId: string;
  initialName: string;
  originalFilename: string;
  fileType: string;
};

const actionButtonStyle: React.CSSProperties = {
  alignSelf: "flex-start",
  borderRadius: radius.medium,
  fontSize: textStyles.label.fontSize,
  fontWeight: textStyles.label.fontWeight,
  paddingBlock: spacing[2],
  paddingInline: spacing[4],
};

export function ResumeDetailActions({ resumeId, initialName, originalFilename, fileType }: Props) {
  const router = useRouter();
  const { showToast } = useToast();
  const [name, setName] = useState(initialName);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const onDownload = useCallback(async () => {
    setError(null);
    setBusy(true);
    try {
      await downloadResumeFile(resumeId, originalFilename, fileType);
      showToast({ id: "resume-download", message: "Download started.", variant: "success" });
    } catch (err) {
      const message = err instanceof Error ? err.message : "Could not download resume.";
      setError(message);
      showToast({ id: "resume-download", message, variant: "error" });
    } finally {
      setBusy(false);
    }
  }, [fileType, originalFilename, resumeId, showToast]);

  const onRename = useCallback(
    async (event: React.FormEvent) => {
      event.preventDefault();
      setError(null);
      setBusy(true);
      try {
        await renameResume(resumeId, name.trim());
        showToast({ id: "resume-rename", message: "Resume renamed.", variant: "success" });
        router.refresh();
      } catch (err) {
        const message = err instanceof Error ? err.message : "Rename failed.";
        setError(message);
        showToast({ id: "resume-rename", message, variant: "error" });
      } finally {
        setBusy(false);
      }
    },
    [name, resumeId, router, showToast],
  );

  const onDelete = useCallback(async () => {
    if (!window.confirm("Delete this resume? Linked analyses will also be removed.")) {
      return;
    }
    setError(null);
    setBusy(true);
    try {
      await deleteResume(resumeId);
      showToast({ id: "resume-delete", message: "Resume deleted.", variant: "success" });
      router.push("/dashboard/resumes");
      router.refresh();
    } catch (err) {
      const message = err instanceof Error ? err.message : "Delete failed.";
      setError(message);
      showToast({ id: "resume-delete", message, variant: "error" });
      setBusy(false);
    }
  }, [resumeId, router, showToast]);

  return (
    <div
      className="flex flex-col"
      style={{
        gap: spacing[4],
        border: `1px solid ${colors.surface.border}`,
        borderRadius: radius.large,
        padding: spacing[5],
        backgroundColor: colors.surface.backgroundSubtle,
      }}
    >
      <Link
        href={`/dashboard/applications?resume=${resumeId}`}
        style={{
          ...actionButtonStyle,
          border: `1px solid ${colors.surface.border}`,
          color: colors.surface.foreground,
        }}
      >
        Track application
      </Link>

      <Link
        href={`/dashboard/analyze?resume=${resumeId}`}
        style={{
          ...actionButtonStyle,
          backgroundColor: colors.brand.DEFAULT,
          color: colors.brand.foreground,
        }}
      >
        Analyze this resume
      </Link>

      <button
        className="self-start rounded-lg border px-3 py-2 disabled:opacity-60"
        disabled={busy}
        onClick={onDownload}
        style={{
          ...actionButtonStyle,
          border: `1px solid ${colors.surface.border}`,
          backgroundColor: colors.surface.background,
          color: colors.surface.foreground,
        }}
        type="button"
      >
        Download original file
      </button>

      <form className="flex flex-col" onSubmit={onRename} style={{ gap: spacing[2] }}>
        <label style={{ fontSize: textStyles.label.fontSize }}>Rename</label>
        <input
          className="rounded-lg border px-3 py-2"
          onChange={(e) => setName(e.target.value)}
          required
          style={{ borderColor: colors.surface.border }}
          type="text"
          value={name}
        />
        <button
          className="self-start rounded-lg border px-3 py-2 disabled:opacity-60"
          disabled={busy}
          style={{ borderColor: colors.surface.border }}
          type="submit"
        >
          Save name
        </button>
      </form>

      <button
        className="self-start rounded-lg px-3 py-2 disabled:opacity-60"
        disabled={busy}
        onClick={onDelete}
        style={{ backgroundColor: colors.semantic.errorMuted, color: colors.semantic.error }}
        type="button"
      >
        Delete resume
      </button>

      {error ? <p style={{ color: colors.semantic.error, fontSize: textStyles.caption.fontSize }}>{error}</p> : null}
    </div>
  );
}