import { useEffect } from "react";
export default function Home() {
  useEffect(() => { window.location.replace("/landing.html"); }, []);
  return <p style={{ padding: 40, fontFamily: "Inter, sans-serif" }}>Loading LUNARA AI…</p>;
}
