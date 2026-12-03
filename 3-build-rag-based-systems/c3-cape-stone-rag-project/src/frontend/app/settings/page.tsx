import { SettingsPanel } from "@/components/SettingsPanel";
import { AuthGate } from "@/components/AuthGate";

export default function SettingsPage() {
  return (
    <AuthGate>
      <SettingsPanel />
    </AuthGate>
  );
}
