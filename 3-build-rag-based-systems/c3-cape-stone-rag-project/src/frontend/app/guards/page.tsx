import { GuardsPanel } from "@/components/GuardsPanel";
import { AuthGate } from "@/components/AuthGate";

export default function GuardsPage() {
  return (
    <AuthGate>
      <GuardsPanel />
    </AuthGate>
  );
}
