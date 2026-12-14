import Image from "next/image";

/**
 * The app's logo. The artwork has a white background, so it sits on a white rounded tile,
 * which reads as an app icon on the light page, the dark page and the purple hero alike.
 */
export function Logo({ size = 36, className = "" }: { size?: number; className?: string }) {
  return (
    <span
      className={`grid shrink-0 place-items-center overflow-hidden rounded-xl bg-white ring-1 ring-black/5 shadow-[0_4px_14px_rgb(77_68_218/0.25)] ${className}`}
      style={{ width: size, height: size }}
    >
      <Image
        src="/Logo.svg"
        alt=""
        width={331}
        height={305}
        unoptimized
        priority
        style={{ width: Math.round(size * 0.82), height: "auto" }}
      />
    </span>
  );
}
