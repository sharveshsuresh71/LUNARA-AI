import "../styles/globals.css";
import { ClerkProvider } from "@clerk/nextjs";

const publishableKey = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;
const clerkConfigured = Boolean(publishableKey);

export default function App({ Component, pageProps }) {
  if (!clerkConfigured) return <Component {...pageProps} clerkConfigured={false} />;
  return (
    <ClerkProvider publishableKey={publishableKey}>
      <Component {...pageProps} clerkConfigured />
    </ClerkProvider>
  );
}
