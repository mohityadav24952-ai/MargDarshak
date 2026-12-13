import Link from "next/link";

export default function NotFound() {
  return (
    <div className="py-12 text-center">
      <p className="font-semibold">This page does not exist.</p>
      <Link href="/" className="underline">Back to search</Link>
    </div>
  );
}
