import { SkillsPanel } from "@/components/SkillsPanel";
import { AuthGate } from "@/components/AuthGate";

export default function SkillsPage() {
  return (
    <AuthGate>
      <SkillsPanel />
    </AuthGate>
  );
}
