import { UsageDashboard } from "@/components/UsageDashboard";
import { AuthGate } from "@/components/AuthGate";

export default function UsagePage() {
  return (
    <AuthGate>
      <UsageDashboard />
    </AuthGate>
  );
}
