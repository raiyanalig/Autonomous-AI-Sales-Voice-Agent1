"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";
import { ErrorDisplay } from "@/components/ui/error-display";
import { Input } from "@/components/ui/input";
import { authErrorMessage } from "@/lib/auth/messages";

const MIN_PASSWORD_LENGTH = 12;

export function RegisterForm() {
  const { register } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [organizationName, setOrganizationName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function validate(): string | null {
    if (fullName.trim().length < 2) {
      return "Enter your full name.";
    }
    if (organizationName.trim().length < 2) {
      return "Enter your organization name.";
    }
    if (!email.trim()) {
      return "Enter your work email.";
    }
    if (password.length < MIN_PASSWORD_LENGTH) {
      return `Password must be at least ${MIN_PASSWORD_LENGTH} characters.`;
    }
    if (!/[A-Za-z]/.test(password) || !/[0-9]/.test(password)) {
      return "Password must include at least one letter and one number.";
    }
    return null;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    const validationError = validate();
    if (validationError) {
      setError(validationError);
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: fullName.trim(),
        organization_name: organizationName.trim(),
        email: email.trim(),
        password,
      });
      router.replace("/");
    } catch (caught) {
      setError(authErrorMessage(caught, "register"));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div>
      <h1 className="text-xl font-semibold tracking-tight text-ink">
        Create your workspace
      </h1>
      <p className="mt-1 text-sm text-ink-muted">
        This creates your user account, your organization, and an owner
        membership.
      </p>

      <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
        {error ? <ErrorDisplay message={error} /> : null}

        <Input
          label="Full name"
          name="full_name"
          autoComplete="name"
          value={fullName}
          onChange={(event) => setFullName(event.target.value)}
          disabled={submitting}
          required
        />
        <Input
          label="Organization name"
          name="organization_name"
          autoComplete="organization"
          value={organizationName}
          onChange={(event) => setOrganizationName(event.target.value)}
          disabled={submitting}
          required
        />
        <Input
          label="Work email"
          type="email"
          name="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          disabled={submitting}
          required
        />
        <Input
          label="Password"
          type="password"
          name="password"
          autoComplete="new-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          hint={`At least ${MIN_PASSWORD_LENGTH} characters with a letter and a number.`}
          disabled={submitting}
          required
        />

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Creating workspace…" : "Create workspace"}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-ink-muted">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-brand hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}
