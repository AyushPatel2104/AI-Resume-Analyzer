"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useId, useState } from "react";

import { useToast } from "@/components/common/ToastProvider";
import { colors } from "@/constants/colors";
import { radius } from "@/constants/radius";
import { spacing } from "@/constants/spacing";
import { textStyles } from "@/constants/typography";
import {
  changePassword,
  deleteAccount,
  fetchCurrentUser,
  logoutUser,
  updateUserProfile,
} from "@/services/api";
import { redirectToLogin } from "@/services/session-recovery";
import type { UserPublic } from "@/types/api";

const PASSWORD_HINT = "At least 8 characters with one letter and one number.";

const fieldStyle: React.CSSProperties = {
  width: "100%",
  padding: `${spacing[2]}px ${spacing[3]}px`,
  borderRadius: radius.medium,
  border: `1px solid ${colors.surface.border}`,
  backgroundColor: colors.surface.background,
  color: colors.surface.foreground,
  fontSize: textStyles.body.fontSize,
};

const labelStyle: React.CSSProperties = {
  color: colors.surface.foreground,
  fontSize: textStyles.bodySmall.fontSize,
  fontWeight: 500,
};

const buttonPrimary: React.CSSProperties = {
  borderRadius: radius.medium,
  padding: `${spacing[2]}px ${spacing[4]}px`,
  backgroundColor: colors.brand.accent,
  color: colors.brand.accentForeground,
  fontSize: textStyles.bodySmall.fontSize,
  fontWeight: 600,
};

const buttonDanger: React.CSSProperties = {
  ...buttonPrimary,
  backgroundColor: colors.semantic.error,
  color: colors.surface.foreground,
};

function Feedback({ message, variant }: { message: string; variant: "success" | "error" }) {
  return (
    <p
      role="status"
      style={{
        color: variant === "error" ? colors.semantic.error : colors.semantic.success,
        fontSize: textStyles.bodySmall.fontSize,
        marginTop: spacing[2],
      }}
    >
      {message}
    </p>
  );
}

