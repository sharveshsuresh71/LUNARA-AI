export default function Home() {
  return null;
}

// Redirect on the server so visitors never see a blank React loading screen.
export async function getServerSideProps() {
  return { redirect: { destination: "/landing.html", permanent: false } };
}
