import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { Auth0Provider } from '@auth0/auth0-react';

const domain = import.meta.env.VITE_AUTH0_DOMAIN;
const clientId = import.meta.env.VITE_AUTH0_CLIENT_ID;
const audience = import.meta.env.VITE_AUTH0_AUDIENCE;
console.log("domain0", domain);
console.log("audience", audience);
console.log("client", clientId);
if (!domain || !clientId) {
  throw new Error('Missing Auth0 domain or client ID');
}

const authorizationParams: Record<string, string> = {
  redirect_uri: window.location.origin,
  audience: "https://travel-planner-api.com",
};

if (audience) {
  authorizationParams.audience = audience;
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Auth0Provider
      domain={domain}
      clientId={clientId}
      authorizationParams={authorizationParams}
    >
      <App />
    </Auth0Provider>
  </StrictMode>,
)
