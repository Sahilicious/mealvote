import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import type { Role } from '../types/api';
import { Spinner } from './ui';

export function ProtectedRoute({ roles }: { roles?: Role[] }) {
  const { user, loading } = useAuth();
  if (loading) return <main className="mx-auto max-w-7xl px-6 py-12"><Spinner label="Restoring your session…" /></main>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/app" replace />;
  return <Outlet />;
}

export function RoleHome() {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  const paths: Record<Role, string> = {
    customer: '/app/customer',
    canteen_owner: '/app/owner',
    chef: '/app/chef',
    platform_admin: '/app/admin',
  };
  return <Navigate to={paths[user.role]} replace />;
}
