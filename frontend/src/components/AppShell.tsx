"use client";

import { useCallback, useEffect, useState } from "react";
import { KanbanBoard } from "@/components/KanbanBoard";
import { LoginForm } from "@/components/LoginForm";
import { getMe, logout } from "@/lib/api";

type AuthState =
  | { status: "loading" }
  | { status: "signed-out" }
  | { status: "signed-in"; username: string };

export const AppShell = () => {
  const [auth, setAuth] = useState<AuthState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    getMe().then((me) => {
      if (cancelled) return;
      setAuth(me ? { status: "signed-in", username: me.username } : { status: "signed-out" });
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleLogout = useCallback(async () => {
    await logout();
    setAuth({ status: "signed-out" });
  }, []);

  if (auth.status === "loading") {
    return (
      <main className="flex min-h-screen items-center justify-center text-sm text-[var(--gray-text)]">
        Loading...
      </main>
    );
  }

  if (auth.status === "signed-out") {
    return (
      <LoginForm
        onSuccess={(username) => setAuth({ status: "signed-in", username })}
      />
    );
  }

  return <KanbanBoard username={auth.username} onLogout={handleLogout} />;
};
