import { SignUp } from "@clerk/nextjs";
export async function getServerSideProps(){return {props:{clerkServerConfigured:Boolean(process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY&&process.env.CLERK_SECRET_KEY)}}}
export default function SignUpPage({ clerkConfigured, clerkServerConfigured }) {
  if (!clerkConfigured || !clerkServerConfigured) return <main className="auth-page"><section className="auth-card"><h1>Clerk is not configured</h1><p>Add your Clerk keys in Vercel environment variables.</p></section></main>;
  return <main className="auth-page"><a className="brand" href="/">LUNARA <span>AI</span></a><SignUp routing="path" path="/sign-up" signInUrl="/sign-in" /></main>;
}
