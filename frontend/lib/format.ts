import { config } from "@/lib/config";

const money = new Intl.NumberFormat(config.locale, {
  style: "currency",
  currency: config.currency,
});

/** Prices arrive as text such as "8.50". For display only: the backend does all the sums. */
export function formatPrice(price: string) {
  return money.format(Number(price));
}
