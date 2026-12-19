import { SignUp } from "@clerk/nextjs";
export async function getServerSideProps(){return {props:{clerkServerConfigured:Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY&&process.env.CLERK_SECRET_KEY)}}}
export default function SignUpPage({ clerkConfigured, clerkServerConfigured }) {
  if (!clerkConfigured || !clerkServerConfigured) return <main className="auth-page"><section className="auth-card"><h1>Create an account</h1><p>Accounts are optional. Add Clerk keys in Vercel to enable them.</p><p className="small muted" style={{marginTop:14}}><a href="/app">Continue as guest →</a></p></section></main>;
  return <main className="auth-page"><a className="brand" href="/">LUNARA <span>AI</span></a><SignUp routing="path" path="/sign-up" signInUrl="/sign-in" /><p className="small muted" style={{marginTop:14,textAlign:"center"}}>Want to try it first? <a className="guest-link" href="/app">Continue as guest →</a></p></main>;
}
