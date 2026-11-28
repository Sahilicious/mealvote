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

export interface DemandOptionEstimate {
  option_id: number;
  dish_id: number;
  dish_name: string;
  category: string;
  display_order: number;
  estimated_votes: number;
  same_dish_history_count: number;
  prior_history_count: number;
  prior_source: string;
  confidence: 'high' | 'medium' | 'low' | 'none';
  explanation: string;
}

export interface MenuDemandEstimate {
  menu_id: number;
  menu_date: string;
  menu_status: 'open' | 'closed';
  total_estimated_votes: number;
  options: DemandOptionEstimate[];
  interpretation: string;
}

export interface CanteenAnalytics {
  canteen_id: number;
  canteen_name: string;
  filters: { start_date: string; end_date: string; dish_id: number | null; menu_id: number | null };
  historical_votes_by_date: Array<{ date: string; vote_count: number }>;
  popular_dishes: Array<{ dish_id: number; dish_name: string; category: string; vote_count: number; average_rating: number | null; rating_count: number }>;
  recent_option_distribution: Array<{ menu_id: number; menu_date: string; dish_id: number; dish_name: string; display_order: number; vote_count: number }>;
  average_voting_participation: number | null;
  completed_menu_count: number;
  winner_trends: { outcomes: { winner: number; tie: number; no_votes: number }; winning_dishes: Array<{ dish_name: string; win_count: number }> };
  customer_satisfaction: { average_rating: number | null; rating_count: number };
  demand_estimates: MenuDemandEstimate[];
  estimate_vs_actual: Array<{ menu_id: number; menu_date: string; options: Array<{ option_id: number; dish_id: number; dish_name: string; estimated_votes: number; actual_votes: number; confidence: string }> }>;
  estimation_method: { history_days: number; same_dish_minimum_for_medium_confidence: number; same_dish_high_confidence_threshold: number; prior_strength_observations: number; recency_half_life_days: number; note: string };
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
