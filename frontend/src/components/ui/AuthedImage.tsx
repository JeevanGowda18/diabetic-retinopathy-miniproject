import React, { useEffect, useState } from "react";
import { ImageOff } from "lucide-react";
import { fetchBlob } from "@/api/client";

/**
 * Patient images and Grad-CAM maps are protected by JWT auth, so a plain
 * <img src> cannot load them. This component fetches the bytes with the
 * Authorization header and renders a local object URL.
 */
export const AuthedImage: React.FC<{
  path: string | null | undefined;
  alt: string;
  className?: string;
  fallbackText?: string;
}> = ({ path, alt, className = "", fallbackText = "Image unavailable" }) => {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let created: string | null = null;
    setUrl(null);
    setFailed(false);
    if (!path) return;

    setLoading(true);
    fetchBlob(path)
      .then((blob) => {
        if (cancelled) return;
        created = URL.createObjectURL(blob);
        setUrl(created);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
      if (created) URL.revokeObjectURL(created);
    };
  }, [path]);

  if (!path || failed) {
    return (
      <div className={`flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-white/10 bg-white/[0.02] p-6 text-center ${className}`}>
        <ImageOff size={22} className="text-slate-600" />
        <span className="text-xs text-slate-500">{fallbackText}</span>
      </div>
    );
  }

  if (loading || !url) {
    return <div className={`animate-pulse rounded-xl bg-white/[0.04] ${className}`} aria-label="Loading image" />;
  }

  return <img src={url} alt={alt} className={className} />;
};

export default AuthedImage;
