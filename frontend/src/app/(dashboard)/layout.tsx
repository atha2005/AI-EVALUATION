import type { ReactNode } from "react";

import Sidebar from "@/components/layout/sidebar";
import Topbar from "@/components/layout/topbar";

type DashboardLayoutProps = {
  children: ReactNode;
};

export default function DashboardLayout({ children }: DashboardLayoutProps) {
  return (
    <div className="grid min-h-[70vh] gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
      <Sidebar />
      <div className="flex min-h-[70vh] flex-col gap-6">
        <Topbar />
        <main className="flex-1">{children}</main>
      </div>
    </div>
  );
}
