/** Formatting helpers shared by the dashboards. */

export function percent(rate: number): string {
  return `${Math.round(rate * 1000) / 10}%`;
}

export function days(value: number | null): string {
  if (value === null) {
    return "n/a";
  }
  return `${value.toFixed(1)} d`;
}

const shortDate = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});

/** "2026-11-23" -> "23 Nov" (dates from the API are UTC calendar dates). */
export function weekLabel(isoDate: string): string {
  return shortDate.format(new Date(`${isoDate}T00:00:00Z`));
}

/** "Due in 3 days" / "Due today" / "4 days overdue". */
export function dueLabel(daysUntilDue: number | null, daysOverdue: number | null): string {
  if (daysOverdue !== null) {
    return `${daysOverdue} ${daysOverdue === 1 ? "day" : "days"} overdue`;
  }
  if (daysUntilDue === null) {
    return "No due date";
  }
  if (daysUntilDue === 0) {
    return "Due today";
  }
  return `Due in ${daysUntilDue} ${daysUntilDue === 1 ? "day" : "days"}`;
}
