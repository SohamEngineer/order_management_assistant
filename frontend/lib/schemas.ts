/** Form validation. The backend must validate the same rules again. */
import { z } from "zod";

export const emailSchema = z
  .string()
  .trim()
  .toLowerCase()
  .min(1, "Enter your email address.")
  .pipe(z.email("Enter a valid email address."));

export const PASSWORD_RULES = [
  { label: "8 or more characters", test: (value: string) => value.length >= 8 },
  { label: "At least one letter", test: (value: string) => /[A-Za-z]/.test(value) },
  { label: "At least one number", test: (value: string) => /\d/.test(value) },
] as const;

export const newPasswordSchema = z
  .string()
  .max(128, "Use at most 128 characters.")
  .refine(
    (value) => PASSWORD_RULES.every((rule) => rule.test(value)),
    "Meet all the password rules below.",
  );

export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, "Enter your password."),
  remember: z.boolean(),
});

/** Step one of sign up. */
export const signupDetailsSchema = z.object({
  name: z.string().trim().min(2, "Enter your full name.").max(80, "Use at most 80 characters."),
  email: emailSchema,
});

export const signupSchema = signupDetailsSchema
  .extend({
    password: newPasswordSchema,
    confirmPassword: z.string().min(1, "Confirm your password."),
    acceptTerms: z.boolean().refine(Boolean, "Accept the terms to continue."),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "The passwords do not match.",
    path: ["confirmPassword"],
  });

/** 0 (empty) to 4 (strong). Guidance only: the rules above decide what is allowed. */
export function passwordScore(password: string) {
  if (!password) return 0;
  if (password.length < 8) return 1;
  const points = [
    /\d/.test(password),
    /[a-z]/.test(password) && /[A-Z]/.test(password),
    /[^A-Za-z0-9]/.test(password) || password.length >= 14,
  ].filter(Boolean).length;
  return 1 + points;
}

export const profileSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Enter your full name.")
    .max(100, "Use at most 100 characters."),
  phone: z
    .string()
    .trim()
    .max(20, "Use at most 20 characters.")
    .regex(/^(\+?[0-9 -]*[0-9][0-9 -]*)?$/, "Use digits, spaces, hyphens and an optional +."),
});

export const passwordChangeSchema = z.object({
  current_password: z.string().min(1, "Enter your current password."),
  new_password: newPasswordSchema,
});

/** Empty text is sent as null. */
const optionalText = (max: number) =>
  z
    .string()
    .trim()
    .max(max, `Use at most ${max} characters.`)
    .transform((value) => value || null);

const wholeNumber = (min: number, max: number) =>
  z
    .string()
    .trim()
    .refine(
      (value) => /^\d{1,4}$/.test(value) && Number(value) >= min && Number(value) <= max,
      `Enter a whole number from ${min} to ${max}.`,
    )
    .transform(Number);

const empty = z.literal("").transform(() => null);

/** "" means nobody has checked yet, which is different from "no". */
const yesNoUnknown = z
  .enum(["", "yes", "no"])
  .transform((value) => (value === "" ? null : value === "yes"));

export const menuItemSchema = z
  .object({
    name: z
      .string()
      .trim()
      .min(2, "Enter a name with at least 2 characters.")
      .max(150, "Use at most 150 characters."),
    description: optionalText(2000),
    price: z
      .string()
      .trim()
      .regex(/^\d{1,4}(\.\d{1,2})?$/, "Enter a price such as 8.50, up to 9999.99.")
      .refine((value) => Number(value) > 0, "The price must be more than 0."),
    category_id: z.string().min(1, "Choose a category.").transform(Number),
    is_available: z.boolean(),
    is_active: z.boolean(),
    is_vegetarian: yesNoUnknown,
    is_vegan: yesNoUnknown,
    is_gluten_free: yesNoUnknown,
    spice_level: z.union([empty, wholeNumber(0, 3)]),
    ingredients: optionalText(2000),
    allergens: optionalText(500),
    dietary_info_verified: z.boolean(),
    preparation_time_minutes: z.union([empty, wholeNumber(1, 180)], {
      error: "Enter a whole number from 1 to 180, or leave it empty.",
    }),
  })
  .refine((item) => !item.dietary_info_verified || item.is_vegetarian !== null, {
    message: "Choose yes or no before you mark the details as verified.",
    path: ["is_vegetarian"],
  });

export type MenuItemInput = z.output<typeof menuItemSchema>;

export const categorySchema = z.object({
  name: z
    .string()
    .trim()
    .min(2, "Enter a name with at least 2 characters.")
    .max(100, "Use at most 100 characters."),
  description: optionalText(500),
  display_order: wholeNumber(0, 999),
});

export type CategoryInput = z.output<typeof categorySchema>;

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const IMAGE_ACCEPT = IMAGE_TYPES.join(",");

/** The reason a file is refused, or undefined when it is fine. */
export function imageProblem(file: { type: string; size: number }) {
  if (!IMAGE_TYPES.includes(file.type)) return "Choose a JPEG, PNG or WebP image.";
  if (file.size > 2 * 1024 * 1024) return "The image must be 2 MB or smaller.";
  return undefined;
}
