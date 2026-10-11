// en-IN uses lakh and crore grouping: ₹5,00,000.
const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

export function formatInr(amount: number): string {
  return rupees.format(amount);
}

/** Share of the budget, clamped to 0-100, for drawing bar segments. */
export function budgetShare(part: number, budget: number): number {
  if (budget <= 0) return 0;
  return Math.min(100, Math.max(0, (part / budget) * 100));
}

/** Counts agenda lines such as "10:15-11:15 Session 2". */
export function sessionCount(agenda: string[]): number {
  return agenda.filter((line) => /Session \d+$/.test(line)).length;
}

export function formatCredits(count: number): string {
  return count === 1 ? "1 credit" : `${count} credits`;
}
