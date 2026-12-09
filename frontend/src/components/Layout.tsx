import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { Moon, Sun, LogOut } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { PAGES } from "@/pages/registry";
import { api } from "@/services/api";
import { useAuth } from "@/store/auth";
import { useTheme } from "@/store/theme";
import type { Health } from "@/types/api";
import { cn } from "@/lib/utils";

export function Layout() {
  const { theme, toggle } = useTheme();
  const { email, logout } = useAuth();
  const [health, setHealth] = useState<Health | null>(null);
  const [healthErr, setHealthErr] = useState(false);
  const { pathname } = useLocation();
  const title = PAGES.find((p) => p.path === pathname)?.title ?? "";

  useEffect(() => {
    api.health().then(setHealth, () => setHealthErr(true));
  }, []);

  return (
    <div className="flex min-h-svh flex-col md:flex-row">
      <aside className="border-b bg-sidebar md:w-60 md:border-r md:border-b-0">
        <div className="px-4 py-4 text-sm font-semibold">Speech Intelligence</div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2 md:flex-col">
          {PAGES.map((p) => (
            <NavLink
              key={p.path}
              to={p.path}
              className={({ isActive }) =>
                cn(
                  "rounded-md px-3 py-2 text-sm whitespace-nowrap text-sidebar-foreground hover:bg-sidebar-accent",
                  isActive && "bg-sidebar-accent font-medium",
                )
              }
            >
              {p.title}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between gap-2 border-b px-4 py-3">
          <h1 className="text-base font-semibold">{title}</h1>
          <div className="flex items-center gap-2">
            {healthErr ? (
              <Badge variant="destructive">API offline</Badge>
            ) : health ? (
              Object.entries(health.integrations).map(([k, v]) => (
                <Badge key={k} variant={v ? "secondary" : "outline"} title={v ? "configured" : "not configured"}>
                  {k}
                  {v ? "" : " (off)"}
                </Badge>
              ))
            ) : null}
            <span className="hidden text-xs text-muted-foreground sm:inline">{email}</span>
            <Button variant="ghost" size="icon" onClick={toggle} aria-label="Toggle theme">
              {theme === "dark" ? <Sun /> : <Moon />}
            </Button>
            <Button variant="ghost" size="icon" onClick={logout} aria-label="Log out">
              <LogOut />
            </Button>
          </div>
        </header>
        <main className="flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
