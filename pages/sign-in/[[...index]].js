import { SignIn } from "@clerk/nextjs";
export async function getServerSideProps(){return {props:{clerkServerConfigured:Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY&&process.env.CLERK_SECRET_KEY)}}}
export default function SignInPage({ clerkConfigured, clerkServerConfigured }) {
  if (!clerkConfigured || !clerkServerConfigured) return <AuthSetup />;
  return <main className="auth-page"><a className="brand" href="/">LUNARA <span>AI</span></a><SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" /><p className="small muted" style={{marginTop:14,textAlign:"center"}}>Want to try it first? <a className="guest-link" href="/app">Continue as guest →</a></p></main>;
}
function AuthSetup(){return <main className="auth-page"><a className="brand" href="/">LUNARA <span>AI</span></a><section className="auth-card"><p className="eyebrow">AUTHENTICATION SETUP</p><h1>Sign in</h1><p>Accounts are optional. Add Clerk keys in Vercel to enable them.</p><p className="small muted" style={{marginTop:14}}><a href="/app">Continue as guest →</a></p></section></main>}
