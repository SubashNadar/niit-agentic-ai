import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { formatInr } from "../format";
import type { PackInfo } from "../types";

export default function Pricing() {
  const { token } = useAuth();
  const navigate = useNavigate();
  const [packs, setPacks] = useState<PackInfo[] | null>(null);
  const [busyPack, setBusyPack] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .packs()
      .then(setPacks)
      .catch(() => setError("Could not load credit packs."));
  }, []);

  async function buy(pack: PackInfo) {
    if (!token) {
      navigate("/signup");
      return;
    }
    setBusyPack(pack.key);
    setError(null);
    try {
      const { url } = await api.checkout(token, pack.key);
      window.location.assign(url);
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 503
          ? "Payments are not switched on yet. Please check back soon."
          : "Could not start checkout. Try again.",
      );
      setBusyPack(null);
    }
  }

  return (
    <section className="stack reveal">
      <h1>Credit packs</h1>
      <p className="muted">
        One credit creates a plan or re-plans an existing one. Credits are added after your payment is
        confirmed and never expire.
      </p>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {packs === null && !error && <p className="muted">Loading packs</p>}

      {packs && (
        <div className="packs">
          {packs.map((pack) => (
            <div className="pack" key={pack.key}>
              <h2>{pack.name}</h2>
              <p className="price tabular">{formatInr(pack.price_inr)}</p>
              <p className="muted tabular">
                {pack.credits} credits, about {formatInr(pack.price_inr / pack.credits)} per plan
              </p>
              <div>
                <button className="btn" type="button" disabled={busyPack !== null} onClick={() => buy(pack)}>
                  {busyPack === pack.key ? "Opening checkout" : `Buy ${pack.name}`}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
