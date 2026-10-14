import { useState, type CSSProperties, type ReactNode } from "react";
import { ChatSidebar } from "@/features/chat/components/ChatSidebar";
import { DashboardSidebar } from "./components/tallie/sidebar";
import { DashboardTopbar } from "./components/tallie/topbar";
import { SidebarProvider } from "@/components/ui/sidebar";
import { Toaster } from "@/components/ui/sonner";
import { useUser } from "@/features/auth/useAuth";
import "./dashboard.css";

type DashboardLayoutProps = {
  children: ReactNode;
};

export default function DashboardLayout({ children }: DashboardLayoutProps) {
  const [chatOpen, setChatOpen] = useState(false);
  const canChat = useUser().permissions.includes("chatbot");

  return (
    <SidebarProvider
      defaultOpen
      className="tallie-dashboard h-svh overflow-hidden no-scrollbar"
      style={
        {
          "--sidebar-width": "18.125rem",
          "--sidebar-width-icon": "4.25rem",
        } as CSSProperties
      }
    >
      <DashboardSidebar />

      <main className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <DashboardTopbar onToggleChat={canChat ? () => setChatOpen((o) => !o) : undefined} />
        <div className="flex-1 overflow-y-auto">{children}</div>
      </main>
      {canChat && <ChatSidebar open={chatOpen} onClose={() => setChatOpen(false)} />}
      <Toaster />
    </SidebarProvider>
  );
}