export function SettingsAccountClient() {
  const router = useRouter();
  const { showToast } = useToast();
  const profileNameId = useId();
  const currentPasswordId = useId();
  const newPasswordId = useId();
  const deletePasswordId = useId();
  const deleteConfirmId = useId();

  const [user, setUser] = useState<UserPublic | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [fullName, setFullName] = useState("");
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileMessage, setProfileMessage] = useState<{ text: string; variant: "success" | "error" } | null>(
    null,
  );

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordLoading, setPasswordLoading] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState<{ text: string; variant: "success" | "error" } | null>(
    null,
  );

  const [deletePassword, setDeletePassword] = useState("");
  const [deleteConfirmed, setDeleteConfirmed] = useState(false);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [deleteMessage, setDeleteMessage] = useState<{ text: string; variant: "success" | "error" } | null>(
    null,
  );

  useEffect(() => {
    let cancelled = false;
    void fetchCurrentUser()
      .then((data) => {
        if (!cancelled) {
          setUser(data);
          setFullName(data.full_name ?? "");
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Could not load profile.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const onSaveProfile = useCallback(
    async (event: React.FormEvent) => {
      event.preventDefault();
      setProfileMessage(null);
      setProfileLoading(true);
      try {
        const updated = await updateUserProfile({
          full_name: fullName.trim() || null,
        });
        setUser(updated);
        setFullName(updated.full_name ?? "");
        setProfileMessage({ text: "Profile updated.", variant: "success" });
        showToast({ id: "settings-profile", message: "Profile updated.", variant: "success" });
      } catch (err) {
        const message = err instanceof Error ? err.message : "Could not update profile.";
        setProfileMessage({ text: message, variant: "error" });
        showToast({ id: "settings-profile", message, variant: "error" });
      } finally {
        setProfileLoading(false);
      }
    },
    [fullName, showToast],
  );

  const onChangePassword = useCallback(
    async (event: React.FormEvent) => {
      event.preventDefault();
      setPasswordMessage(null);
      setPasswordLoading(true);
      try {
        await changePassword({
          current_password: currentPassword,
          new_password: newPassword,
        });
        setCurrentPassword("");
        setNewPassword("");
        const successText = "Password changed. Your session was refreshed in this browser.";
        setPasswordMessage({ text: successText, variant: "success" });
        showToast({ id: "settings-password", message: successText, variant: "success" });
      } catch (err) {
        const message = err instanceof Error ? err.message : "Could not change password.";
        setPasswordMessage({ text: message, variant: "error" });
        showToast({ id: "settings-password", message, variant: "error" });
      } finally {
        setPasswordLoading(false);
      }
    },
    [currentPassword, newPassword, showToast],
  );

  const onDeleteAccount = useCallback(
    async (event: React.FormEvent) => {
      event.preventDefault();
      if (!deleteConfirmed) return;
      setDeleteMessage(null);
      setDeleteLoading(true);
      try {
        await deleteAccount({ password: deletePassword });
        try {
          await logoutUser();
        } catch {
          /* cookie may already be cleared */
        }
        showToast({ id: "settings-delete", message: "Account deleted.", variant: "success" });
        redirectToLogin();
        router.replace("/login");
      } catch (err) {
        const message = err instanceof Error ? err.message : "Could not delete account.";
        setDeleteMessage({ text: message, variant: "error" });
        showToast({ id: "settings-delete", message, variant: "error" });
      } finally {
        setDeleteLoading(false);
      }
    },
    [deleteConfirmed, deletePassword, router, showToast],
  );

  if (loadError) {
    return <Feedback message={loadError} variant="error" />;
  }

  if (!user) {
    return (
      <p style={{ color: colors.surface.foregroundMuted, fontSize: textStyles.bodySmall.fontSize }}>Loading profile…</p>
    );
  }

  return (
    <div className="flex flex-col" style={{ gap: spacing[8] }}>
      <section aria-labelledby="profile-heading">
        <h3
          id="profile-heading"
          style={{
            color: colors.surface.foreground,
            fontSize: textStyles.body.fontSize,
            fontWeight: textStyles.h3.fontWeight,
            marginBottom: spacing[3],
          }}
        >
          Profile
        </h3>
        <form className="flex flex-col" style={{ gap: spacing[4], maxWidth: 480 }} onSubmit={onSaveProfile}>
          <div className="flex flex-col" style={{ gap: spacing[1] }}>
            <span style={labelStyle}>Email</span>
            <p
              style={{
                color: colors.surface.foregroundMuted,
                fontSize: textStyles.body.fontSize,
                margin: 0,
              }}
            >
              {user.email}
            </p>
          </div>
          <div className="flex flex-col" style={{ gap: spacing[1] }}>
            <label htmlFor={profileNameId} style={labelStyle}>
              Full name
            </label>
            <input
              autoComplete="name"
              id={profileNameId}
              name="full_name"
              onChange={(e) => setFullName(e.target.value)}
              style={fieldStyle}
              type="text"
              value={fullName}
            />
          </div>
          <button
            disabled={profileLoading}
            style={{ ...buttonPrimary, alignSelf: "flex-start", opacity: profileLoading ? 0.7 : 1 }}
            type="submit"
          >
            {profileLoading ? "Saving…" : "Save profile"}
          </button>
          {profileMessage ? <Feedback message={profileMessage.text} variant={profileMessage.variant} /> : null}
        </form>
      </section>

      <section aria-labelledby="password-heading">
        <h3
          id="password-heading"
          style={{
            color: colors.surface.foreground,
            fontSize: textStyles.body.fontSize,
            fontWeight: textStyles.h3.fontWeight,
            marginBottom: spacing[3],
          }}
        >
          Password
        </h3>
        <form className="flex flex-col" style={{ gap: spacing[4], maxWidth: 480 }} onSubmit={onChangePassword}>
          <div className="flex flex-col" style={{ gap: spacing[1] }}>
            <label htmlFor={currentPasswordId} style={labelStyle}>
              Current password
            </label>
            <input
              autoComplete="current-password"
              id={currentPasswordId}
              name="current_password"
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
              style={fieldStyle}
              type="password"
              value={currentPassword}
            />
          </div>
          <div className="flex flex-col" style={{ gap: spacing[1] }}>
            <label htmlFor={newPasswordId} style={labelStyle}>
              New password
            </label>
            <input
              autoComplete="new-password"
              id={newPasswordId}
              name="new_password"
              onChange={(e) => setNewPassword(e.target.value)}
              required
              style={fieldStyle}
              type="password"
              value={newPassword}
            />
            <p style={{ color: colors.surface.foregroundMuted, fontSize: textStyles.caption.fontSize, margin: 0 }}>
              {PASSWORD_HINT}
            </p>
          </div>
          <button
            disabled={passwordLoading}
            style={{ ...buttonPrimary, alignSelf: "flex-start", opacity: passwordLoading ? 0.7 : 1 }}
            type="submit"
          >
            {passwordLoading ? "Updating…" : "Change password"}
          </button>
          {passwordMessage ? <Feedback message={passwordMessage.text} variant={passwordMessage.variant} /> : null}
        </form>
      </section>

      <section
        aria-labelledby="delete-heading"
        style={{
          borderTop: `1px solid ${colors.surface.border}`,
          paddingTop: spacing[6],
        }}
      >
        <h3
          id="delete-heading"
          style={{
            color: colors.semantic.error,
            fontSize: textStyles.body.fontSize,
            fontWeight: textStyles.h3.fontWeight,
            marginBottom: spacing[2],
          }}
        >
          Delete account
        </h3>
        <p
          style={{
            color: colors.surface.foregroundMuted,
            fontSize: textStyles.bodySmall.fontSize,
            maxWidth: 560,
            marginBottom: spacing[4],
          }}
        >
          Permanently removes your account, saved resumes, jobs, analyses, and applications. Stored resume files are
          deleted from storage. This cannot be undone.
        </p>
        <form className="flex flex-col" style={{ gap: spacing[4], maxWidth: 480 }} onSubmit={onDeleteAccount}>
          <div className="flex flex-col" style={{ gap: spacing[1] }}>
            <label htmlFor={deletePasswordId} style={labelStyle}>
              Confirm with your password
            </label>
            <input
              autoComplete="current-password"
              id={deletePasswordId}
              name="delete_password"
              onChange={(e) => setDeletePassword(e.target.value)}
              required
              style={fieldStyle}
              type="password"
              value={deletePassword}
            />
          </div>
          <div className="flex items-start gap-2">
            <input
              aria-describedby="delete-heading"
              checked={deleteConfirmed}
              id={deleteConfirmId}
              name="delete_confirm"
              onChange={(e) => setDeleteConfirmed(e.target.checked)}
              type="checkbox"
            />
            <label htmlFor={deleteConfirmId} style={{ ...labelStyle, fontWeight: 400 }}>
              I understand this will permanently delete my account and data.
            </label>
          </div>
          <button
            disabled={deleteLoading || !deleteConfirmed || !deletePassword}
            style={{
              ...buttonDanger,
              alignSelf: "flex-start",
              opacity: deleteLoading || !deleteConfirmed || !deletePassword ? 0.6 : 1,
            }}
            type="submit"
          >
            {deleteLoading ? "Deleting…" : "Delete my account"}
          </button>
          {deleteMessage ? <Feedback message={deleteMessage.text} variant={deleteMessage.variant} /> : null}
        </form>
      </section>
    </div>
  );
}