import { OverviewDashboard } from "@/components/OverviewDashboard";
import { AuthGate } from "@/components/AuthGate";

export default function OverviewPage() {
  return (
    <AuthGate>
      <OverviewDashboard />
    </AuthGate>
  );
}
