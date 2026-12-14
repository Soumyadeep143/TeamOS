/**
 * First-run guidance.
 *
 * The panel opened on a dashboard with numbers and no explanation of what any of it was
 * for, which is the state in which people close a tool and do not come back. Three steps,
 * in the order they make the product make sense: keep the panel open, share something, bring
 * a teammate in. Dismissed once, remembered, and never shown again.
 */
export const ONBOARDING_KEY = "teamos.onboardingDismissed";

export interface OnboardingStep {
  title: string;
  detail: string;
}

export const ONBOARDING_STEPS: OnboardingStep[] = [
  {
    title: "Keep the panel open",
    detail: "Pin the side panel from the popup so it stays beside the page you are working on."
  },
  {
    title: "Share what you are reading",
    detail: "Right-click any page to share it, or paste a link in the Feed tab. Your team sees it immediately."
  },
  {
    title: "Bring your team in",
    detail: "Invite a teammate from the Team tab. Invitations are single use and expire after a week."
  }
];

/** Whether to show the card. Anything but an explicit dismissal shows it. */
export function shouldShowOnboarding(stored: Record<string, unknown> | null | undefined): boolean {
  return stored?.[ONBOARDING_KEY] !== true;
}
