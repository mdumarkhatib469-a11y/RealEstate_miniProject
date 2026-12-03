"use client";

import { useRef, useState } from "react";
import { api, ApiError, mediaUrl } from "@/lib/api";
import type { PropertyDetail } from "@/lib/types";
import { Alert, Button, Card } from "@/components/ui";
import { useMeta } from "@/lib/providers";

const TYPES = ["image/jpeg", "image/png", "image/webp"];

export function PhotoManager({ p, onChange }: { p: PropertyDetail; onChange: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const mutation = useRef(false);
  const meta = useMeta();
  const maxMb = meta?.upload_limits?.max_upload_mb ?? 5;
  const maxImages = meta?.upload_limits?.max_images_per_property ?? 10;
  const archived = p.listing_status === "archived";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const upload = async (files: FileList | null) => {
    if (!files?.length || mutation.current || archived) return;
    mutation.current = true;
    setError(null);
    setNotice(null);
    setBusy(true);
    let uploaded = 0;
    try {
      const selected = Array.from(files);
      if (selected.length + p.images.length > maxImages) throw new Error(`You can add ${Math.max(0, maxImages - p.images.length)} more photos to this listing.`);
      for (const file of selected) {
        if (!TYPES.includes(file.type)) throw new Error(`${file.name}: only JPEG, PNG or WebP images are allowed.`);
        if (!file.size) throw new Error(`${file.name}: this file is empty.`);
        if (file.size > maxMb * 1024 * 1024) throw new Error(`${file.name}: images must be ${maxMb} MB or smaller.`);
      }
      for (const file of selected) {
        await api.uploadImage(p.id, file);
        uploaded += 1;
      }
      setNotice(`${uploaded} photo${uploaded === 1 ? "" : "s"} uploaded. Your uploaded photos replace the illustrative demo gallery.`);
    } catch (e) {
      setError(`${uploaded ? `${uploaded} photo${uploaded === 1 ? "" : "s"} uploaded before the error. ` : ""}${(e as ApiError).message}`);
    } finally {
      if (uploaded) onChange();
      mutation.current = false;
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };

  const remove = async (imageId: number) => {
    if (mutation.current || archived) return;
    mutation.current = true;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.deleteImage(p.id, imageId);
      setNotice("Photo removed.");
      onChange();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      mutation.current = false;
      setBusy(false);
    }
  };

  return (
    <section id="photos" aria-label="Manage listing photos" className="scroll-mt-24">
    <Card className="space-y-4 p-5">
      <div>
        <h2 className="font-semibold">Photos</h2>
        <p className="text-sm text-slate-500">Upload only photos you took or have permission to use. JPEG, PNG or WebP, up to {maxMb} MB each, {maxImages} per listing. {p.images.length}/{maxImages} uploaded.</p>
        {p.images.length === 0 && <p className="mt-2 text-sm text-slate-500">Illustrative demo photos appear until you upload the property&apos;s own photos.</p>}
        {archived && <p className="mt-2 text-sm text-amber-700">Archived listings cannot be edited.</p>}
      </div>
      {p.images.length > 0 && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {p.images.map((im) => (
            <div key={im.id} className="group relative aspect-[4/3] overflow-hidden rounded-lg border border-slate-200">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={mediaUrl(im.url) ?? ""} alt="Listing photo" className="h-full w-full object-cover" />
              <button type="button" disabled={busy || archived} aria-label={`Remove photo ${im.ordering + 1}`} onClick={() => remove(im.id)} className="absolute right-1 top-1 rounded bg-white/90 px-2 py-0.5 text-xs text-red-700 shadow disabled:opacity-50">Remove</button>
            </div>
          ))}
        </div>
      )}
      <input ref={input} type="file" accept={TYPES.join(",")} multiple disabled={busy || archived} className="hidden" onChange={(e) => upload(e.target.files)} aria-label="Upload photos" />
      <Button type="button" variant="secondary" onClick={() => input.current?.click()} loading={busy} disabled={busy || archived || p.images.length >= maxImages}>Upload photos</Button>
      {notice && <div role="status"><Alert tone="green">{notice}</Alert></div>}
      {error && <Alert tone="red">{error}</Alert>}
    </Card>
    </section>
  );
}
