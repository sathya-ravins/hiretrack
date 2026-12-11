import { redirect } from "next/navigation";

import { LOCAL_LOGIN, auth, signIn } from "@/auth";

export default async function SignInPage() {
  if ((await auth())?.user?.email) redirect("/");

  return (
    <section className="ruled">
      <h1>Sign in</h1>
      {LOCAL_LOGIN ? (
        <form
          className="sheet"
          action={async (form: FormData) => {
            "use server";
            await signIn("local", { email: form.get("email"), redirectTo: "/" });
          }}
        >
          <p className="lede">
            Local sign-in: any email address, no password. It exists for development and tests, and
            is off whenever a real identity provider is configured.
          </p>
          <label>
            Email
            <input name="email" type="email" required autoComplete="email" />
          </label>
          <button type="submit">Sign in</button>
        </form>
      ) : (
        <form
          action={async () => {
            "use server";
            await signIn("cognito", { redirectTo: "/" });
          }}
        >
          <button type="submit">Sign in with your account</button>
        </form>
      )}
    </section>
  );
}
