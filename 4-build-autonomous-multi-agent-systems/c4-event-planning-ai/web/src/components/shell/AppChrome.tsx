import { Link, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../../auth";
import { formatCredits } from "../../format";

/** Top bar shared by every page: brand, the three main areas, and the account controls. */
export function TopBar() {
  const { me, signOut } = useAuth();
  const location = useLocation();
  const onChat = location.pathname === "/plans/new" || location.pathname.startsWith("/chat/");

  return (
    <header className="topbar">
      <div className="topbar-left">
        <Link className="brand" to="/" aria-label="Planpulse home">
          <span className="brand-mark" aria-hidden="true">
            P
          </span>
          <span className="brand-name">Planpulse</span>
        </Link>
        <span className="topbar-divider" aria-hidden="true" />
        <span className="engine-pill">
          <span className="live-dot" aria-hidden="true" />
          Synthesis engine
        </span>
      </div>

      <nav className="topbar-tabs" aria-label="Main">
        <NavLink to="/plans/new" className={() => (onChat ? "tab active" : "tab")}>
          Orchestration
        </NavLink>
        <NavLink to="/plans" className="tab">
          Events
        </NavLink>
        <NavLink to="/pricing" className="tab">
          Pricing
        </NavLink>
      </nav>

      <div className="topbar-right">
        {me ? (
          <>
            <span className="credit-pill tabular">{formatCredits(me.credits)}</span>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => void signOut()}>
              Sign out
            </button>
          </>
        ) : (
          <>
            <Link className="btn btn-secondary btn-sm" to="/login">
              Log in
            </Link>
            <Link className="btn btn-sm" to="/signup">
              Sign up
            </Link>
          </>
        )}
      </div>
    </header>
  );
}

/** Footer shared by every page. */
export function SiteFooter() {
  return (
    <footer className="site-footer">
      <span>© 2026 Planpulse AI. Next-generation event synthesis.</span>
      <span className="footer-status">
        <span className="live-dot" aria-hidden="true" />
        Five planning agents
      </span>
    </footer>
  );
}
