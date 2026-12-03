import { Link, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import { SiteFooter, TopBar } from "./components/shell/AppChrome";
import Auth from "./pages/Auth";
import BillingSuccess from "./pages/BillingSuccess";
import Landing from "./pages/Landing";
import PlanChat from "./pages/PlanChat";
import PlanView from "./pages/PlanView";
import Plans from "./pages/Plans";
import Pricing from "./pages/Pricing";

/** Every page shares the top bar and footer. The chat fills the space between them. */
function Layout() {
  const location = useLocation();
  const fullBleed = location.pathname === "/plans/new" || location.pathname.startsWith("/chat/");

  return (
    <div className="app-shell">
      <TopBar />
      <main className={fullBleed ? "main-bare" : "main-page reveal"} key={fullBleed ? "chat" : location.pathname}>
        <Outlet />
      </main>
      {!fullBleed && <SiteFooter />}
    </div>
  );
}

function RequireAuth() {
  const { token, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <p className="muted loading">Loading</p>;
  // Keep the destination and any prompt the visitor came with (home-page prompt or quick start).
  if (!token) return <Navigate to="/login" replace state={{ from: location.pathname, fromState: location.state }} />;
  return <Outlet />;
}

function NotFound() {
  return (
    <section className="stack">
      <h1>Nothing on this page</h1>
      <p className="muted">That page does not exist.</p>
      <div>
        <Link className="btn btn-secondary" to="/">
          Back to the start
        </Link>
      </div>
    </section>
  );
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Landing />} />
        <Route path="pricing" element={<Pricing />} />
        <Route path="login" element={<Auth mode="login" />} />
        <Route path="signup" element={<Auth mode="signup" />} />
        <Route element={<RequireAuth />}>
          <Route path="plans" element={<Plans />} />
          <Route path="plans/new" element={<PlanChat />} />
          <Route path="chat/:conversationId" element={<PlanChat />} />
          <Route path="plans/:planId" element={<PlanView />} />
          <Route path="billing/success" element={<BillingSuccess />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
