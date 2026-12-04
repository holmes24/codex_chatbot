import { Camera, CheckCircle2, ClipboardCheck, Loader2, Pencil, ShieldCheck, X, XCircle } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import type { PendingAction } from "../../../types";
import { api, ApiError } from "../../../services/api";
import { TestDataTag } from "../../../components/ui/primitives";
import type { CardCallbacks } from "./ResultCards";

type Step = "edit" | "review" | "submitting" | "done" | "cancelled";

function Err({ msg }: { msg?: string }) {
  return msg ? <p className="mt-1 text-xs font-medium text-rose-600">{msg}</p> : null;
}

function Row({ label, children, error, full }: { label: string; children: ReactNode; error?: string; full?: boolean }) {
  return (
    <div className={full ? "sm:col-span-2" : ""}>
      <label className="label">{label}</label>
      {children}
      <Err msg={error} />
    </div>
  );
}

export function ActionForm({ action, cb }: { action: PendingAction; cb?: CardCallbacks }) {
  const [f, setF] = useState<Record<string, any>>({ ...action.fields });
  const [step, setStep] = useState<Step>("edit");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [photo, setPhoto] = useState<{ url: string; name: string } | null>(null);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState<string>("");
  const o = action.options || {};
  const set = (k: string, v: any) => { setF((p) => ({ ...p, [k]: v })); setErrors((e) => ({ ...e, [k]: "" })); };

  const categories: any[] = o.grievance_types || [];
  const initialCat = useMemo(() => categories.find((c) => c.issues.some((i: any) => i.issueId === action.fields.issue_id))?.categoryId ?? "", []); // eslint-disable-line
  const [catId, setCatId] = useState<number | "">(initialCat);
  const issues = categories.find((c) => c.categoryId === catId)?.issues ?? [];

  async function onPhoto(file?: File) {
    if (!file) return;
    setUploading(true);
    try {
      const r = await api.upload(file);
      set("photo_upload_id", r.upload_id);
      setPhoto({ url: URL.createObjectURL(file), name: file.name });
    } catch (e) {
      setErrors((x) => ({ ...x, photo_upload_id: e instanceof ApiError ? e.message : "Upload failed" }));
    } finally {
      setUploading(false);
    }
  }

  function clientValidate(): boolean {
    const e: Record<string, string> = {};
    if (action.type === "grievance_submit") {
      if (!f.issue_id) e.issue_id = "Select a grievance type";
      if ((f.description || "").trim().length < 10) e.description = "Describe the problem (at least 10 characters)";
      if ((f.address || "").trim().length < 5) e.address = "Address is required";
      if ((f.landmark || "").trim().length < 2) e.landmark = "Landmark is required";
      if (!f.district_id) e.district_id = "Select a district";
      if (!f.photo_upload_id) e.photo_upload_id = "Attach a photo of the problem";
    }
    if (action.type === "toilet_feedback") {
      if (!f.toilet_id) e.toilet_id = "Select a toilet";
      if (!f.rating) e.rating = "Choose a rating";
    }
    if (action.type === "blood_request" && !f.donor_id) e.donor_id = "Select a donor";
    if (action.type === "city_idea") {
      if (!f.category) e.category = "Select a category";
      if ((f.remark || "").trim().length < 10) e.remark = "Write at least 10 characters";
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function submit(decision: "confirm" | "cancel") {
    setStep("submitting");
    try {
      const resp = await api.confirm(cb?.conversationId || "", action.action_id, decision, f, cb?.language || "en");
      if (resp.status === "validation_error") {
        setErrors(resp.errors || {});
        setNotice(resp.errors?._ || "Please fix the highlighted fields.");
        setStep("edit");
        return;
      }
      if (resp.status === "error") {
        setNotice(resp.message);
        setStep(resp.message.includes("unknown") ? "done" : "review");
        cb?.onActionDone?.(resp);
        return;
      }
      setStep(decision === "cancel" ? "cancelled" : "done");
      cb?.onActionDone?.(resp);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "Something went wrong");
      setStep("review");
    }
  }

  const summary: [string, ReactNode][] = (() => {
    switch (action.type) {
      case "grievance_submit": {
        const cat = categories.find((c) => c.categoryId === catId);
        const issue = cat?.issues.find((i: any) => i.issueId === Number(f.issue_id));
        return [["Category", cat?.categoryNameEn], ["Issue", issue?.issueNameEn], ["Description", f.description], ["Address", f.address],
          ["Landmark", f.landmark], ["District", o.districts?.find((d: any) => d.disid === Number(f.district_id))?.districtName],
          ["Zone", o.zones?.find((z: any) => String(z.zoneId) === String(f.zone_id))?.zoneName], ["Photo", photo ? <img src={photo.url} alt="Complaint" className="h-20 rounded-lg object-cover" /> : "-"],
          ["Citizen", `${o.citizen?.name} · ${o.citizen?.mobile} · House ${o.citizen?.houseId}`]];
      }
      case "toilet_feedback":
        return [["Toilet", o.toilets?.find((t: any) => t.toiletId === Number(f.toilet_id))?.toiletName], ["Rating", f.rating]];
      case "blood_donor_registration":
        return [["Name", f.name], ["Age", f.age], ["Gender", f.gender], ["Mobile", f.mobile], ["Email", f.email || "-"], ["Address", f.address], ["Blood group", f.blood_group], ["Last donation", f.last_donation_date || "-"]];
      case "blood_request": {
        const d = o.donors?.find((x: any) => x.bdR_Id === Number(f.donor_id));
        return [["Donor", d ? `${d.bD_Name} (${d.bD_BGType})` : "-"], ["What happens", "A blood request notification is sent to the donor's registered devices."]];
      }
      case "city_idea":
        return [["Category", f.category], ["Remark", f.remark], ["Address", f.address]];
    }
    return [];
  })();

  const header = (
    <div className="flex items-center gap-2.5 border-b border-slate-100 bg-brand-50/70 px-4 py-3">
      <ClipboardCheck className="size-4 text-brand-600" />
      <p className="text-sm font-semibold text-ink-900">{action.title}</p>
      <div className="ml-auto flex items-center gap-2">
        <span className="chip bg-white text-brand-700 ring-1 ring-brand-200">{step === "review" ? "Step 2 · Review" : step === "edit" ? "Step 1 · Details" : ""}</span>
        <TestDataTag show={action.source === "mock"} />
      </div>
    </div>
  );

  if (step === "done" || step === "cancelled") {
    return (
      <div className="card overflow-hidden">
        {header}
        <div className={`flex items-center gap-2 p-4 text-sm font-medium ${step === "done" ? "text-emerald-700" : "text-ink-500"}`}>
          {step === "done" ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />}
          {step === "done" ? (notice || "Submitted. See the confirmation below.") : "Cancelled. Nothing was submitted."}
        </div>
      </div>
    );
  }

  return (
    <div className="card overflow-hidden animate-rise ring-1 ring-brand-200">
      {header}
      <div className="p-4">
        {notice && <p className="mb-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700 ring-1 ring-rose-200">{notice}</p>}

        {step !== "edit" ? (
          <dl className="grid gap-x-6 gap-y-2.5 sm:grid-cols-2">
            {summary.map(([k, v]) => (
              <div key={k} className={k === "Description" || k === "Citizen" || k === "What happens" || k === "Remark" ? "sm:col-span-2" : ""}>
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-ink-300">{k}</dt>
                <dd className="text-sm text-ink-900 whitespace-pre-wrap">{v || "-"}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <div className="grid gap-3.5 sm:grid-cols-2">
            {action.type === "grievance_submit" && (<>
              <Row label="Grievance category *" error={errors.issue_id}>
                <select className="input" value={catId} onChange={(e) => { setCatId(e.target.value ? Number(e.target.value) : ""); set("issue_id", null); }}>
                  <option value="">Select category</option>
                  {categories.map((c) => <option key={c.categoryId} value={c.categoryId}>{c.categoryNameEn}</option>)}
                </select>
              </Row>
              <Row label="Issue *">
                <select className="input" value={f.issue_id ?? ""} disabled={!catId} onChange={(e) => set("issue_id", e.target.value ? Number(e.target.value) : null)}>
                  <option value="">Select issue</option>
                  {issues.map((i: any) => <option key={i.issueId} value={i.issueId}>{i.issueNameEn}</option>)}
                </select>
              </Row>
              <Row label="Grievance description *" error={errors.description} full>
                <textarea className="input min-h-20" maxLength={1000} value={f.description} onChange={(e) => set("description", e.target.value)} placeholder="Please describe the problem" />
              </Row>
              <Row label="Address *" error={errors.address} full>
                <textarea className="input min-h-16" value={f.address} onChange={(e) => set("address", e.target.value)} />
              </Row>
              <Row label="Landmark *" error={errors.landmark}><input className="input" value={f.landmark} onChange={(e) => set("landmark", e.target.value)} placeholder="e.g. near the park gate" /></Row>
              <Row label="PIN code" error={errors.pincode}><input className="input" inputMode="numeric" maxLength={6} value={f.pincode} onChange={(e) => set("pincode", e.target.value.replace(/\D/g, ""))} /></Row>
              <Row label="District *" error={errors.district_id}>
                <select className="input" value={f.district_id ?? ""} onChange={(e) => set("district_id", e.target.value ? Number(e.target.value) : null)}>
                  <option value="">Select district</option>
                  {(o.districts || []).map((d: any) => <option key={d.disid} value={d.disid}>{d.districtName}</option>)}
                </select>
              </Row>
              <Row label="Zone">
                <select className="input" value={f.zone_id ?? ""} onChange={(e) => set("zone_id", e.target.value || null)}>
                  <option value="">Select zone</option>
                  {(o.zones || []).map((z: any) => <option key={z.zoneId} value={z.zoneId}>{z.zoneName}</option>)}
                </select>
              </Row>
              <Row label="Photo *" error={errors.photo_upload_id} full>
                <div className="flex flex-wrap items-center gap-3">
                  <label className="btn-ghost cursor-pointer">
                    {uploading ? <Loader2 className="size-4 animate-spin" /> : <Camera className="size-4" />}
                    {photo ? "Change photo" : "Add photo"}
                    <input type="file" accept="image/jpeg,image/png" capture="environment" className="sr-only" onChange={(e) => onPhoto(e.target.files?.[0])} />
                  </label>
                  {photo && <img src={photo.url} alt="Selected complaint" className="h-14 w-20 rounded-lg object-cover ring-1 ring-slate-200" />}
                  <span className="text-xs text-ink-500">JPEG or PNG, up to 5 MB</span>
                </div>
              </Row>
              <p className="text-xs text-ink-500 sm:col-span-2">Submitting as <b>{o.citizen?.name}</b> · {o.citizen?.mobile} · House <span className="font-mono">{o.citizen?.houseId}</span> (from your verified profile)</p>
            </>)}

            {action.type === "toilet_feedback" && (<>
              <Row label="Toilet *" error={errors.toilet_id} full>
                <select className="input" value={f.toilet_id ?? ""} onChange={(e) => set("toilet_id", e.target.value ? Number(e.target.value) : null)}>
                  <option value="">Select toilet</option>
                  {(o.toilets || []).map((t: any) => <option key={t.toiletId} value={t.toiletId}>{t.toiletName} - {t.toiletAddress}</option>)}
                </select>
              </Row>
              <Row label="Your rating *" error={errors.rating} full>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {(o.ratings || []).map((r: string) => (
                    <button key={r} type="button" onClick={() => set("rating", r)}
                      className={`rounded-xl border px-3 py-2.5 text-sm font-semibold transition ${f.rating === r ? "border-brand-500 bg-brand-50 text-brand-700 ring-4 ring-brand-100" : "border-slate-200 hover:bg-slate-50"}`}>{r}</button>
                  ))}
                </div>
              </Row>
            </>)}

            {action.type === "blood_donor_registration" && (<>
              <Row label="Full name *" error={errors.name}><input className="input" value={f.name} onChange={(e) => set("name", e.target.value)} /></Row>
              <Row label="Age *" error={errors.age}><input className="input" type="number" min={18} max={65} value={f.age ?? ""} onChange={(e) => set("age", e.target.value)} /></Row>
              <Row label="Gender *" error={errors.gender}>
                <select className="input" value={f.gender} onChange={(e) => set("gender", e.target.value)}>
                  <option value="">Select gender</option>{(o.genders || []).map((g: string) => <option key={g}>{g}</option>)}
                </select>
              </Row>
              <Row label="Mobile number *" error={errors.mobile}><input className="input" inputMode="tel" maxLength={10} value={f.mobile} onChange={(e) => set("mobile", e.target.value.replace(/\D/g, ""))} /></Row>
              <Row label="Email" error={errors.email}><input className="input" type="email" value={f.email} onChange={(e) => set("email", e.target.value)} /></Row>
              <Row label="Blood group *" error={errors.blood_group}>
                <select className="input" value={f.blood_group ?? ""} onChange={(e) => set("blood_group", e.target.value)}>
                  <option value="">Select blood group</option>{(o.blood_groups || []).map((g: string) => <option key={g}>{g}</option>)}
                </select>
              </Row>
              <Row label="Address *" error={errors.address} full><textarea className="input min-h-16" value={f.address} onChange={(e) => set("address", e.target.value)} /></Row>
              <Row label="Last blood donation date" error={errors.last_donation_date}><input className="input" type="date" max={new Date().toISOString().slice(0, 10)} value={f.last_donation_date} onChange={(e) => set("last_donation_date", e.target.value)} /></Row>
            </>)}

            {action.type === "blood_request" && (
              <Row label="Donor *" error={errors.donor_id} full>
                <select className="input" value={f.donor_id ?? ""} onChange={(e) => set("donor_id", e.target.value ? Number(e.target.value) : null)}>
                  <option value="">Select donor</option>
                  {(o.donors || []).map((d: any) => <option key={d.bdR_Id} value={d.bdR_Id}>{d.bD_Name} · {d.bD_BGType} · {d.bD_Age} yrs</option>)}
                </select>
              </Row>
            )}

            {action.type === "city_idea" && (<>
              <Row label="Category *" error={errors.category} full>
                <div className="flex flex-col gap-2">
                  {(o.categories || []).map((c: string) => (
                    <label key={c} className="flex cursor-pointer items-center gap-2.5 text-sm">
                      <input type="radio" name={`cat-${action.action_id}`} checked={f.category === c} onChange={() => set("category", c)} className="size-4 accent-brand-600" /> {c}
                    </label>
                  ))}
                </div>
              </Row>
              <Row label="Your idea / remark *" error={errors.remark} full><textarea className="input min-h-24" maxLength={1000} value={f.remark} onChange={(e) => set("remark", e.target.value)} /></Row>
              <Row label="Address *" error={errors.address} full><input className="input" value={f.address} onChange={(e) => set("address", e.target.value)} /></Row>
            </>)}

          </div>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
          <span className="mr-auto inline-flex items-center gap-1.5 text-xs text-ink-500"><ShieldCheck className="size-3.5 text-leaf-600" /> Nothing is submitted until you confirm.</span>
          <button className="btn-ghost" disabled={step === "submitting"} onClick={() => submit("cancel")}><X className="size-4" /> Cancel</button>
          {step === "edit" ? (
            <button className="btn-primary" disabled={uploading} onClick={() => { setNotice(""); if (clientValidate()) setStep("review"); }}>Review</button>
          ) : (<>
            <button className="btn-ghost" disabled={step === "submitting"} onClick={() => setStep("edit")}><Pencil className="size-4" /> Edit</button>
            <button className="btn-primary" disabled={step === "submitting"} onClick={() => submit("confirm")}>
              {step === "submitting" ? <Loader2 className="size-4 animate-spin" /> : <CheckCircle2 className="size-4" />} Confirm & submit
            </button>
          </>)}
        </div>
      </div>
    </div>
  );
}
