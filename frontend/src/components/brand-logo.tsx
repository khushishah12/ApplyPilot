import Link from "next/link";
import { Compass } from "lucide-react";

export function BrandLogo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2.5 font-semibold">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
        <Compass className="h-4 w-4" />
      </span>
      <span className="text-lg tracking-tight text-foreground">
        Apply<span className="text-primary">Pilot</span>
      </span>
    </Link>
  );
}
