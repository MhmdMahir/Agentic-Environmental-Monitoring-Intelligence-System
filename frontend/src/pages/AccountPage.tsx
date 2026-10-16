import { useEffect, useState } from "react";
import ResetPassword from "@/ResetPassword";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { currentUser } from "@/components/watermelon/tallie-dashboard/data";

const MAX_DESCRIPTION = 2000;

function CompanyDescription() {
  const [saved, setSaved] = useState<string | null>(null); // null = loading
  const [draft, setDraft] = useState("");
  const [status, setStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const canEdit = currentUser.isAdmin;

  useEffect(() => {
    fetch("/company/description")
      .then((r) => (r.ok ? r.json() : { description: "" }))
      .then(({ description }) => {
        setSaved(description);
        setDraft(description);
      });
  }, []);

  async function save() {
    setStatus("saving");
    const r = await fetch("/company/description", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description: draft }),
    });
    if (!r.ok) return setStatus("error");
    const { description } = await r.json();
    setSaved(description);
    setDraft(description);
    setStatus("saved");
  }

  if (saved === null) return <p className="text-sm text-muted-foreground">Loading…</p>;

  if (!canEdit)
    return (
      <p className="rounded-xl border bg-zinc-50 p-4 text-sm whitespace-pre-wrap dark:bg-card">
        {saved || <span className="text-muted-foreground">No description yet.</span>}
      </p>
    );

  return (
    <div className="flex flex-col gap-3">
      <Textarea
        value={draft}
        maxLength={MAX_DESCRIPTION}
        rows={5}
        placeholder="Describe your company…"
        aria-label="Company description"
        onChange={(event) => {
          setDraft(event.target.value);
          setStatus("idle");
        }}
      />
      <div className="flex items-center gap-3">
        <Button
          className="w-fit"
          disabled={draft === saved || status === "saving"}
          onClick={save}
        >
          {status === "saving" ? "Saving…" : "Save"}
        </Button>
        {status === "saved" && <span className="text-sm text-muted-foreground">Saved</span>}
        {status === "error" && <span className="text-sm text-destructive">Couldn't save</span>}
        <span className="ml-auto text-xs text-muted-foreground">
          {draft.length}/{MAX_DESCRIPTION}
        </span>
      </div>
    </div>
  );
}

export default function AccountPage() {
  return (
    <div className="flex flex-col gap-10 px-4 py-6 md:px-8 md:py-10">
      <div className="flex flex-col gap-1">
        <h1 className="font-serif text-3xl leading-snug tracking-tight">
          Account
        </h1>
        <p className="text-lg text-muted-foreground">
          Your profile and password
        </p>
      </div>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Profile</h2>
        <div className="flex items-center gap-4 rounded-xl border bg-zinc-50 p-4 dark:bg-card">
          <img
            src={currentUser.avatar}
            alt=""
            className="size-16 rounded-xl border bg-muted object-cover"
          />
          <dl className="grid gap-1 text-sm">
            <div>
              <dt className="inline text-muted-foreground">Username: </dt>
              <dd className="inline font-medium">{currentUser.name}</dd>
            </div>
            <div>
              <dt className="inline text-muted-foreground">Email: </dt>
              <dd className="inline font-medium">{currentUser.email || "—"}</dd>
            </div>
            <div>
              <dt className="inline text-muted-foreground">Organization: </dt>
              <dd className="inline font-medium">{currentUser.company}</dd>
            </div>
          </dl>
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Company description</h2>
        <CompanyDescription />
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Change password</h2>
        <ResetPassword />
      </section>
    </div>
  );
}
