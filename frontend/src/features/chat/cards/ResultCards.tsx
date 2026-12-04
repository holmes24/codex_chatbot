import { CheckCircle2, Droplet, FileText, Home, Landmark, MapPin, Navigation, Plane, Star, Train, Car, User } from "lucide-react";
import type { ReactNode } from "react";
import type { Card } from "../../../types";
import { Field, TestDataTag, Unavailable, fmtDate } from "../../../components/ui/primitives";
import { ActionForm } from "./ActionForm";

export interface CardCallbacks {
  onStartAction?: (type: string, args: Record<string, any>) => void;
  onActionDone?: (resp: any) => void;
  conversationId?: string;
  language?: string;
}

function Shell({ title, icon, mock, children, right }: { title: string; icon: ReactNode; mock?: boolean; children: ReactNode; right?: ReactNode }) {
  return (
    <div className="card overflow-hidden animate-rise">
      <div className="flex items-center gap-2.5 border-b border-slate-100 bg-slate-50/60 px-4 py-2.5">
        <span className="shrink-0 text-brand-600">{icon}</span>
        <p className="min-w-0 truncate text-sm font-semibold text-ink-900">{title}</p>
        <div className="ml-auto flex shrink-0 items-center gap-2">{right}<TestDataTag show={!!mock} /></div>
      </div>
      <div className="p-4">{children}</div>
    </div>
  );
}

const stripHtml = (html: string) => (new DOMParser().parseFromString(html || "", "text/html").body.textContent || "").trim();
const mapsUrl = (lat: number, lng: number) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
const humanize = (k: string) => k.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/[_-]/g, " ").replace(/^\w/, (c) => c.toUpperCase());
const looksLikeDate = (v: unknown) => typeof v === "string" && /^\d{4}-\d{2}-\d{2}T/.test(v);

/** Generic renderer for endpoints whose response format is not documented (grievance status, van tracking). */
function RecordsCard({ data, mock }: { data: any; mock: boolean }) {
  const records: any[] | null = data.records;
  return (
    <Shell title={data.title} icon={<FileText className="size-4" />} mock={mock}>
      {records ? (
        <div className="space-y-2.5">
          {records.map((r, i) => (
            <div key={i} className="grid grid-cols-2 gap-x-4 gap-y-2 rounded-xl border border-slate-200 p-3 sm:grid-cols-3">
              {typeof r === "object" && r !== null
                ? Object.entries(r).filter(([, v]) => v !== null && v !== "" && typeof v !== "object").map(([k, v]) => (
                  <Field key={k} label={humanize(k)} value={<span className="whitespace-normal">{looksLikeDate(v) ? fmtDate(v as string, true) : String(v)}</span>} />
                ))
                : <p className="text-sm">{String(r)}</p>}
            </div>
          ))}
        </div>
      ) : (
        <pre className="max-h-64 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100 scroll-thin">{JSON.stringify(data.raw, null, 2)}</pre>
      )}
      {data.note && <p className="mt-2 text-[11px] text-ink-500">{data.note}</p>}
    </Shell>
  );
}

function ProfileCard({ data, mock }: { data: any; mock: boolean }) {
  return (
    <Shell title="My details" icon={<Home className="size-4" />} mock={mock}>
      <div className="mb-4 flex items-center gap-3">
        <div className="grid size-11 place-items-center rounded-full bg-brand-100 text-brand-700"><User className="size-5" /></div>
        <div><p className="font-semibold">{data.name}</p><p className="text-xs text-ink-500">{data.ulbName}</p></div>
      </div>
      <div className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
        <Field label="House ID" value={<span className="font-mono">{data.houseId}</span>} />
        <Field label="Area" value={data.areaName} />
        <Field label="Ward" value={data.wardName} />
        <Field label="Zone" value={data.zoneName} />
        <Field label="Mobile" value={data.mobile} />
        <Field label="Email" value={data.email} />
        <div className="col-span-2 sm:col-span-3"><Field label="Address" value={data.address} /></div>
      </div>
    </Shell>
  );
}

