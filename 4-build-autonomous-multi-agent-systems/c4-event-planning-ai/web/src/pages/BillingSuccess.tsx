import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { formatCredits } from "../format";

export default function BillingSuccess() {
  const { me, refresh } = useAuth();
  const [checking, setChecking] = useState(true);

  // The webhook grants credits a moment after the redirect. Check a few times before giving up.
  useEffect(() => {
    let attempts = 0;
    let timer: number | undefined;
    const check = async () => {
      await refresh();
      attempts += 1;
      if (attempts < 5) {
        timer = window.setTimeout(check, 2000);
      } else {
        setChecking(false);
      }
    };
    check();
    return () => window.clearTimeout(timer);
  }, [refresh]);

  return (
    <section className="stack">
      <h1>Payment received</h1>
      <p className="muted tabular">{me ? `Balance: ${formatCredits(me.credits)}` : "Checking your balance"}</p>
      <p>
        {checking
          ? "Confirming the payment with Stripe. This usually takes a few seconds."
          : "Credits are added once Stripe confirms the payment. If your balance has not changed, wait a minute and refresh the page."}
      </p>
      <div className="actions">
        <Link className="btn" to="/plans/new">
          Plan an event
        </Link>
        <Link className="btn btn-quiet" to="/plans">
          Back to plans
        </Link>
      </div>
    </section>
  );
}
