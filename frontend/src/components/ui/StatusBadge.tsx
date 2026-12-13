import { Circle, CircleCheck, CircleAlert } from "lucide-react";

type StatusBadgeProps = {
  label: string;
  tone?: "neutral" | "accent" | "success";
};

export function StatusBadge({ label, tone = "neutral" }: StatusBadgeProps) {
  const Icon =
    tone === "success" ? CircleCheck : tone === "accent" ? CircleAlert : Circle;
  return (
    <span className={`status-badge status-badge--${tone}`}>
      <Icon size={14} aria-hidden="true" />
      {label}
    </span>
  );
}
