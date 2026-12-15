import Link from "next/link";
import { Compass } from "@phosphor-icons/react/dist/ssr";

export default function NotFound() {
  return (
    <section className="fallback-page" aria-labelledby="nf-h">
      <Compass aria-hidden size={40} className="text-gold" />
      <h1 id="nf-h" className="option-title">This road doesn&rsquo;t go anywhere</h1>
      <p className="text-ink-muted">The page you opened does not exist, or the link is out of date. Your journeys are safe.</p>
      <div className="flex flex-wrap justify-center gap-2">
        <Link href="/" className="btn btn-primary">Plan a journey</Link>
        <Link href="/journeys" className="btn btn-secondary">My journeys</Link>
      </div>
    </section>
  );
}
