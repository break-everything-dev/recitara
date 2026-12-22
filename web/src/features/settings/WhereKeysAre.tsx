import { Link, useLocation } from "wouter";

/** "in Settings" with a link, or "above" for somebody who is already there. */
export function WhereKeysAre() {
  const [location] = useLocation();
  if (location === "/settings") return "above";
  return (
    <>
      in <Link href="/settings">Settings</Link>
    </>
  );
}
