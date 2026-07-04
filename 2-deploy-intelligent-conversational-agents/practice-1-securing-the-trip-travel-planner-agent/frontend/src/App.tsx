import { useAuth0, User } from '@auth0/auth0-react';
import ChatComponent from "./ChatComponent";

const ROLE_NAMESPACE = import.meta.env.VITE_AUTH0_ROLE_NAMESPACE || "https://stateful-agent.com/roles";

function App() {
  const { isAuthenticated, user, loginWithRedirect, logout, getAccessTokenSilently } = useAuth0();
  
  // Extract roles from the user object
  const roles: string[] = (user as User)?.[ROLE_NAMESPACE] as string[] || [];
  const isAdmin = roles.includes('admin');
  const isUser = roles.includes('user');
  const hasAccess = isAdmin || isUser;

  return (
    <div>
      {/* HEADER */}
      <header style={{display:'flex', alignItems:'center', justifyContent:'space-between', padding:'12px 24px', background:'#f3f7fa', borderBottom:'1px solid #e0e0e0'}}>
        <div style={{display:'flex', alignItems:'center'}}>
          
          <span style={{fontWeight:700, fontSize:22, letterSpacing:1}}>Trip & Travel Agent</span>
        </div>
        <div>
          {!isAuthenticated ? (
            <button onClick={() => loginWithRedirect()}>Log In</button>
          ) : (
            <button onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })}>
              Log Out
            </button>
          )}
        </div>
      </header>
      {/* MAIN VIEW */}
      <main style={{marginTop:40, display:'flex', flexDirection:'column', alignItems:'center'}}>
        {!isAuthenticated && (
          <h2 style={{color:'#445'}}>Please log in to access the chat.</h2>
        )}
        {isAuthenticated && isAdmin && (
          <div className="admin-message">
            <h2>Hi, welcome to Trip and Traveller Agent 👋</h2>
            <p>You are logged in as an <strong>Admin</strong>.</p>
          </div>
        )}
        {isAuthenticated && isUser && !isAdmin && <ChatComponent />}
        {isAuthenticated && !hasAccess && (
          <h2 style={{ color: '#445' }}>
            Access denied. You are logged in but do not have permission to use this app.
            Contact an administrator to assign the <strong>user</strong> or <strong>admin</strong> role.
          </h2>
        )}
      </main>
    </div>
  );
}

export default App;