function ReceiptCard({ data, mock }: { data: any; mock: boolean }) {
  return (
    <div className="card overflow-hidden animate-rise ring-1 ring-emerald-200">
      <div className="flex items-center gap-2.5 bg-emerald-50 px-4 py-3">
        <CheckCircle2 className="size-5 text-emerald-600" />
        <p className="font-semibold text-emerald-900">{data.action_type === "grievance_submit" ? "Complaint registered" : `${data.title} - submitted`}</p>
        <TestDataTag show={mock} className="ml-auto" />
      </div>
      <div className="grid grid-cols-2 gap-3 p-4 sm:grid-cols-4">
        {data.complaintNo && <Field label="Complaint no." value={<span className="font-mono text-brand-700">{data.complaintNo}</span>} />}
        {data.currentLevel && <Field label="Current level" value={data.currentLevel} />}
        {data.dueDate && <Field label="Resolve by" value={fmtDate(data.dueDate, true)} />}
        {data.issue && <Field label="Issue" value={data.issue} />}
        {data.toiletName && <Field label="Toilet" value={data.toiletName} />}
        {data.rating && <Field label="Rating" value={data.rating} />}
        {data.donor && <Field label="Donor" value={`${data.donor} (${data.blood_group})`} />}
        <div className="col-span-2 sm:col-span-4"><Field label="Department response" value={<span className="whitespace-normal">{data.message}</span>} /></div>
      </div>
    </div>
  );
}

export function CardRenderer({ card, cb }: { card: Card; cb?: CardCallbacks }) {
  const { type, data } = card;
  const mock = card.source === "mock";
  switch (type) {
    case "profile": return <ProfileCard data={data} mock={mock} />;
    case "records": return <RecordsCard data={data} mock={mock} />;
    case "receipt": return <ReceiptCard data={data} mock={mock} />;
    case "unavailable": return <Unavailable reason={data.reason} feature={data.feature} />;
    case "action": return <ActionForm action={data} cb={cb} />;
    case "toilets":
      return (
        <Shell title="Public toilets" icon={<MapPin className="size-4" />} mock={mock}>
          <div className="space-y-2.5">
            {data.map((t: any) => (
              <div key={t.toiletId} className="flex items-start gap-3 rounded-xl border border-slate-200 p-3.5">
                <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600"><MapPin className="size-5" /></div>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{t.toiletName}</p>
                  <p className="text-sm text-ink-500">{t.toiletAddress}</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <a className="btn-ghost !px-3 !py-1.5 !text-xs" href={mapsUrl(t.latitude, t.longitude)} target="_blank" rel="noreferrer"><Navigation className="size-3.5" /> Get direction</a>
                    {cb?.onStartAction && <button className="btn-ghost !px-3 !py-1.5 !text-xs" onClick={() => cb.onStartAction!("toilet_feedback", { toilet_id: t.toiletId })}><Star className="size-3.5" /> Feedback</button>}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Shell>
      );
    case "donors":
      return (
        <Shell title={`Registered blood donors (${data.length})`} icon={<Droplet className="size-4" />} mock={mock}>
          {data.length ? (
            <div className="grid gap-2 sm:grid-cols-2">
              {data.map((d: any) => (
                <div key={d.bdR_Id} className="flex items-center gap-3 rounded-xl border border-slate-200 p-3">
                  <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-rose-50 text-sm font-bold text-rose-600">{d.bD_BGType}</div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold">{d.bD_Name}</p>
                    <p className="text-xs text-ink-500">{d.bD_Age} yrs · {d.bD_Gender}{d.bD_District ? ` · ${d.bD_District}` : ""}</p>
                  </div>
                  {cb?.onStartAction && <button className="btn-primary !px-3 !py-1.5 !text-xs" onClick={() => cb.onStartAction!("blood_request", { donor_id: d.bdR_Id })}>Request</button>}
                </div>
              ))}
            </div>
          ) : <p className="text-sm text-ink-500">No donors match this blood group.</p>}
        </Shell>
      );
    case "city_info":
      return (
        <Shell title="My City" icon={<Landmark className="size-4" />} mock={mock}>
          <div className="space-y-3">
            {data.map((c: any) => (
              <div key={c.cityAttractionId}>
                <p className="text-sm font-semibold">{c.title} <span className="text-xs font-medium text-ink-500">· {c.cityAttraction}</span></p>
                <p className="text-sm text-ink-700">{stripHtml(c.cityinfo)}</p>
                {c.cityImages?.filter((i: any) => i.isActive).slice(0, 3).map((i: any) => <img key={i.cityImgId} src={i.cityImgUrl} alt={c.title} className="mt-2 h-24 rounded-lg object-cover" />)}
              </div>
            ))}
          </div>
        </Shell>
      );
    case "how_to_reach":
      return (
        <Shell title="How to reach" icon={<Navigation className="size-4" />} mock={mock}>
          <div className="space-y-3">
            {([["By road", data.byRoad, Car], ["By train", data.byTrain, Train], ["By air", data.byAir, Plane]] as const).map(([label, text, Icon]) => (
              <div key={label} className="flex gap-3">
                <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-brand-50 text-brand-600"><Icon className="size-4" /></div>
                <div><p className="text-sm font-semibold">{label}</p><p className="text-sm text-ink-700">{text}</p></div>
              </div>
            ))}
          </div>
        </Shell>
      );
    default: return null;
  }
}
