import { api } from '../lib/api';
import type {
  AuthTokens,
  Canteen,
  CanteenMember,
  CanteenPayload,
  CanteenQrCode,
  CanteenAnalytics,
  DailyMenu,
  MealFeedback,
  Page,
  PublicCanteen,
  RegistrationPayload,
  UserProfile,
  Vote,
  VoteResults,
} from '../types/api';

export const mealvoteApi = {
  async login(email: string, password: string) {
    const { data } = await api.post<AuthTokens>('/auth/login/', { email, password });
    return data;
  },
  async register(payload: RegistrationPayload) {
    const { data } = await api.post<{ full_name: string; email: string }>('/auth/register/', payload);
    return data;
  },
  async profile() {
    const { data } = await api.get<UserProfile>('/auth/profile/');
    return data;
  },
  async logout(refresh: string) {
    await api.post('/auth/logout/', { refresh });
  },
  async listCanteens(params: { search?: string; page?: number } = {}) {
    const { data } = await api.get<Page<Canteen>>('/canteens/', { params });
    return data;
  },
  async getCanteen(id: number) {
    const { data } = await api.get<Canteen>(`/canteens/${id}/`);
    return data;
  },
  async publicCanteen(id: number) {
    const { data } = await api.get<PublicCanteen>(`/public/canteens/${id}/`);
    return data;
  },
  async publicMenus(id: number, params: { date?: string; page?: number } = {}) {
    const { data } = await api.get<Page<DailyMenu>>(`/public/canteens/${id}/menus/`, { params });
    return data;
  },
  async canteenQrCode(id: number) {
    const { data } = await api.get<CanteenQrCode>(`/canteens/${id}/qr/`);
    return data;
  },
  async canteenAnalytics(id: number, params: { start_date?: string; end_date?: string; dish_id?: number; menu_id?: number } = {}) {
    const { data } = await api.get<CanteenAnalytics>(`/canteens/${id}/analytics/`, { params });
    return data;
  },
  async createCanteen(payload: CanteenPayload) {
    const { data } = await api.post<Canteen>('/canteens/', payload);
    return data;
  },
  async updateCanteen(id: number, payload: Partial<CanteenPayload>) {
    const { data } = await api.patch<Canteen>(`/canteens/${id}/`, payload);
    return data;
  },
  async setCanteenActive(id: number, is_active: boolean) {
    const { data } = await api.patch<Canteen>(`/canteens/${id}/status/`, { is_active });
    return data;
  },
  async listMembers(id: number) {
    const { data } = await api.get<Page<CanteenMember>>(`/canteens/${id}/members/`);
    return data;
  },
  async assignChef(canteenId: number, chef_id: number) {
    const { data } = await api.post<CanteenMember>(`/canteens/${canteenId}/chefs/`, { chef_id });
    return data;
  },
  async removeChef(canteenId: number, chefId: number) {
    await api.delete(`/canteens/${canteenId}/chefs/${chefId}/`);
  },
  async listMenus(canteenId: number, params: { date?: string; page?: number } = {}) {
    const { data } = await api.get<Page<DailyMenu>>(`/canteens/${canteenId}/menus/`, { params });
    return data;
  },
  async createMenu(canteenId: number, payload: { menu_date: string; voting_deadline: string; options: number[] }) {
    const { data } = await api.post<DailyMenu>(`/canteens/${canteenId}/menus/`, payload);
    return data;
  },
  async updateMenu(id: number, payload: Partial<{ menu_date: string; voting_deadline: string; options: number[] }>) {
    const { data } = await api.patch<DailyMenu>(`/menus/${id}/`, payload);
    return data;
  },
  async publishMenu(id: number) {
    const { data } = await api.post<DailyMenu>(`/menus/${id}/publish/`);
    return data;
  },
  async vote(menuId: number, menu_option_id: number) {
    const { data } = await api.post<Vote>(`/menus/${menuId}/votes/`, { menu_option_id });
    return data;
  },
  async myVote(menuId: number) {
    const { data } = await api.get<Vote>(`/menus/${menuId}/votes/me/`);
    return data;
  },
  async voteResults(menuId: number) {
    const { data } = await api.get<VoteResults>(`/menus/${menuId}/votes/results/`);
    return data;
  },
  async chefResults(params: { date?: string; canteen_id?: number; page?: number } = {}) {
    const { data } = await api.get<Page<VoteResults>>('/chef/menus/results/', { params });
    return data;
  },
  async myFeedback(menuId: number) {
    const { data } = await api.get<MealFeedback>(`/menus/${menuId}/feedback/me/`);
    return data;
  },
  async submitFeedback(menuId: number, payload: { menu_option_id: number; rating: number; comment: string }) {
    const { data } = await api.post<MealFeedback>(`/menus/${menuId}/feedback/`, payload);
    return data;
  },
  async updateFeedback(menuId: number, payload: { rating?: number; comment?: string }) {
    const { data } = await api.patch<MealFeedback>(`/menus/${menuId}/feedback/`, payload);
    return data;
  },
  async canteenFeedback(canteenId: number, params: { date?: string; rating?: number; page?: number } = {}) {
    const { data } = await api.get<Page<MealFeedback>>(`/canteens/${canteenId}/feedback/`, { params });
    return data;
  },
};
