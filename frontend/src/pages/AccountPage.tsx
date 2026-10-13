import ResetPassword from "@/ResetPassword";
import { currentUser } from "@/components/watermelon/tallie-dashboard/data";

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
        <h2 className="text-lg font-medium">Change password</h2>
        <ResetPassword />
      </section>
    </div>
  );
}
