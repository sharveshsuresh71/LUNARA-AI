import { SignIn } from "@clerk/nextjs";
export async function getServerSideProps(){return {props:{clerkServerConfigured:Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY&&process.env.CLERK_SECRET_KEY)}}}
export default function SignInPage({ clerkConfigured, clerkServerConfigured }) {
  if (!clerkConfigured || !clerkServerConfigured) return <AuthSetup />;
  return <main className="auth-page"><a className="brand" href="/">LUNARA <span>AI</span></a><SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" /></main>;
}
function AuthSetup(){return <main className="auth-page"><a className="brand" href="/">LUNARA <span>AI</span></a><section className="auth-card"><p className="eyebrow">AUTHENTICATION SETUP</p><h1>Connect Clerk to continue</h1><p>Add <code>NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY</code> and <code>CLERK_SECRET_KEY</code> to Vercel, then redeploy.</p><a className="btn primary" href="https://dashboard.clerk.com/" target="_blank" rel="noreferrer">Open Clerk Dashboard</a></section></main>}
