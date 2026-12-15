import type {
  PublicFormInfo,
  EnquiryInput,
  LeadStatus,
  LeadPriority,
  LeadSource,
  ContactMethod,
  FollowUpScope,
  AISuggestionKind,
  AISuggestionStatus,
} from '@/types/api';

export type LoginForm = { email: string; password: string };
export type RegisterForm = {
  name: string;
  organization_name: string;
  email: string;
  password: string;
  confirm_password: string;
};
export type ResetForm = { token: string; password: string; confirm_password: string };

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const PHONE_PATTERN = /^[+\d][\d\s()-]{6,19}$/;

export function validateEmail(value: string): string | undefined {
  if (!value.trim()) return 'Enter your email address.';
  if (!EMAIL_PATTERN.test(value.trim())) return 'Enter a valid email address, like name@example.com.';
  return undefined;
}

export function validatePassword(value: string, { required = true } = {}): string | undefined {
  if (!value) return required ? 'Enter your password.' : undefined;
  if (value.length < 10) return 'Use at least 10 characters.';
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) {
    return 'Include at least one letter and one number.';
  }
  return undefined;
}

export function validatePhone(value: string): string | undefined {
  if (!value.trim()) return undefined;
  if (!PHONE_PATTERN.test(value.trim())) return 'Enter a valid phone number with at least 7 digits.';
  return undefined;
}

export function validateLogin(values: LoginForm): Partial<Record<keyof LoginForm, string>> {
  return {
    email: validateEmail(values.email),
    password: values.password ? undefined : 'Enter your password.',
  };
}

export function validateRegister(
  values: RegisterForm,
): Partial<Record<keyof RegisterForm, string>> {
  const errors: Partial<Record<keyof RegisterForm, string>> = {
    name: values.name.trim() ? undefined : 'Enter your full name.',
    organization_name: values.organization_name.trim()
      ? undefined
      : 'Enter your institute or organisation name.',
    email: validateEmail(values.email),
    password: validatePassword(values.password),
  };
  if (!errors.password && values.confirm_password !== values.password) {
    errors.confirm_password = 'Passwords do not match.';
  }
  if (!values.confirm_password) errors.confirm_password = 'Repeat your password.';
  return errors;
}

export function validateReset(values: ResetForm): Partial<Record<keyof ResetForm, string>> {
  const errors: Partial<Record<keyof ResetForm, string>> = {
    password: validatePassword(values.password),
  };
  if (values.confirm_password !== values.password) {
    errors.confirm_password = 'Passwords do not match.';
  }
  if (!values.confirm_password) errors.confirm_password = 'Repeat your password.';
  return errors;
}

export function validateEnquiry(values: {
  name: string;
  email: string;
  phone: string;
  message: string;
}): Partial<Record<'name' | 'email' | 'phone' | 'message', string>> {
  const errors: Partial<Record<'name' | 'email' | 'phone' | 'message', string>> = {
    name: values.name.trim() ? undefined : 'Enter your name.',
    phone: validatePhone(values.phone),
    message:
      values.message.length > 2000 ? 'Please keep the message under 2,000 characters.' : undefined,
  };
  if (values.email.trim()) errors.email = validateEmail(values.email);
  if (!values.email.trim() && !values.phone.trim()) {
    errors.email = 'Add an email address or a phone number so we can reply.';
    errors.phone = 'Add an email address or a phone number so we can reply.';
  }
  return errors;
}

export function hasErrors(errors: Record<string, string | undefined>): boolean {
  return Object.values(errors).some(Boolean);
}

export const emptyEnquiry: {
  name: string;
  email: string;
  phone: string;
  course_interest: string;
  preferred_contact_method: ContactMethod | '';
  message: string;
  honeypot: string;
} = {
  name: '',
  email: '',
  phone: '',
  course_interest: '',
  preferred_contact_method: '',
  message: '',
  honeypot: '',
};

export type PublicFormState = {
  info: PublicFormInfo | null;
};

export function cleanEnquiry(values: {
  name: string;
  email: string;
  phone: string;
  course_interest: string;
  preferred_contact_method: ContactMethod | '';
  message: string;
  honeypot: string;
}): EnquiryInput {
  return {
    name: values.name.trim(),
    email: values.email.trim() || null,
    phone: values.phone.trim() || null,
    course_interest: values.course_interest || null,
    preferred_contact_method: values.preferred_contact_method || null,
    message: values.message.trim() || null,
    honeypot: values.honeypot || undefined,
  };
}

export const statusOrder: LeadStatus[] = [
  'new',
  'contacted',
  'qualified',
  'converted',
  'lost',
  'archived',
];
export const priorityOrder: LeadPriority[] = ['urgent', 'high', 'medium', 'low'];
export const sourceOrder: LeadSource[] = [
  'website_form',
  'referral',
  'walk_in',
  'phone',
  'whatsapp',
  'social',
  'event',
  'other',
];
export const contactOrder: ContactMethod[] = ['whatsapp', 'phone', 'email', 'sms'];
export const followUpScopeOrder: FollowUpScope[] = [
  'all',
  'today',
  'overdue',
  'upcoming',
  'completed',
];
export const aiKindOrder: AISuggestionKind[] = [
  'summary',
  'categorization',
  'reply_draft',
  'priority',
];
export const aiStatusOrder: AISuggestionStatus[] = [
  'ready',
  'applied',
  'dismissed',
  'failed',
];
