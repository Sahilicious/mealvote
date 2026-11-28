export type Role = 'platform_admin' | 'canteen_owner' | 'chef' | 'customer';

export interface UserProfile {
  id: number;
  full_name: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokens {
  access: string;
  refresh: string;
  user: UserProfile;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Canteen {
  id: number;
  name: string;
  description: string;
  address: string;
  owner: number;
  owner_name: string;
  contact_number: string;
  is_active: boolean;
  created_at: string;
}

export type PublicCanteen = Pick<Canteen, 'id' | 'name' | 'description' | 'address' | 'contact_number' | 'is_active' | 'created_at'>;

export interface CanteenQrCode {
  canteen_id: number;
  url: string;
  is_active: boolean;
  image_data_url: string | null;
}

export interface CanteenPayload {
  name: string;
  description: string;
  address: string;
  contact_number: string;
}

export interface MenuOption {
  id: number;
  dish: number;
  dish_name: string;
  display_order: number;
}

export interface DailyMenu {
  id: number;
  canteen: number;
  canteen_name: string;
  menu_date: string;
  voting_deadline: string;
  status: 'draft' | 'open' | 'closed';
  created_at: string;
  options: MenuOption[];
}

export interface Vote {
  id: number;
  daily_menu: number;
  menu_option_id: number;
  dish_id: number;
  dish_name: string;
  created_at: string;
  updated_at: string;
}

export interface VoteOptionResult {
  option_id: number;
  dish_id: number;
  dish_name: string;
  display_order: number;
  vote_count: number;
}

export interface VoteResults {
  menu_id: number;
  canteen_id: number;
  canteen_name: string;
  menu_date: string;
  voting_deadline: string;
  menu_status: 'open' | 'closed';
  voting_status: 'open' | 'closed';
  total_vote_count: number;
  options: VoteOptionResult[];
  winner_status: 'winner' | 'tie' | 'no_votes';
  winning_options: VoteOptionResult[];
}

export interface MealFeedback {
  id: number;
  canteen_id: number;
  canteen_name: string;
  dish_id: number;
  dish_name: string;
  rating: number;
  comment: string;
  meal_date: string;
}

export interface CanteenMember {
  id: number;
  user_id: number;
  full_name: string;
  email: string;
  role: 'owner' | 'manager' | 'chef' | 'staff';
  created_at: string;
}

export interface RegistrationPayload {
  full_name: string;
  email: string;
  password: string;
  password_confirm: string;
}

export interface ApiErrorShape {
  detail?: string;
  [field: string]: unknown;
}
