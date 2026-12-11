import NextAuth, { type NextAuthConfig } from "next-auth";
import Cognito from "next-auth/providers/cognito";
import Credentials from "next-auth/providers/credentials";

// Local runs sign in with an email and no password, so the app can be used and
// tested without an identity provider. It needs AUTH_LOCAL_LOGIN=1 and is refused
// whenever Cognito is configured, so a deployment with a real identity provider
// cannot offer it as well. The e2e tests run a production build, which is why this
// does not key off NODE_ENV.
const localLoginEnabled = process.env.AUTH_LOCAL_LOGIN === "1" && !process.env.AUTH_COGNITO_ID;

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const providers: NextAuthConfig["providers"] = [];
if (localLoginEnabled) {
  providers.push(
    Credentials({
      id: "local",
      name: "Local sign-in",
      credentials: { email: { label: "Email", type: "email" } },
      authorize(credentials) {
        const email = String(credentials?.email ?? "")
          .trim()
          .toLowerCase();
        return EMAIL.test(email) ? { id: email, email } : null;
      },
    }),
  );
}
if (process.env.AUTH_COGNITO_ID) {
  providers.push(Cognito);
}

export const { handlers, auth, signIn, signOut } = NextAuth({
  providers,
  session: { strategy: "jwt", maxAge: 8 * 60 * 60 },
  pages: { signIn: "/signin" },
});

export const LOCAL_LOGIN = localLoginEnabled;
